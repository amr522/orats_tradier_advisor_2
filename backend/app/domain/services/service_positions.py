from typing import List, Dict, Optional
from datetime import datetime, date
from decimal import Decimal
from app.db.models import Position, Recommendation
from app.db.crud.crud_positions import (
    get_position, get_open_positions, update_position, close_position, create_position
)
from app.db.crud.crud_recommendations import get_recommendation
from app.domain.exits import evaluate_position_exits
from app.utils.enums import PositionStatus, ExitAction, StrategyType, Direction
from app.domain.llm_payloads import ExitDecisionResponse


class PositionsService:
    """
    Service for managing positions: marking as executed and triggering exit evaluations
    """

    def __init__(self,
                 db_session,
                 orats_client,
                 tradier_client,
                 fred_client,
                 news_client,
                 llm_client,
                 features_orats_module,
                 exits_module,
                 features_ta_module,
                 llm_mappers_module):
        self.db = db_session
        self.orats_client = orats_client
        self.tradier_client = tradier_client
        self.fred_client = fred_client
        self.news_client = news_client
        self.llm_client = llm_client
        self.features_orats = features_orats_module
        self.exits_module = exits_module
        self.features_ta = features_ta_module
        self.llm_mappers = llm_mappers_module

    def mark_recommendation_as_executed(self, recommendation_id: int, quantity: int,
                                        execution_price: Decimal, execution_time: Optional[datetime] = None) -> Position:
        """
        Mark a recommendation as executed to create a tracked position
        """
        # Get the recommendation
        recommendation = get_recommendation(self.db, recommendation_id)
        if not recommendation:
            raise ValueError(f"Recommendation with ID {recommendation_id} not found")

        if execution_time is None:
            execution_time = datetime.utcnow()

        # Create position from the recommendation
        position = create_position(
            db=self.db,
            recommendation_id=recommendation.id,
            symbol_id=recommendation.symbol_id,
            strategy_type=StrategyType(recommendation.strategy_type),
            direction=Direction(recommendation.direction),
            expiry_date=recommendation.expiry_date,
            dte_at_entry=recommendation.dte,
            quantity=quantity,
            entry_time=execution_time,
            entry_price=execution_price,
            is_credit=recommendation.is_credit,
            conviction_entry=recommendation.conviction,
            advisor_component_entry=recommendation.advisor_component,
            sentiment_score_entry=recommendation.sentiment_score,
            macro_score_entry=recommendation.macro_score,
            status=PositionStatus.OPEN
        )

        return position

    async def evaluate_exit_signals_for_positions(self, positions: List[Position]) -> List[tuple]:
        """
        Trigger exit evaluation for positions using the exit logic and LLM
        """
        # Get feature bundles for all symbols involved
        feature_bundles = {}
        for position in positions:
            # Fetch ORATS data for the position's symbol
            orats_data = await self.orats_client.fetch_orats_data(position.symbol.ticker)
            cores_data = orats_data.get("cores", [{}])[0] if orats_data.get("cores") else {}
            summaries_data = orats_data.get("summaries", [{}])[0] if orats_data.get("summaries") else {}

            # Parse ORATS raw data
            orats_core = self.orats_client.parse_core_snapshot(cores_data) if cores_data else None
            orats_summary = self.orats_client.parse_summary_snapshot(summaries_data) if summaries_data else None

            # Fetch price history for TA calculations
            hist_prices = await self.tradier_client.get_historical_prices(position.symbol.ticker, interval="daily", start="2024-01-01")

            # Convert to DataFrame format for TA functions (simplified)
            price_df = {
                "date": [item.get("date") for item in hist_prices],
                "open": [item.get("open", 0) for item in hist_prices],
                "high": [item.get("high", 0) for item in hist_prices],
                "low": [item.get("low", 0) for item in hist_prices],
                "close": [item.get("close", 0) for item in hist_prices],
                "volume": [item.get("volume", 0) for item in hist_prices]
            }

            # Build TA outputs
            ta_outputs = self.features_ta.build_ta_outputs(position.symbol.ticker, price_df)

            # Build feature bundle from ORATS + TA + macro
            macro_snapshot = {}  # Would come from macro service
            feature_bundle = self.features_orats.build_symbol_feature_bundle(
                symbol=position.symbol.ticker,
                orats_core=orats_core,
                orats_summary=orats_summary,
                ta_outputs=ta_outputs,
                macro_snapshot=macro_snapshot
            )

            feature_bundles[position.symbol.ticker] = feature_bundle

        # Call the exit evaluation function
        exit_recommendations = evaluate_position_exits(
            positions=positions,
            feature_bundles=feature_bundles,
            llm_client=self.llm_client,
            llm_mappers=self.llm_mappers
        )

        # Apply the exit decisions to the positions
        for position, decision in exit_recommendations:
            if decision.chosen_action == ExitAction.EXIT_NOW:
                # Close the position
                close_position(
                    db=self.db,
                    position_id=position.id,
                    realized_pnl_pct=position.pnl_pct or Decimal('0.0'),
                    notes=f"Auto-closed by system: {decision.reason}"
                )
            else:
                # Update the position with the exit decision
                update_position(
                    db=self.db,
                    position_id=position.id,
                    last_exit_action=decision.chosen_action,
                    last_exit_reason=decision.reason,
                    last_exit_decided_at=datetime.utcnow()
                )

        return exit_recommendations

    def update_position_status(self, position_id: int, **kwargs) -> Optional[Position]:
        """
        Manually update position status and other attributes
        """
        return update_position(db=self.db, position_id=position_id, **kwargs)

    async def get_updated_positions_data(self, positions: List[Position]) -> List[Position]:
        """
        Update positions with current market data (prices, P&L, etc.)
        """
        updated_positions = []

        for position in positions:
            # Get current market data for the position
            current_quote = await self.tradier_client.get_underlying_quote(position.symbol.ticker)

            # Calculate current P&L based on current price vs entry price
            current_price = Decimal(str(current_quote.get('last', 0)))
            entry_price = position.entry_price

            # Calculate P&L percentage (simplified)
            if entry_price != 0:
                # For credit spreads, profits come from narrowing spreads (decreasing values)
                # For debit spreads/long options, profits come from increasing values
                if position.is_credit:
                    pnl = ((entry_price - current_price) / entry_price) * 100
                else:
                    pnl = ((current_price - entry_price) / entry_price) * 100
            else:
                pnl = Decimal('0.0')

            # Update the position's current metrics
            updated_position = update_position(
                db=self.db,
                position_id=position.id,
                current_price=current_price,
                pnl_pct=pnl,
                dte_current=position.dte_at_entry - (datetime.now().date() - position.entry_time.date()).days  # Simplified DTE calculation
            )

            if updated_position:
                updated_positions.append(updated_position)

        return updated_positions