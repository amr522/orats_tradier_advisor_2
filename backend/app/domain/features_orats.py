from decimal import Decimal
from datetime import date
from typing import Dict, Optional
from app.domain.orats_raw import OratsCoreSnapshot, OratsSummarySnapshot
from app.domain.features_structs import (
    SymbolFeatureBundle,
    TrendFeatures,
    VolRegimeFeatures,
    SkewFeatures,
    EarningsFeatures,
    LiquidityFeatures,
    MacroFeatures
)
from app.domain.features_ta import TAOutputs
from app.utils.enums import (
    TrendRegimeTag,
    VolRegimeTag,
    EarningsRiskTag,
    LiquidityTag
)


def build_trend_features(orats_core: OratsCoreSnapshot, ta_outputs: TAOutputs) -> TrendFeatures:
    """Build trend features from ORATS core data and TA outputs"""
    return TrendFeatures(
        change_1m_pct=orats_core.stk_px_chng_1m,
        change_6m_pct=orats_core.stk_px_chng_6m,
        change_1y_pct=orats_core.stk_px_chng_1y,
        beta_1m=orats_core.beta_1m,
        beta_1y=orats_core.beta_1y,
        correl_spy_1m=orats_core.correl_spy_1m,
        correl_spy_1y=orats_core.correl_spy_1y,
        correl_etf_1m=orats_core.correl_etf_1m,
        correl_etf_1y=orats_core.correl_etf_1y,
        adx_14=ta_outputs.adx_14,
        trend_regime_tag=ta_outputs.regime_tag,
        direction=ta_outputs.direction
    )


def build_vol_regime_features(orats_summary: OratsSummarySnapshot) -> VolRegimeFeatures:
    """Build volatility regime features from ORATS summary data"""
    # Calculate simple term-structure slope: iv_30d - iv_90d
    term_structure_slope = orats_summary.iv_30d - orats_summary.iv_90d

    # Determine volatility regime tag
    iv_percentile_1y = orats_summary.iv_pctile_1y
    iv_hv_ratio = orats_summary.iv_30d / orats_summary.or_hv_xern_20d if orats_summary.or_hv_xern_20d != 0 else Decimal('1.0')

    vol_regime_tag = VolRegimeTag.NORMAL
    if iv_percentile_1y < 20 and iv_hv_ratio < 1.0:  # Cheap conditions
        vol_regime_tag = VolRegimeTag.CHEAP
    elif iv_percentile_1y > 80 and iv_hv_ratio > 1.2:  # Expensive conditions
        vol_regime_tag = VolRegimeTag.EXPENSIVE

    return VolRegimeFeatures(
        iv_30d=orats_summary.iv_30d,
        iv_60d=orats_summary.iv_60d,
        iv_90d=orats_summary.iv_90d,
        iv_6m=orats_summary.iv_6m,
        iv_1y=orats_summary.iv_1y,
        or_hv_xern_20d=orats_summary.or_hv_xern_20d,
        or_hv_xern_60d=orats_summary.or_hv_xern_60d,
        or_hv_xern_252d=orats_summary.or_hv_xern_252d,
        iv_pctile_1y=orats_summary.iv_pctile_1y,
        iv_hv_xern_ratio=orats_summary.iv_30d / orats_summary.or_hv_xern_20d if orats_summary.or_hv_xern_20d != 0 else Decimal('1.0'),
        iv_spy_ratio=orats_summary.iv_spy_ratio if orats_summary.iv_spy_ratio != 0 else None,
        iv_etf_ratio=orats_summary.iv_etf_ratio if orats_summary.iv_etf_ratio != 0 else None,
        term_structure_slope=term_structure_slope,
        vol_regime_tag=vol_regime_tag
    )


def build_skew_features(orats_summary: OratsSummarySnapshot) -> SkewFeatures:
    """Build skew features from ORATS summary data"""
    return SkewFeatures(
        slope=orats_summary.r_slp_30,  # 30-day slope
        slope_pctile=orats_summary.slope_pctile,
        slope_avg_1m=orats_summary.slope_avg_1m,
        slope_avg_1y=orats_summary.slope_avg_1y,
        deriv=orats_summary.r_drv_30  # 30-day derivative
    )


def build_earnings_features(orats_core: OratsCoreSnapshot) -> EarningsFeatures:
    """Build earnings features from ORATS core data"""

    # Determine earnings risk tag based on weeks to next earnings
    weeks_to_next = orats_core.wks_next_ern
    earnings_risk_tag = EarningsRiskTag.NONE

    if weeks_to_next is None:
        earnings_risk_tag = EarningsRiskTag.NONE
    elif weeks_to_next > 3:
        earnings_risk_tag = EarningsRiskTag.FAR
    elif weeks_to_next > 1:
        earnings_risk_tag = EarningsRiskTag.APPROACHING
    else:  # <= 1 week
        implied_move = orats_core.implied_earnings_move if orats_core.implied_earnings_move else Decimal('0')
        avg_move = orats_core.abs_avg_ern_mv

        if implied_move > avg_move * Decimal('1.5'):  # If implied move is significantly larger than historical
            earnings_risk_tag = EarningsRiskTag.NEAR_LARGE
        else:
            earnings_risk_tag = EarningsRiskTag.NEAR_SMALL

    # Determine if inside earnings window (e.g. <=1 week)
    earnings_window = weeks_to_next is not None and weeks_to_next <= 1

    return EarningsFeatures(
        weeks_to_next=weeks_to_next,
        implied_earnings_move=orats_core.implied_earnings_move,
        abs_avg_ern_mv=orats_core.abs_avg_ern_mv,
        ern_mv_stdv=orats_core.ern_mv_stdv,
        earnings_risk_tag=earnings_risk_tag,
        earnings_window=earnings_window
    )


def build_liquidity_features(orats_core: OratsCoreSnapshot) -> LiquidityFeatures:
    """Build liquidity features from ORATS core data"""

    # Determine liquidity tag based on market width, volume, and confidence
    confidence = orats_core.confidence
    avg_opt_volu = orats_core.avg_opt_volu_20d
    mkt_width_vol = orats_core.mkt_width_vol

    liquidity_tag = LiquidityTag.OK
    if confidence > 0.8 and avg_opt_volu > 100000 and mkt_width_vol < 2.0:  # High confidence, high volume, tight markets
        liquidity_tag = LiquidityTag.GOOD
    elif confidence < 0.3 or avg_opt_volu < 50000 or mkt_width_vol > 5.0:  # Low confidence, low volume, wide markets
        liquidity_tag = LiquidityTag.BAD

    return LiquidityFeatures(
        stock_volume=orats_core.stk_volu,
        avg_opt_volu_20d=orats_core.avg_opt_volu_20d,
        oi=orats_core.c_oi + orats_core.p_oi,  # Total open interest (calls + puts)
        mkt_width_vol=orats_core.mkt_width_vol,
        confidence=orats_core.confidence,
        liquidity_tag=liquidity_tag
    )


def build_macro_features(macro_snapshot: Optional[Dict] = None) -> MacroFeatures:
    """Build macro features from FRED data"""
    # For now using default values; in real implementation, we'd use the macro snapshot data
    risk_on_off_score = Decimal('50.0')  # Default mid-range
    rates_trend_tag = "flat"  # Default
    curve_tag = "normal"  # Default

    if macro_snapshot:
        risk_on_off_score = macro_snapshot.get('risk_on_off_score', Decimal('50.0'))
        rates_trend_tag = macro_snapshot.get('rates_trend_tag', 'flat')
        curve_tag = macro_snapshot.get('curve_tag', 'normal')

    return MacroFeatures(
        risk_on_off_score=risk_on_off_score,
        rates_trend_tag=rates_trend_tag,
        curve_tag=curve_tag
    )


def compute_advisor_component(trend: TrendFeatures, vol: VolRegimeFeatures,
                              skew: SkewFeatures, earnings: EarningsFeatures,
                              liquidity: LiquidityFeatures) -> Decimal:
    """
    Compute the advisor_component score (0-100) based on ORATS + TA features only
    This is the pure quant brain - no sentiment, no macro
    """
    # Initialize score components
    trend_score = Decimal('0')
    vol_score = Decimal('0')
    liquidity_score = Decimal('0')
    earnings_score = Decimal('0')

    # Trend component (0-30 points)
    # Strong positive trend gets higher score
    if trend.trend_regime_tag == TrendRegimeTag.BULL:
        trend_score = Decimal('25')
    elif trend.trend_regime_tag == TrendRegimeTag.BEAR:
        # Subtract points for bear trend if we're looking for bullish opportunities
        trend_score = Decimal('5')
    else:  # Chop
        trend_score = Decimal('15')

    # Add points based on trend strength (rate of change)
    roc_1m = abs(trend.change_1m_pct)
    roc_6m = abs(trend.change_6m_pct)
    if roc_1m > Decimal('0.05') or roc_6m > Decimal('0.10'):  # Strong trend
        trend_score += Decimal('5')

    # Volatility component (0-25 points)
    # Determine if vol is favorable for strategy type
    if vol.vol_regime_tag == VolRegimeTag.EXPENSIVE:
        # Good for credit spreads
        vol_score = Decimal('20')
    elif vol.vol_regime_tag == VolRegimeTag.CHEAP:
        # Good for long options
        vol_score = Decimal('20')
    else:  # Normal
        vol_score = Decimal('15')

    # Skew component (0-15 points)
    # Determine if skew is favorable
    if abs(skew.slope) < Decimal('2.0'):
        # Relatively balanced skew
        skew_score = Decimal('12')
    else:
        # Potentially favorable skew depending on strategy
        skew_score = Decimal('8')

    # Liquidity component (0-20 points)
    if liquidity.liquidity_tag == LiquidityTag.GOOD:
        liquidity_score = Decimal('20')
    elif liquidity.liquidity_tag == LiquidityTag.OK:
        liquidity_score = Decimal('12')
    else:  # BAD
        liquidity_score = Decimal('5')

    # Earnings component (0-10 points)
    if earnings.earnings_risk_tag in [EarningsRiskTag.NONE, EarningsRiskTag.FAR]:
        earnings_score = Decimal('10')
    elif earnings.earnings_risk_tag == EarningsRiskTag.APPROACHING:
        earnings_score = Decimal('5')
    else:  # NEAR_SMALL, NEAR_LARGE
        earnings_score = Decimal('2')

    # Combine all components (max 100)
    total_score = min(Decimal('100'), trend_score + vol_score + skew_score + liquidity_score + earnings_score)

    return total_score


def build_symbol_feature_bundle(
    symbol: str,
    orats_core: OratsCoreSnapshot,
    orats_summary: OratsSummarySnapshot,
    ta_outputs: TAOutputs,
    macro_snapshot: Optional[Dict] = None
) -> SymbolFeatureBundle:
    """
    Build a complete SymbolFeatureBundle from ORATS data, TA outputs, and macro data
    """
    # Build individual feature sets
    trend = build_trend_features(orats_core, ta_outputs)
    vol = build_vol_regime_features(orats_summary)
    skew = build_skew_features(orats_summary)
    earnings = build_earnings_features(orats_core)
    liquidity = build_liquidity_features(orats_core)
    macro = build_macro_features(macro_snapshot)

    # Compute the advisor component (pure quant score)
    advisor_component = compute_advisor_component(trend, vol, skew, earnings, liquidity)

    return SymbolFeatureBundle(
        symbol=symbol,
        trend=trend,
        vol=vol,
        skew=skew,
        earnings=earnings,
        liquidity=liquidity,
        macro=macro,
        advisor_component=advisor_component,
        as_of_date=orats_core.trade_date
    )