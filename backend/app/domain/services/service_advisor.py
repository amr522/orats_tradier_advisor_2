import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, date
from decimal import Decimal
from app.db.models import Symbol, Scan, Recommendation
from app.domain.features_structs import SymbolFeatureBundle
from app.domain.advisor import build_trading_ideas, CandidateTrade
from app.domain.advisor import build_candidate_trades
from app.db.crud.crud_scans import create_scan, get_most_recent_successful_scan
from app.db.crud.crud_recommendations import (
    create_recommendation,
    get_recommendations_by_scan,
)
from app.db.crud.crud_symbols import get_active_symbols
from app.utils.enums import StrategyType, Direction, SymbolType
from app.domain.llm_mappers import map_features_to_llm_context


logger = logging.getLogger(__name__)


class AdvisorService:
    """
    Service responsible for orchestrating the advisor functionality
    - Fetches ORATS data
    - Builds TA + features
    - Pulls latest sentiment & macro from DB
    - Calls advisor.py to generate candidates
    - Persists scan & recommendations in DB
    """

    def __init__(self,
                 db_session,
                 orats_client,
                 tradier_client,
                 fred_client,
                 news_client,
                 llm_client,
                 features_orats_module,
                 advisor_module,
                 features_ta_module,
                 llm_mappers_module):
        self.db = db_session
        self.orats_client = orats_client
        self.tradier_client = tradier_client
        self.fred_client = fred_client
        self.news_client = news_client
        self.llm_client = llm_client
        self.features_orats = features_orats_module
        self.advisor_module = advisor_module
        self.features_ta = features_ta_module
        self.llm_mappers = llm_mappers_module

    async def run_market_scan(self) -> Scan:
        """
        Run a complete market scan across all symbols
        """
        from sqlalchemy.orm import sessionmaker
        from app.utils.enums import ScanStatus, MarketSessionTag

        # Get the current symbol universe
        symbols = get_active_symbols(self.db)

        # Create scan record
        scan = create_scan(
            db=self.db,
            started_at=datetime.utcnow(),
            status=ScanStatus.SUCCESS,
            market_session_tag=MarketSessionTag.REGULAR,  # Would check actual market status
            notes="Market scan initiated"
        )

        try:
            # Prepare data structures for all symbols
            feature_bundles = {}
            strikes_data = {}
            sentiment_scores = {}
            macro_score = Decimal('50.0')  # Default, would come from macro service
            atr_values = {}

            # Fetch data for each symbol in the universe
            for symbol in symbols:
                ticker = symbol.ticker
                symbol_type = SymbolType(symbol.type)

                # Fetch ORATS data
                orats_data = await self.orats_client.fetch_orats_data(ticker)
                cores_data = orats_data.get("cores", [{}])[0] if orats_data.get("cores") else {}
                summaries_data = orats_data.get("summaries", [{}])[0] if orats_data.get("summaries") else {}
                strikes_list = orats_data.get("strikes", [])

                # Parse ORATS raw data
                orats_core = self.orats_client.parse_core_snapshot(cores_data) if cores_data else None
                orats_summary = self.orats_client.parse_summary_snapshot(summaries_data) if summaries_data else None
                orats_strikes = [self.orats_client.parse_strike_row(strike) for strike in strikes_list]

                if not (orats_core and orats_summary):
                    continue  # Skip if we don't have core data for this symbol

                # Fetch price history for TA calculations
                # Get historical prices from Tradier
                hist_prices = await self.tradier_client.get_historical_prices(ticker, interval="daily", start="2024-01-01")

                # Convert to DataFrame format for TA functions (simplified)
                # Note: In real implementation you'd convert to proper DataFrame
                price_df = {
                    "date": [item.get("date") for item in hist_prices],
                    "open": [item.get("open", 0) for item in hist_prices],
                    "high": [item.get("high", 0) for item in hist_prices],
                    "low": [item.get("low", 0) for item in hist_prices],
                    "close": [item.get("close", 0) for item in hist_prices],
                    "volume": [item.get("volume", 0) for item in hist_prices]
                }

                # Build TA outputs
                ta_outputs = self.features_ta.build_ta_outputs(ticker, price_df)

                # Build feature bundle from ORATS + TA + macro
                macro_snapshot = {}  # Would come from macro service
                feature_bundle = self.features_orats.build_symbol_feature_bundle(
                    symbol=ticker,
                    orats_core=orats_core,
                    orats_summary=orats_summary,
                    ta_outputs=ta_outputs,
                    macro_snapshot=macro_snapshot
                )

                feature_bundles[ticker] = feature_bundle
                strikes_data[ticker] = orats_strikes
                atr_values[ticker] = ta_outputs.atr_20

                # Get sentiment score - this would come from the sentiment service
                # For now, using a placeholder
                sentiment_scores[ticker] = Decimal('50.0')

            # Build trading ideas using the advisor module
            symbol_universe = [(s.ticker, SymbolType(s.type)) for s in symbols]
            min_conviction = Decimal('70')  # Would come from settings service
            max_trades_per_scan = 5  # Would come from settings

            candidate_trades = build_trading_ideas(
                symbol_universe=symbol_universe,
                feature_bundles=feature_bundles,
                strikes_data=strikes_data,
                sentiment_scores=sentiment_scores,
                macro_score=macro_score,
                atr_values=atr_values,
                min_conviction=min_conviction,
                max_trades_per_scan=max_trades_per_scan
            )

            # Create recommendations in DB for each candidate trade
            for candidate in candidate_trades:
                symbol_record = next((s for s in symbols if s.ticker == candidate.symbol), None)
                if not symbol_record:
                    continue

                strategy_type = candidate.strategy_type

                # Create recommendation in DB
                create_recommendation(
                    db=self.db,
                    scan_id=scan.id,
                    symbol_id=symbol_record.id,
                    strategy_type=strategy_type,
                    direction=Direction(candidate.direction),
                    expiry_date=candidate.expiry_date,
                    dte=candidate.dte,
                    entry_debit_credit=candidate.entry_debit_credit,
                    is_credit=candidate.is_credit,
                    max_profit=candidate.max_profit,
                    max_loss=candidate.max_loss,
                    advisor_component=candidate.advisor_component,
                    sentiment_score=candidate.sentiment_score,
                    macro_score=candidate.macro_score,
                    conviction=candidate.conviction,
                    short_strike=candidate.short_strike,
                    long_strike=candidate.long_strike,
                    option_side=candidate.option_side,
                    breakeven_price=candidate.breakeven_price,
                    est_pop=candidate.est_pop,
                    margin_required=candidate.margin_required,
                    flags=candidate.flags,
                    explanation_short=candidate.explanation_short
                )

            # Update scan completion status
            scan.completed_at = datetime.utcnow()
            scan.status = ScanStatus.SUCCESS.value
            scan.notes = f"Completed successfully, {len(candidate_trades)} recommendations generated"

            self.db.commit()

        except Exception as e:
            # Handle errors
            logger.exception("Market scan failed", exc_info=e)
            scan.status = ScanStatus.FAILED.value
            scan.notes = f"Scan failed: {str(e)}"
            scan.completed_at = datetime.utcnow()

            self.db.commit()
            raise e

        return scan

    async def get_current_trades(
        self,
        symbol: Optional[str] = None,
        min_conviction: Optional[float] = None,
        limit: Optional[int] = 5
    ) -> Dict:
        """
        Return recommendations for the most recent successful scan.
        """
        scan = get_most_recent_successful_scan(self.db)
        if not scan:
            return {"scan": None, "trades": [], "data_freshness": None, "data_timestamp": None}

        recommendations = get_recommendations_by_scan(self.db, scan.id)

        # Apply optional filters
        if symbol:
            recommendations = [
                rec for rec in recommendations if rec.symbol.ticker == symbol
            ]
        if min_conviction is not None:
            recommendations = [
                rec for rec in recommendations if float(rec.conviction) >= min_conviction
            ]

        # Order by conviction descending and enforce limit
        recommendations = sorted(
            recommendations, key=lambda r: float(r.conviction), reverse=True
        )[: limit or len(recommendations)]

        trades = []
        for rec in recommendations:
            trades.append({
                "id": rec.id,
                "symbol": rec.symbol.ticker,
                "symbol_type": rec.symbol.type,
                "strategy_type": rec.strategy_type,
                "direction": rec.direction,
                "expiry_date": rec.expiry_date.isoformat(),
                "dte": rec.dte,
                "short_strike": float(rec.short_strike) if rec.short_strike else None,
                "long_strike": float(rec.long_strike) if rec.long_strike else None,
                "option_side": rec.option_side,
                "entry_debit_credit": float(rec.entry_debit_credit),
                "is_credit": rec.is_credit,
                "max_profit": float(rec.max_profit),
                "max_loss": float(rec.max_loss),
                "breakeven_price": float(rec.breakeven_price) if rec.breakeven_price else None,
                "est_pop": float(rec.est_pop) if rec.est_pop else None,
                "margin_required": float(rec.margin_required) if rec.margin_required else None,
                "advisor_component": float(rec.advisor_component),
                "sentiment_score": float(rec.sentiment_score),
                "macro_score": float(rec.macro_score),
                "conviction": float(rec.conviction),
                "flags": rec.flags or [],
                "explanation_short": rec.explanation_short,
                "created_at": rec.created_at.isoformat()
            })

        scan_info = {
            "id": scan.id,
            "started_at": scan.started_at.isoformat() if scan.started_at else None,
            "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
            "status": scan.status,
            "market_session_tag": scan.market_session_tag,
            "notes": scan.notes
        }

        from app.core.market_hours import is_market_open, is_weekend
        market_open = is_market_open()
        if market_open:
            data_freshness = "live"
        elif is_weekend():
            data_freshness = "weekend_stale"
        else:
            data_freshness = "stale_after_close"

        return {
            "scan": scan_info,
            "trades": trades,
            "data_freshness": data_freshness,
            "data_timestamp": scan.completed_at.isoformat() if scan.completed_at else (scan.started_at.isoformat() if scan.started_at else None),
        }

    def _serialize_feature_bundle(self, feature_bundle: SymbolFeatureBundle) -> Dict:
        """Convert SymbolFeatureBundle to a JSON-serializable dict."""

        def _to_primitive(obj):
            if obj is None:
                return None
            if isinstance(obj, Decimal):
                return float(obj)
            if hasattr(obj, "__dict__"):
                return {k: _to_primitive(v) for k, v in obj.__dict__.items()}
            if isinstance(obj, (list, tuple)):
                return [_to_primitive(v) for v in obj]
            return obj

        return _to_primitive(feature_bundle)

    def _candidate_to_dict(self, candidate: CandidateTrade) -> Dict:
        return {
            "symbol": candidate.symbol,
            "strategy_type": str(candidate.strategy_type),
            "direction": str(candidate.direction),
            "expiry_date": candidate.expiry_date.isoformat(),
            "dte": candidate.dte,
            "short_strike": float(candidate.short_strike) if candidate.short_strike is not None else None,
            "long_strike": float(candidate.long_strike) if candidate.long_strike is not None else None,
            "option_side": candidate.option_side,
            "entry_debit_credit": float(candidate.entry_debit_credit),
            "is_credit": candidate.is_credit,
            "max_profit": float(candidate.max_profit),
            "max_loss": float(candidate.max_loss),
            "breakeven_price": float(candidate.breakeven_price) if candidate.breakeven_price is not None else None,
            "est_pop": float(candidate.est_pop) if candidate.est_pop is not None else None,
            "margin_required": float(candidate.margin_required) if candidate.margin_required is not None else None,
            "advisor_component": float(candidate.advisor_component),
            "sentiment_score": float(candidate.sentiment_score),
            "macro_score": float(candidate.macro_score),
            "conviction": float(candidate.conviction),
            "flags": candidate.flags or [],
            "explanation_short": candidate.explanation_short,
        }

    async def run_debug_scan(
        self,
        db_session,
        symbols: Optional[List[str]] = None,
        max_trades: int = 5,
    ) -> Dict:
        """
        Run an in-memory advisor scan for diagnostics without persisting data.
        """

        db = db_session or self.db

        active_symbols = get_active_symbols(db)
        symbol_filter = [s.upper().strip() for s in symbols] if symbols else None
        selected_symbols: List[Symbol] = [
            sym for sym in active_symbols
            if symbol_filter is None or sym.ticker.upper() in symbol_filter
        ]

        symbol_universe = [(sym.ticker, SymbolType(sym.type)) for sym in selected_symbols]

        diagnostics: Dict[str, Any] = {"symbols": {}, "selected_trades": []}
        feature_bundles: Dict[str, SymbolFeatureBundle] = {}
        strikes_data: Dict[str, List] = {}
        sentiment_scores: Dict[str, Decimal] = {}
        atr_values: Dict[str, Decimal] = {}
        macro_score = Decimal("50")  # Placeholder until macro service is integrated

        for symbol_obj in selected_symbols:
            ticker = symbol_obj.ticker
            sym_diag = {
                "features": None,
                "sentiment_score": float(Decimal("50")),
                "macro_score": float(macro_score),
                "candidates": [],
                "selected_trades": [],
                "rejection_reasons": []
            }

            try:
                orats_data = await self.orats_client.fetch_orats_data(ticker)
                cores_data = orats_data.get("cores", [{}])[0] if orats_data.get("cores") else {}
                summaries_data = orats_data.get("summaries", [{}])[0] if orats_data.get("summaries") else {}
                strikes_list = orats_data.get("strikes", [])

                if not cores_data or not summaries_data:
                    sym_diag["rejection_reasons"].append("missing_orats_core_or_summary")
                    diagnostics["symbols"][ticker] = sym_diag
                    continue

                orats_core = self.orats_client.parse_core_snapshot(cores_data)
                orats_summary = self.orats_client.parse_summary_snapshot(summaries_data)
                orats_strikes = [self.orats_client.parse_strike_row(strike) for strike in strikes_list]

                if not orats_strikes:
                    sym_diag["rejection_reasons"].append("missing_strikes_data")

                hist_prices = await self.tradier_client.get_historical_prices(
                    ticker, interval="daily", start="2024-01-01"
                )
                price_df = {
                    "date": [item.get("date") for item in hist_prices],
                    "open": [item.get("open", 0) for item in hist_prices],
                    "high": [item.get("high", 0) for item in hist_prices],
                    "low": [item.get("low", 0) for item in hist_prices],
                    "close": [item.get("close", 0) for item in hist_prices],
                    "volume": [item.get("volume", 0) for item in hist_prices],
                }

                ta_outputs = self.features_ta.build_ta_outputs(ticker, price_df)
                atr_values[ticker] = ta_outputs.atr_20

                feature_bundle = self.features_orats.build_symbol_feature_bundle(
                    symbol=ticker,
                    orats_core=orats_core,
                    orats_summary=orats_summary,
                    ta_outputs=ta_outputs,
                    macro_snapshot={},
                )

                feature_bundles[ticker] = feature_bundle
                strikes_data[ticker] = orats_strikes
                sentiment_scores[ticker] = Decimal("50")
                sym_diag["features"] = self._serialize_feature_bundle(feature_bundle)

            except Exception as exc:  # noqa: BLE001
                logger.exception("Failed building features for %s", ticker, exc_info=exc)
                sym_diag["rejection_reasons"].append(f"exception: {exc}")
                diagnostics["symbols"][ticker] = sym_diag
                continue

            diagnostics["symbols"][ticker] = sym_diag

        min_conviction = Decimal("70")

        for symbol, symbol_type in symbol_universe:
            feature_bundle = feature_bundles.get(symbol)
            symbol_strikes = strikes_data.get(symbol, [])

            if not feature_bundle:
                diagnostics["symbols"][symbol]["rejection_reasons"].append("missing_feature_bundle")
                continue

            symbol_candidates = build_candidate_trades(
                symbol=symbol,
                symbol_type=symbol_type,
                feature_bundle=feature_bundle,
                strikes_data=symbol_strikes,
                sentiment_score=sentiment_scores.get(symbol, Decimal("50")),
                macro_score=macro_score,
                atr_20=atr_values.get(symbol, Decimal("2.0")),
                min_conviction=min_conviction,
            )

            diagnostics["symbols"][symbol]["candidates"] = [
                self._candidate_to_dict(c) for c in symbol_candidates
            ]

            if not symbol_candidates:
                diagnostics["symbols"][symbol]["rejection_reasons"].append(
                    "no_candidates_meet_filters"
                )

        selected_candidates = build_trading_ideas(
            symbol_universe=symbol_universe,
            feature_bundles=feature_bundles,
            strikes_data=strikes_data,
            sentiment_scores=sentiment_scores,
            macro_score=macro_score,
            atr_values=atr_values,
            min_conviction=min_conviction,
            max_trades_per_scan=max_trades,
        )

        diagnostics["selected_trades"] = [
            self._candidate_to_dict(c) for c in selected_candidates
        ]

        for candidate in selected_candidates:
            if candidate.symbol in diagnostics["symbols"]:
                diagnostics["symbols"][candidate.symbol]["selected_trades"].append(
                    self._candidate_to_dict(candidate)
                )

        return diagnostics
