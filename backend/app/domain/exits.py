from decimal import Decimal
from datetime import date, datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from app.domain.features_structs import SymbolFeatureBundle
from app.utils.enums import ExitAction, StrategyType
from app.domain.llm_payloads import (
    ExitDecisionRequest,
    ExitDecisionResponse,
    PositionEntryState,
    PositionCurrentState,
    RiskFlags
)
from app.db.models import Position  # Import Position from models, not redefine


def compute_risk_flags(
    position: Position,
    feature_bundle: SymbolFeatureBundle,
    earnings_window: bool,
    gap_move: bool = False
) -> RiskFlags:
    """Compute risk flags for exit decision"""

    # Check if near earnings window
    near_earnings_window = earnings_window

    # Check if macro has shifted against the trade
    macro_shift_against = False
    if position.direction == "bullish" and feature_bundle.macro.risk_on_off_score < 40:
        macro_shift_against = True
    elif position.direction == "bearish" and feature_bundle.macro.risk_on_off_score > 60:
        macro_shift_against = True

    # Check volatility regime change
    vol_regime_changed = "flat"  # Default
    # This would compare current vol regime to entry vol regime
    # For now, just use a simple comparison
    if feature_bundle.vol.iv_pctile_1y > 80:  # Currently expensive
        vol_regime_changed = "up"
    elif feature_bundle.vol.iv_pctile_1y < 20:  # Currently cheap
        vol_regime_changed = "down"

    # Check if price move was overextended
    # This would require comparing current price to some measure of overextension
    overextended_price_move = False  # Simplified for now

    # Check 7 DTE loss rule
    within_7_dte_and_loss = (position.dte_current <= 7) and (position.pnl_pct < 0)

    # Check if leveraged ETF
    leveraged_etf = position.symbol in {"TQQQ", "SQQQ", "SPXL"}

    return RiskFlags(
        near_earnings_window=near_earnings_window,
        macro_shift_against=macro_shift_against,
        vol_regime_changed=vol_regime_changed,
        overextended_price_move=overextended_price_move,
        within_7_dte_and_loss=within_7_dte_and_loss,
        leveraged_etf=leveraged_etf
    )


def determine_allowed_actions(
    position: Position,
    risk_flags: RiskFlags
) -> List[ExitAction]:
    """Determine allowed actions based on hard rules and risk flags"""

    # 7 DTE loss rule: if DTE ≤ 7 AND trade is in loss, recommend EXIT_NOW
    if risk_flags.within_7_dte_and_loss:
        return [ExitAction.EXIT_NOW]

    allowed_actions = [ExitAction.EXIT_NOW, ExitAction.HOLD, ExitAction.REDUCE_SIZE]

    # Check if AVERAGE_DOWN_ONCE is allowed
    avg_down_allowed = (
        # Conviction is strong
        position.conviction_now >= Decimal('75') and
        # Not within 7 days of earnings for single stocks
        not (risk_flags.near_earnings_window and position.symbol not in {"SPY", "QQQ", "TQQQ", "SQQQ", "SPXL"}) and
        # Macro not heavily against trade
        not risk_flags.macro_shift_against and
        # Move against entry <= ~1.5 ATR (we'll use a placeholder of 10% move)
        True and  # Placeholder - would check actual move
        # Position risk after averaging down remains within caps
        True and  # Placeholder - would check risk management
        # Portfolio risk cap not exceeded
        True  # Placeholder - would check portfolio constraints
    )

    if avg_down_allowed:
        allowed_actions.append(ExitAction.AVERAGE_DOWN_ONCE)

    return allowed_actions


def build_exit_decision_request(
    position: Position,
    feature_bundle: SymbolFeatureBundle,
    risk_flags: RiskFlags,
    llm_context: Dict[str, any],  # From llm_mappers
    ta_context: Dict[str, any]
) -> ExitDecisionRequest:
    """Build exit decision request for LLM"""

    entry_state = PositionEntryState(
        conviction_entry=position.conviction_entry,
        advisor_component_entry=position.advisor_component_entry,
        sentiment_score_entry=position.sentiment_score_entry,
        macro_score_entry=position.macro_score_entry,
        entry_price=position.entry_price,
        entry_dte=position.dte_at_entry,
        entry_timestamp=position.entry_time
    )

    current_state = PositionCurrentState(
        conviction_now=position.conviction_now,
        advisor_component_now=position.advisor_component_now,
        sentiment_score_now=position.sentiment_score_now,
        macro_score_now=position.macro_score_now,
        current_price=position.current_price,
        pnl_pct=position.pnl_pct,
        dte_now=position.dte_current,
        is_gap_move=False  # Would be set if this is a gap check
    )

    # Determine allowed actions based on risk flags
    allowed_actions = determine_allowed_actions(position, risk_flags)

    return ExitDecisionRequest(
        symbol=position.symbol,
        strategy_type=position.strategy_type,
        allowed_actions=allowed_actions,
        entry_state=entry_state,
        current_state=current_state,
        orats_context=llm_context,
        ta_context=ta_context,
        risk_flags=risk_flags
    )


def apply_exit_decision(
    position: Position,
    exit_decision: ExitDecisionResponse
) -> Position:
    """Apply exit decision to position"""

    position.last_exit_action = exit_decision.chosen_action.value
    position.last_exit_reason = exit_decision.reason
    position.last_exit_decided_at = datetime.now()

    return position


def compute_tp_zones(
    position: Position
) -> Tuple[bool, bool, bool]:  # (partial_tp, full_tp, tp_zone_pct)
    """
    Compute take-profit zones for positions
    Returns (partial_tp_reached, full_tp_reached, tp_zone_percentage)
    """

    # Determine max profit based on strategy type
    if position.is_credit:  # Credit spreads
        # For credit spreads, max profit is the credit received
        max_profit = position.entry_price  # For credit spreads, entry_price is the credit
        current_value = position.current_price  # Current value of the spread (higher is worse for credit)

        # Calculate how close we are to max profit (when the spread value approaches 0)
        if max_profit > 0:
            # As the spread value decreases, we approach max profit
            profit_pct = ((max_profit - current_value) / max_profit) * 100
        else:
            profit_pct = 0

        # TP zones for credit spreads (in profit terms)
        partial_tp_zone = profit_pct >= 50  # 50% of max profit
        full_tp_zone = profit_pct >= 70   # 70% of max profit

        # Calculate TP zone percentage
        tp_zone_pct = min(Decimal('100'), max(Decimal('0'), (profit_pct / Decimal('70')) * Decimal('100'))) if profit_pct >= 0 else Decimal('0')

    else:  # Long options
        # For long options, we'd check how close we are to a target profit
        # Calculate TP based on percentage profit from entry
        entry_value = position.entry_price
        current_value = position.current_price

        if entry_value > 0:
            profit_pct = ((current_value - entry_value) / entry_value) * 100
        else:
            profit_pct = 0

        # Define TP zones for long options
        partial_tp_zone = profit_pct >= 25  # 25% profit
        full_tp_zone = profit_pct >= 50    # 50% profit

        # Calculate TP zone percentage
        tp_zone_pct = min(Decimal('100'), max(Decimal('0'), (profit_pct / 50) * Decimal('100'))) if profit_pct >= 0 else Decimal('0')

    return partial_tp_zone, full_tp_zone, tp_zone_pct


def evaluate_position_exits(
    positions: List[Position],
    feature_bundles: Dict[str, SymbolFeatureBundle],
    llm_client,
    llm_mappers
) -> List[Tuple[Position, ExitDecisionResponse]]:
    """
    Evaluate exit actions for a collection of positions using rule-based logic.
    The function is synchronous to align with scheduler usage and avoids
    external LLM calls when offline.
    """

    exit_recommendations: List[Tuple[Position, ExitDecisionResponse]] = []

    for position in positions:
        symbol_key = position.symbol.ticker if hasattr(position, "symbol") and hasattr(position.symbol, "ticker") else getattr(position, "symbol", None)
        feature_bundle = feature_bundles.get(symbol_key)
        if not feature_bundle:
            continue

        ta_context = {}
        bundle_context = getattr(feature_bundle, "context", {}) or {}
        ta_outputs = bundle_context.get("ta_outputs")
        if ta_outputs:
            try:
                ta_context = llm_mappers.map_ta_outputs_to_llm_context(ta_outputs)
            except Exception:
                ta_context = {}

        risk_flags = compute_risk_flags(
            position=position,
            feature_bundle=feature_bundle,
            earnings_window=feature_bundle.earnings.earnings_window if feature_bundle.earnings else False
        )
        allowed_actions = determine_allowed_actions(position, risk_flags)

        if risk_flags.within_7_dte_and_loss and ExitAction.EXIT_NOW in allowed_actions:
            chosen_action = ExitAction.EXIT_NOW
            reason = "7 DTE loss rule triggered"
        elif risk_flags.macro_shift_against and ExitAction.REDUCE_SIZE in allowed_actions:
            chosen_action = ExitAction.REDUCE_SIZE
            reason = "Macro shift against position"
        else:
            chosen_action = allowed_actions[0] if allowed_actions else ExitAction.HOLD
            reason = "Hold pending next evaluation"

        try:
            llm_mappers.map_features_to_llm_context(feature_bundle)
        except Exception:
            pass

        decision = ExitDecisionResponse(
            symbol=feature_bundle.symbol,
            chosen_action=chosen_action,
            reason=reason,
            confidence=None
        )
        exit_recommendations.append((position, decision))

    return exit_recommendations


def time_based_exit_logic(position: Position) -> Optional[ExitAction]:
    """
    Apply time-based exit considerations
    If >= ~50% of original DTE is gone, P&L ~ flat, conviction_now significantly lower than at entry
    """
    # Calculate percentage of time elapsed
    time_elapsed_pct = Decimal(str(1 - (position.dte_current / position.dte_at_entry))) if position.dte_at_entry > 0 else Decimal('0')

    # Check conditions: 50%+ time passed, P&L flat, conviction dropped
    time_threshold_reached = time_elapsed_pct >= Decimal('0.50')
    pnl_flat = abs(position.pnl_pct) < Decimal('10')  # P&L within 10% of breakeven
    conviction_dropped = position.conviction_now < (position.conviction_entry * Decimal('0.7'))  # 30%+ drop in conviction

    if time_threshold_reached and pnl_flat and conviction_dropped:
        return ExitAction.EXIT_NOW

    return None


async def evaluate_exit_signals(
    positions: List[Position],
    feature_bundles: Dict[str, SymbolFeatureBundle],
    llm_client,
    llm_mappers
) -> List[Tuple[Position, ExitDecisionResponse]]:
    """
    Evaluate exit conditions for all open positions
    """
    exit_recommendations = []

    for position in positions:
        feature_bundle = feature_bundles.get(position.symbol.ticker)  # Using .ticker since position.symbol is a relationship
        if not feature_bundle:
            continue  # Skip if no features for this symbol

        # Compute risk flags
        risk_flags = compute_risk_flags(position, feature_bundle, False)  # Placeholder for earnings window

        # Check hard rules first
        # 7 DTE loss rule
        if risk_flags.within_7_dte_and_loss:
            # Create a forced exit decision - hard rule
            exit_decision = ExitDecisionResponse(
                symbol=position.symbol.ticker,
                chosen_action=ExitAction.EXIT_NOW,
                reason="Trade is within 7 days to expiry and currently in loss - applying 7 DTE loss rule"
            )
            exit_recommendations.append((position, exit_decision))
            continue  # Skip LLM for this position since it's a hard rule

        # Check time-based rules
        time_exit_action = time_based_exit_logic(position)
        if time_exit_action:
            exit_decision = ExitDecisionResponse(
                symbol=position.symbol.ticker,
                chosen_action=time_exit_action,
                reason="Time-based exit: over 50% of trade duration elapsed with flat P&L and decreased conviction"
            )
            exit_recommendations.append((position, exit_decision))
            continue

        # Compute TP zones
        partial_tp, full_tp, tp_zone_pct = compute_tp_zones(position)

        # Build LLM context
        llm_context = llm_mappers.map_features_to_llm_context(feature_bundle)
        ta_context = {}  # Would come from TA outputs

        # Build exit decision request
        exit_request = build_exit_decision_request(
            position,
            feature_bundle,
            risk_flags,
            llm_context,
            ta_context
        )

        # Call LLM for exit decision
        try:
            exit_decision = await llm_client.decide_exit(exit_request)
            exit_recommendations.append((position, exit_decision))
        except Exception as e:
            # LLM failed, use rule-based fallback
            exit_decision = rule_based_exit_decision(position, risk_flags, partial_tp, full_tp)
            exit_decision.reason += f" (LLM failed: {str(e)})"

            exit_recommendations.append((position, exit_decision))

    return exit_recommendations




def rule_based_exit_decision(
    position: Position,
    risk_flags: RiskFlags,
    partial_tp: bool,
    full_tp: bool
) -> ExitDecisionResponse:
    """
    Rule-based fallback for exit decisions when LLM fails
    """

    # If in full TP zone, recommend exit
    if full_tp:
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Position has reached the full take-profit zone"
        )

    # If in partial TP zone, consider holding for more profit
    if partial_tp:
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.HOLD,
            reason="Position has reached partial take-profit zone, holding for potential further gains"
        )

    # If near earnings window, recommend exit
    if risk_flags.near_earnings_window:
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Position is near earnings announcement with risk of adverse move"
        )

    # If macro has shifted against trade, consider exit
    if risk_flags.macro_shift_against:
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Macro environment has shifted against the original trade thesis"
        )

    # If conviction has significantly dropped, consider exit
    if position.conviction_now < (position.conviction_entry * Decimal('0.5')):
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Conviction has significantly declined since entry, suggesting thesis has weakened"
        )

    # If position is significantly underwater, consider exit
    if position.pnl_pct < Decimal('-30'):
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Position is significantly in loss, limiting further risk"
        )

    # If within 7 DTE and in loss, recommend exit (hard rule)
    if risk_flags.within_7_dte_and_loss:
        return ExitDecisionResponse(
            symbol=position.symbol,
            chosen_action=ExitAction.EXIT_NOW,
            reason="Trade is within 7 days to expiry and currently in loss - applying 7 DTE loss rule"
        )

    # Default action: hold
    return ExitDecisionResponse(
        symbol=position.symbol,
        chosen_action=ExitAction.HOLD,
        reason="Position is performing as expected with no significant exit triggers"
    )


def gap_check_exit_evaluation(
    positions: List[Position],
    feature_bundles: Dict[str, SymbolFeatureBundle],
    gap_moves: Dict[str, Decimal],  # Dict of {symbol: gap_size_in_atr}
    llm_client,
    llm_mappers
) -> List[Tuple[Position, ExitDecisionResponse]]:
    """
    Special exit evaluation for positions affected by gap moves at open
    """
    gap_affected_positions = []

    for position in positions:
        gap_size = gap_moves.get(position.symbol, Decimal('0'))

        # Flag position as gap candidate if movement is significant (e.g., 1.5+ ATR)
        if gap_size >= Decimal('1.5'):
            gap_affected_positions.append(position)

    # Evaluate exits for gap-affected positions
    return evaluate_exit_signals(gap_affected_positions, feature_bundles, llm_client, llm_mappers)

