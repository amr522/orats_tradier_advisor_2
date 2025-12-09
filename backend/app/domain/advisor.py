from decimal import Decimal
from datetime import date
from typing import List, Dict, Optional, Tuple
from app.domain.features_structs import SymbolFeatureBundle
from app.domain.orats_raw import OratsStrikeRow
from app.utils.enums import (
    StrategyType,
    Direction,
    SymbolType,
    TrendRegimeTag,
    VolRegimeTag
)


# Data class for candidate trades
class CandidateTrade:
    def __init__(
        self,
        symbol: str,
        strategy_type: StrategyType,
        direction: Direction,
        expiry_date: date,
        dte: int,
        short_strike: Optional[Decimal] = None,
        long_strike: Optional[Decimal] = None,
        option_side: Optional[str] = None,  # 'call' or 'put'
        entry_debit_credit: Decimal = Decimal('0'),
        is_credit: bool = False,  # True for credit spreads, False for debits/longs
        max_profit: Decimal = Decimal('0'),
        max_loss: Decimal = Decimal('0'),
        breakeven_price: Optional[Decimal] = None,
        est_pop: Optional[Decimal] = None,  # Probability of profit estimate (0-1)
        margin_required: Optional[Decimal] = None,
        advisor_component: Decimal = Decimal('0'),
        sentiment_score: Decimal = Decimal('0'),
        macro_score: Decimal = Decimal('0'),
        conviction: Decimal = Decimal('0'),
        flags: Optional[List[str]] = None,
        explanation_short: Optional[str] = None
    ):
        self.symbol = symbol
        self.strategy_type = strategy_type
        self.direction = direction
        self.expiry_date = expiry_date
        self.dte = dte
        self.short_strike = short_strike
        self.long_strike = long_strike
        self.option_side = option_side
        self.entry_debit_credit = entry_debit_credit
        self.is_credit = is_credit
        self.max_profit = max_profit
        self.max_loss = max_loss
        self.breakeven_price = breakeven_price
        self.est_pop = est_pop
        self.margin_required = margin_required
        self.advisor_component = advisor_component
        self.sentiment_score = sentiment_score
        self.macro_score = macro_score
        self.conviction = conviction
        self.flags = flags or []
        self.explanation_short = explanation_short


def determine_direction(feature_bundle: SymbolFeatureBundle, sentiment_score: Decimal, macro_score: Decimal) -> Direction:
    """Determine trade direction based on trend, sentiment, and macro"""
    trend_strength = feature_bundle.trend.trend_regime_tag
    sentiment_strength = "bullish" if sentiment_score > 60 else "bearish" if sentiment_score < 40 else "neutral"

    # Default to trend direction
    if trend_strength == TrendRegimeTag.BULL:
        direction = Direction.BULLISH
    elif trend_strength == TrendRegimeTag.BEAR:
        direction = Direction.BEARISH
    else:  # CHOP
        direction = Direction.NEUTRAL

    # Adjust based on sentiment if it aligns
    if sentiment_strength == "bullish" and direction != Direction.NEUTRAL:
        direction = Direction.BULLISH
    elif sentiment_strength == "bearish" and direction != Direction.NEUTRAL:
        direction = Direction.BEARISH

    # Macro can also influence direction for broad indices/ETFs
    # Apply macro influence if available
    if feature_bundle.macro:
        if feature_bundle.macro.risk_on_off_score > 70 and direction != Direction.NEUTRAL:
            # Risk-on environment favors bullish
            direction = Direction.BULLISH
        elif feature_bundle.macro.risk_on_off_score < 30:
            # Risk-off environment favors bearish
            direction = Direction.BEARISH

    return direction


def select_instrument_type(symbol: str, symbol_type: SymbolType, direction: Direction, vol_regime_tag: VolRegimeTag) -> Optional[StrategyType]:
    """Select instrument type based on symbol type, direction, and volatility regime"""
    # Leveraged ETFs: only spreads (no long naked options)
    leveraged_etfs = {"TQQQ", "SQQQ", "SPXL"}
    if symbol in leveraged_etfs:
        if direction == Direction.BULLISH:
            return StrategyType.BULL_PUT_SPREAD
        elif direction == Direction.BEARISH:
            return StrategyType.BEAR_CALL_SPREAD
        else:
            return None  # Neutral direction, no trade

    # Non-leveraged ETFs/stocks
    if vol_regime_tag == VolRegimeTag.CHEAP and direction != Direction.NEUTRAL:
        # Prefer long options in cheap vol environment
        if direction == Direction.BULLISH:
            return StrategyType.LONG_CALL
        else:  # BEARISH
            return StrategyType.LONG_PUT
    elif vol_regime_tag == VolRegimeTag.EXPENSIVE or direction == Direction.NEUTRAL:
        # Prefer credit spreads in expensive vol or neutral trend
        if direction == Direction.BULLISH:
            return StrategyType.BULL_PUT_SPREAD
        elif direction == Direction.BEARISH:
            return StrategyType.BEAR_CALL_SPREAD
        else:
            return None  # Neutral direction
    else:
        # Normal volatility regime - default to spreads (safer)
        if direction == Direction.BULLISH:
            return StrategyType.BULL_PUT_SPREAD
        elif direction == Direction.BEARISH:
            return StrategyType.BEAR_CALL_SPREAD
        else:
            return None  # Neutral direction


def apply_dont_chase_logic(feature_bundle: SymbolFeatureBundle,
                          direction: Direction,
                          instrument_type: StrategyType,
                          atr_20: Decimal) -> Tuple[bool, str]:
    """
    Apply 'don't chase' logic to avoid chasing overextended moves
    Returns (should_block, reason)
    """
    # Calculate how far price is from recent swing points in ATR units
    # Calculate distance from recent swing low/high based on direction

    # If we're in a strong trend and price is significantly beyond recent consolidations,
    # avoid new long options in that direction
    if instrument_type in [StrategyType.LONG_CALL, StrategyType.LONG_PUT]:
        # Calculate if the price is overextended
        # For bullish trades, check if we're above recent swing highs
        # For bearish trades, check if we're below recent swing lows
        # This requires technical analysis of swing points - simplified for now

        # Example: if 1-month change is more than 2 ATRs beyond normal,
        # block new long options in that direction
        change_1m = abs(feature_bundle.trend.change_1m_pct)
        if change_1m > 2 * atr_20:
            return True, f"price_overextended_in_{direction.value}_direction_by_{change_1m/atr_20:.1f}_ATRs"

    # For credit spreads, we might be more lenient but still apply filters
    # If in a very extended move, scale down conviction even for spreads
    return False, ""


def build_long_option_candidates(
    symbol: str,
    direction: Direction,
    strikes_data: List[OratsStrikeRow],
    feature_bundle: SymbolFeatureBundle,  # Add feature_bundle parameter
    dte_min: int = 30,
    dte_max: int = 60,
    target_delta_cheap: Tuple[Decimal, Decimal] = (Decimal('0.35'), Decimal('0.50')),
    target_delta_normal: Tuple[Decimal, Decimal] = (Decimal('0.50'), Decimal('0.65'))
) -> List[CandidateTrade]:
    """Build candidate trades for long options"""
    candidates = []

    # Filter strikes by DTE range
    filtered_strikes = [s for s in strikes_data
                        if dte_min <= s.dte <= dte_max
                        and s.delta is not None]

    # Determine target delta range based on trend strength and volatility regime
    vol_regime_cheap = (feature_bundle.vol.vol_regime_tag == VolRegimeTag.CHEAP) if feature_bundle else False
    trend_very_strong = (feature_bundle.trend.trend_regime_tag in [TrendRegimeTag.BULL, TrendRegimeTag.BEAR]) if feature_bundle else False

    if vol_regime_cheap and trend_very_strong:
        target_delta_min, target_delta_max = target_delta_cheap
    else:
        target_delta_min, target_delta_max = target_delta_normal

    for strike in filtered_strikes:
        # Only consider strikes with deltas in target range
        if target_delta_min <= abs(strike.delta) <= target_delta_max:
            # Determine if this is a call or put based on direction
            is_call = (direction == Direction.BULLISH and strike.delta > 0) or (direction == Direction.BEARISH and strike.delta < 0)

            if (direction == Direction.BULLISH and strike.delta > 0) or (direction == Direction.BEARISH and strike.delta < 0):
                # Calculate trade metrics using ORATS data
                entry_price = strike.call_value if is_call else strike.put_value
                max_loss = entry_price  # For long options, max loss is the premium paid
                max_profit = strike.strike * 100 if is_call else strike.stock_price * 100  # Theoretical max for calls, unlimited for practical purposes

                # Calculate breakeven (for calls: strike + premium, for puts: strike - premium)
                if is_call:
                    breakeven_price = strike.strike + entry_price
                else:  # put
                    breakeven_price = strike.strike - entry_price

                candidate = CandidateTrade(
                    symbol=symbol,
                    strategy_type=StrategyType.LONG_CALL if is_call else StrategyType.LONG_PUT,
                    direction=direction,
                    expiry_date=strike.expir_date,
                    dte=strike.dte,
                    short_strike=strike.strike,  # For long options, only one strike is meaningful
                    long_strike=None,  # Not applicable for long options
                    option_side="call" if is_call else "put",
                    entry_debit_credit=entry_price,
                    is_credit=False,  # Long options are debits
                    max_profit=max_profit,
                    max_loss=max_loss,
                    breakeven_price=breakeven_price
                )

                candidates.append(candidate)

    return candidates


def build_spread_candidates(
    symbol: str,
    direction: Direction,
    strikes_data: List[OratsStrikeRow],
    feature_bundle: SymbolFeatureBundle,  # Added this parameter to access liquidity data
    dte_min: int = 30,
    dte_max: int = 100,
    short_delta_range: Tuple[Decimal, Decimal] = (Decimal('0.15'), Decimal('0.30')),
    spread_width: Optional[Decimal] = None  # Optional, can be determined from feature_bundle
) -> List[CandidateTrade]:
    """Build candidate trades for credit spreads"""
    candidates = []

    # Filter strikes by DTE range
    filtered_strikes = [s for s in strikes_data
                        if dte_min <= s.dte <= dte_max
                        and s.delta is not None]

    # Group strikes by expiration date
    expirations = {}
    for strike in filtered_strikes:
        if strike.expir_date not in expirations:
            expirations[strike.expir_date] = []
        expirations[strike.expir_date].append(strike)

    for expir_date, strikes in expirations.items():
        # Sort strikes by strike price
        strikes.sort(key=lambda s: s.strike)

        # Find appropriate strikes for spreads based on direction
        if direction == Direction.BULLISH:
            # Bull put spread: sell put, buy lower put
            for i, short_strike_data in enumerate(strikes):
                # Check if this strike has appropriate delta for short leg (negative for puts)
                if (short_delta_range[0] <= abs(short_strike_data.delta) <= short_delta_range[1] and
                    short_strike_data.delta < 0 and
                    short_strike_data.put_value is not None and
                    short_strike_data.put_value > 0):

                    # Find a long strike that is lower by a reasonable amount
                    # Use default width if not specified
                    actual_width = spread_width or Decimal('5.0')
                    long_strike_target = short_strike_data.strike - actual_width
                    long_strike_data = None

                    # Find the strike closest to our long strike target (but lower)
                    for j in range(i-1, -1, -1):  # Look at lower strikes
                        if strikes[j].strike <= long_strike_target and strikes[j].put_value > 0:
                            long_strike_data = strikes[j]
                            break

                    if long_strike_data:
                        # Calculate spread metrics
                        credit = short_strike_data.put_value - long_strike_data.put_value
                        max_profit = credit * 100  # Convert to dollars
                        max_loss = (short_strike_data.strike - long_strike_data.strike - credit) * 100  # Convert to dollars

                        # Calculate POP based on short vs long strikes vs underlying
                        underlying_price = short_strike_data.stock_price
                        est_pop = Decimal('0.70') if credit > 0 else Decimal('0')  # Placeholder calculation

                        # Use feature bundle for liquidity check
                        liquidity_ok = (feature_bundle.liquidity.liquidity_tag.value in ["good", "ok"]) if hasattr(feature_bundle, 'liquidity') else True

                        if liquidity_ok:  # Only include if liquidity is good
                            candidate = CandidateTrade(
                                symbol=symbol,
                                strategy_type=StrategyType.BULL_PUT_SPREAD,
                                direction=direction,
                                expiry_date=expir_date,
                                dte=short_strike_data.dte,
                                short_strike=short_strike_data.strike,
                                long_strike=long_strike_data.strike,
                                option_side="put",
                                entry_debit_credit=credit,
                                is_credit=True,  # Credit spreads
                                max_profit=max_profit,
                                max_loss=max_loss,
                                breakeven_price=short_strike_data.strike - credit,
                                est_pop=est_pop
                            )

                            candidates.append(candidate)

        elif direction == Direction.BEARISH:
            # Bear call spread: sell call, buy higher call
            for i, short_strike_data in enumerate(strikes):
                # Check if this strike has appropriate delta for short leg (positive for calls)
                if (short_delta_range[0] <= short_strike_data.delta <= short_delta_range[1] and
                    short_strike_data.delta > 0 and
                    short_strike_data.call_value is not None and
                    short_strike_data.call_value > 0):

                    # Find a long strike that is higher by a reasonable amount
                    actual_width = spread_width or Decimal('5.0')
                    long_strike_target = short_strike_data.strike + actual_width
                    long_strike_data = None

                    # Find the strike closest to our long strike target (but higher)
                    for j in range(i+1, len(strikes)):  # Look at higher strikes
                        if strikes[j].strike >= long_strike_target and strikes[j].call_value > 0:
                            long_strike_data = strikes[j]
                            break

                    if long_strike_data:
                        # Calculate spread metrics
                        credit = short_strike_data.call_value - long_strike_data.call_value
                        max_profit = credit * 100  # Convert to dollars
                        max_loss = (long_strike_data.strike - short_strike_data.strike - credit) * 100  # Convert to dollars

                        # Calculate POP based on short vs long strikes vs underlying
                        underlying_price = short_strike_data.stock_price
                        est_pop = Decimal('0.70') if credit > 0 else Decimal('0')  # Placeholder calculation

                        # Use feature bundle for liquidity check
                        liquidity_ok = (feature_bundle.liquidity.liquidity_tag.value in ["good", "ok"]) if hasattr(feature_bundle, 'liquidity') else True

                        if liquidity_ok:  # Only include if liquidity is good
                            candidate = CandidateTrade(
                                symbol=symbol,
                                strategy_type=StrategyType.BEAR_CALL_SPREAD,
                                direction=direction,
                                expiry_date=expir_date,
                                dte=short_strike_data.dte,
                                short_strike=short_strike_data.strike,
                                long_strike=long_strike_data.strike,
                                option_side="call",
                                entry_debit_credit=credit,
                                is_credit=True,  # Credit spreads
                                max_profit=max_profit,
                                max_loss=max_loss,
                                breakeven_price=short_strike_data.strike + credit,
                                est_pop=est_pop
                            )

                            candidates.append(candidate)

    return candidates


def calculate_conviction(
    advisor_component: Decimal,
    sentiment_score: Decimal,
    macro_score: Decimal,
    is_leveraged_etf: bool = False,
    feature_bundle: Optional[SymbolFeatureBundle] = None  # Added to check for conflicts
) -> Tuple[Decimal, List[str]]:
    """
    Calculate conviction score with quant-first and conflict rules
    Returns (conviction, flags)
    """
    flags = []

    # Base calculation: 0.6 * advisor_component + 0.3 * sentiment + 0.1 * macro
    base_conviction = (Decimal('0.6') * advisor_component +
                      Decimal('0.3') * sentiment_score +
                      Decimal('0.1') * macro_score)

    # Quant-first rule: if advisor_component < 60, sentiment cannot push conviction to >=70
    if advisor_component < Decimal('60'):
        if base_conviction >= Decimal('70'):
            flags.append("quant_first_rule_applied")
            # Cap conviction at 69.9
            capped_conviction = min(base_conviction, Decimal('69.9'))
            return capped_conviction, flags
        else:
            final_conviction = base_conviction
    else:
        final_conviction = base_conviction

    # Conflict rule: if advisor_component >= 82 AND sentiment_score <= 30
    # Use heavier quant weight and cap at 82
    if advisor_component >= Decimal('82') and sentiment_score <= Decimal('30'):
        conflict_conviction = (Decimal('0.7') * advisor_component +
                              Decimal('0.2') * sentiment_score +
                              Decimal('0.1') * macro_score)
        final_conviction = min(conflict_conviction, Decimal('82.0'))
        flags.append("conflict_news_vs_quant_applied")

    # Additional adjustments for leveraged ETFs
    if is_leveraged_etf:
        flags.append("leveraged_etf")
        # For leveraged ETFs, we might apply stricter filters in practice

    return final_conviction, flags


def filter_candidates_by_pop(candidates: List[CandidateTrade],
                           is_leveraged_etf: bool) -> List[CandidateTrade]:
    """Filter candidates by probability of profit"""
    filtered_candidates = []

    # Define different POP thresholds based on whether it's a leveraged ETF
    min_pop_threshold = Decimal('0.70') if is_leveraged_etf else Decimal('0.60')

    for candidate in candidates:
        if candidate.est_pop and candidate.est_pop >= min_pop_threshold:
            filtered_candidates.append(candidate)

    return filtered_candidates


def filter_candidates_by_liquidity(candidates: List[CandidateTrade],
                                 liquidity_features) -> List[CandidateTrade]:
    """Filter candidates by liquidity criteria"""
    filtered_candidates = []

    # This would check bid/ask spreads, volume, confidence, etc.
    # For now, using a simple check with liquidity tag
    liquidity_ok_threshold = getattr(liquidity_features, 'liquidity_tag', None) not in ["bad"]

    for candidate in candidates:
        # In a real implementation, we would check each candidate's strikes for liquidity
        # For now, just apply the general liquidity filter
        if liquidity_ok_threshold:
            filtered_candidates.append(candidate)

    return filtered_candidates


def apply_global_filters(candidates: List[CandidateTrade],
                        max_new_trades_per_day: int = 3,
                        max_positions_per_symbol: int = 2,
                        max_leveraged_spread_positions: int = 2) -> List[CandidateTrade]:
    """
    Apply global filters and position caps
    Note: This function would need access to current state from DB to truly implement caps
    This is a simplified version for demonstration
    """
    # Sort by conviction descending
    sorted_candidates = sorted(candidates, key=lambda x: x.conviction, reverse=True)

    # In a real implementation, we would check against actual database counts
    # This is just a placeholder implementation
    return sorted_candidates[:max_new_trades_per_day]


def build_candidate_trades(
    symbol: str,
    symbol_type: SymbolType,
    feature_bundle: SymbolFeatureBundle,
    strikes_data: List[OratsStrikeRow],
    sentiment_score: Decimal,
    macro_score: Decimal,
    atr_20: Decimal,
    min_conviction: Decimal = Decimal('70'),
    min_pop_normal_spread: Decimal = Decimal('0.60'),
    min_pop_leveraged_spread: Decimal = Decimal('0.70')
) -> List[CandidateTrade]:
    """
    Build all candidate trades for a single symbol following the exact pipeline from the spec
    """
    candidates = []

    # 1. Determine direction
    direction = determine_direction(feature_bundle, sentiment_score, macro_score)

    # 2. Skip if direction is neutral
    if direction == Direction.NEUTRAL:
        return []

    # 3. Select instrument type
    instrument_type = select_instrument_type(
        symbol,
        symbol_type,
        direction,
        feature_bundle.vol.vol_regime_tag
    )

    if not instrument_type:
        return []

    # 4. Apply "don't chase" logic
    should_block, chase_reason = apply_dont_chase_logic(
        feature_bundle,
        direction,
        instrument_type,
        atr_20
    )

    if should_block and instrument_type in [StrategyType.LONG_CALL, StrategyType.LONG_PUT]:
        # For long options, block if chasing; but credit spreads might still be allowed
        return []

    # 5. Generate candidates based on instrument type
    is_leveraged_etf = symbol in ["TQQQ", "SQQQ", "SPXL"]

    if instrument_type in [StrategyType.LONG_CALL, StrategyType.LONG_PUT]:
        # Long options: 30-60 DTE
        dte_range = (30, 60)
        candidates = build_long_option_candidates(
            symbol=symbol,
            direction=direction,
            strikes_data=strikes_data,
            feature_bundle=feature_bundle,
            dte_min=dte_range[0],
            dte_max=dte_range[1]
        )
    elif instrument_type in [StrategyType.BULL_PUT_SPREAD, StrategyType.BEAR_CALL_SPREAD]:
        # Credit spreads: 30-100 DTE (30-60 for leveraged ETFs)
        dte_range = (30, 60) if is_leveraged_etf else (30, 100)
        candidates = build_spread_candidates(
            symbol=symbol,
            direction=direction,
            strikes_data=strikes_data,
            feature_bundle=feature_bundle,  # Pass feature_bundle for liquidity check
            dte_min=dte_range[0],
            dte_max=dte_range[1]
        )

    # 6. Filter by liquidity
    candidates = filter_candidates_by_liquidity(candidates, feature_bundle.liquidity)

    # 7. Filter by POP
    candidates = filter_candidates_by_pop(candidates, is_leveraged_etf)

    # 8. Calculate conviction for each candidate
    processed_candidates = []
    for candidate in candidates:
        conviction, flags = calculate_conviction(
            advisor_component=feature_bundle.advisor_component,
            sentiment_score=sentiment_score,
            macro_score=macro_score,
            is_leveraged_etf=is_leveraged_etf
        )

        # Update candidate with calculated values
        candidate.conviction = conviction
        candidate.advisor_component = feature_bundle.advisor_component
        candidate.sentiment_score = sentiment_score
        candidate.macro_score = macro_score
        candidate.flags = flags

        # Apply minimum conviction filter
        if conviction >= min_conviction:
            processed_candidates.append(candidate)

    return processed_candidates


def build_trading_ideas(
    symbol_universe: List[Tuple[str, SymbolType]],  # List of (ticker, type)
    feature_bundles: Dict[str, SymbolFeatureBundle],
    strikes_data: Dict[str, List[OratsStrikeRow]],  # Dict of {symbol: [strikes]}
    sentiment_scores: Dict[str, Decimal],  # Dict of {symbol: sentiment_score}
    macro_score: Decimal,
    atr_values: Dict[str, Decimal],  # Dict of {symbol: atr_value}
    min_conviction: Decimal = Decimal('70'),
    max_trades_per_scan: int = 5
) -> List[CandidateTrade]:
    """
    Main function to build trading ideas for all symbols in the universe
    Following the exact pipeline specification
    """
    all_candidates = []

    for symbol, symbol_type in symbol_universe:
        feature_bundle = feature_bundles.get(symbol)
        symbol_strikes = strikes_data.get(symbol, [])
        sentiment_score = sentiment_scores.get(symbol, Decimal('50'))  # Default to neutral
        atr_20 = atr_values.get(symbol, Decimal('2.0'))  # Default ATR

        if not feature_bundle:
            continue  # Skip if we don't have features for this symbol

        # Generate trade candidates for this symbol
        symbol_candidates = build_candidate_trades(
            symbol=symbol,
            symbol_type=symbol_type,
            feature_bundle=feature_bundle,
            strikes_data=symbol_strikes,
            sentiment_score=sentiment_score,
            macro_score=macro_score,
            atr_20=atr_20,
            min_conviction=min_conviction
        )

        all_candidates.extend(symbol_candidates)

    # Apply global filters and limits
    # In a real implementation, this would also consider daily caps, etc.
    # For now, just sort by conviction and apply scan limit
    all_candidates.sort(key=lambda x: x.conviction, reverse=True)
    top_candidates = all_candidates[:max_trades_per_scan]

    return top_candidates