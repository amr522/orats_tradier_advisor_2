from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import List, Optional, Dict, Any
from app.utils.enums import (
    TrendRegimeTag,
    VolRegimeTag,
    EarningsRiskTag,
    LiquidityTag
)


@dataclass
class TrendFeatures:
    change_1m_pct: Decimal
    change_6m_pct: Decimal
    change_1y_pct: Decimal
    beta_1m: Decimal
    beta_1y: Decimal
    correl_spy_1m: Decimal
    correl_spy_1y: Decimal
    correl_etf_1m: Optional[Decimal]
    correl_etf_1y: Optional[Decimal]
    adx_14: Optional[Decimal]  # Technical indicator
    trend_regime_tag: TrendRegimeTag
    direction: str  # "up", "down", "neutral" - based on moving averages
    # Additional trend metrics from TA
    ta_metrics: Optional[Dict[str, Any]] = None


@dataclass
class VolRegimeFeatures:
    iv_30d: Decimal
    iv_60d: Decimal
    iv_90d: Decimal
    iv_6m: Decimal
    iv_1y: Decimal
    or_hv_xern_20d: Decimal
    or_hv_xern_60d: Decimal
    or_hv_xern_252d: Decimal
    iv_pctile_1y: Decimal
    iv_hv_xern_ratio: Decimal
    iv_spy_ratio: Optional[Decimal]
    iv_etf_ratio: Optional[Decimal]
    # Simple term-structure slope: iv_30d - iv_90d
    term_structure_slope: Decimal
    vol_regime_tag: VolRegimeTag
    # Additional volatility metrics
    vol_metrics: Optional[Dict[str, Any]] = None


@dataclass
class SkewFeatures:
    slope: Decimal
    slope_pctile: Decimal
    slope_avg_1m: Decimal
    slope_avg_1y: Decimal
    deriv: Optional[Decimal]  # Curvature terms
    # Additional skew metrics
    skew_metrics: Optional[Dict[str, Any]] = None


@dataclass
class EarningsFeatures:
    weeks_to_next: Optional[Decimal]
    implied_earnings_move: Optional[Decimal]
    abs_avg_ern_mv: Decimal
    ern_mv_stdv: Decimal
    earnings_risk_tag: EarningsRiskTag
    earnings_window: bool  # Inside near earnings window (e.g. ≤1 week)
    # Additional earnings metrics
    earnings_metrics: Optional[Dict[str, Any]] = None


@dataclass
class LiquidityFeatures:
    stock_volume: int
    avg_opt_volu_20d: int
    oi: int
    mkt_width_vol: Decimal
    confidence: Decimal
    liquidity_tag: LiquidityTag
    # Additional liquidity metrics
    liquidity_metrics: Optional[Dict[str, Any]] = None


@dataclass
class MacroFeatures:
    risk_on_off_score: Decimal  # 0-100
    rates_trend_tag: str  # "rising" | "falling" | "flat"
    curve_tag: str  # "normal" | "inverted" | "flat"
    # Additional macro metrics
    macro_metrics: Optional[Dict[str, Any]] = None


@dataclass
class SymbolFeatureBundle:
    symbol: str
    trend: TrendFeatures
    vol: VolRegimeFeatures
    skew: SkewFeatures
    earnings: EarningsFeatures
    liquidity: LiquidityFeatures
    macro: MacroFeatures
    # The pure quant brain score - no sentiment, no macro
    advisor_component: Decimal  # 0-100
    # Timestamps
    as_of_date: date
    # Additional context that might be useful
    context: Optional[Dict[str, Any]] = None