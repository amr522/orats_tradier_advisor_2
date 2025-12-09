from pydantic import BaseModel
from decimal import Decimal
from datetime import datetime
from typing import List, Optional, Dict, Any
from app.utils.enums import StrategyType, ExitAction, Direction, SymbolType, TrendRegimeTag, VolRegimeTag, EarningsRiskTag, LiquidityTag


class PriceContext(BaseModel):
    last_price: Decimal
    change_1d_pct: Decimal
    change_5d_pct: Decimal
    change_1m_pct: Decimal


class ORATSContext(BaseModel):
    volatility_regime: Dict[str, Any]
    earnings: Dict[str, Any]
    trend: Dict[str, Any]
    liquidity: Dict[str, Any]
    field_explanations: Dict[str, str]


class HeadlineItem(BaseModel):
    source: str
    title: str
    snippet: str
    url: str
    timestamp: str  # ISO string format


class NewsSentimentRequest(BaseModel):
    symbol: str
    is_index_or_etf: bool
    price_context: PriceContext
    orats_context: ORATSContext
    macro_summary: Dict[str, Any]
    headlines: List[HeadlineItem]
    recent_sentiment_history: List[Decimal]


class NewsSentimentResponse(BaseModel):
    symbol: str
    sentiment_score: Decimal  # 0-100
    tone_tag: str  # 'very_bearish|bearish|neutral|bullish|very_bullish'
    summary_bullets: List[str]
    risk_flags: List[str]


class PositionEntryState(BaseModel):
    conviction_entry: Decimal
    advisor_component_entry: Decimal
    sentiment_score_entry: Decimal
    macro_score_entry: Decimal
    entry_price: Decimal
    entry_dte: int
    entry_timestamp: datetime


class PositionCurrentState(BaseModel):
    conviction_now: Decimal
    advisor_component_now: Decimal
    sentiment_score_now: Decimal
    macro_score_now: Decimal
    current_price: Decimal
    pnl_pct: Decimal
    dte_now: int
    is_gap_move: bool = False


class RiskFlags(BaseModel):
    near_earnings_window: bool
    macro_shift_against: bool
    vol_regime_changed: str  # 'up|down|flat'
    overextended_price_move: bool
    within_7_dte_and_loss: bool
    leveraged_etf: bool


class ExitDecisionRequest(BaseModel):
    symbol: str
    strategy_type: StrategyType
    allowed_actions: List[ExitAction]  # Pre-filtered by backend based on hard rules
    entry_state: PositionEntryState
    current_state: PositionCurrentState
    orats_context: ORATSContext
    ta_context: Dict[str, Any]
    risk_flags: RiskFlags


class ExitDecisionResponse(BaseModel):
    symbol: str
    chosen_action: ExitAction
    reason: str
    confidence: Optional[Decimal] = None  # 0-1 if the model self-estimates confidence


class CandidateTrade(BaseModel):
    expiry_date: str  # ISO date string
    dte: int
    short_strike: Optional[Decimal] = None
    long_strike: Optional[Decimal] = None
    option_side: Optional[str] = None  # 'call' or 'put' or None
    entry_debit_credit: Decimal
    is_credit: bool
    max_profit: Decimal
    max_loss: Decimal
    breakeven_price: Optional[Decimal] = None
    est_pop: Optional[Decimal] = None  # probability of profit estimate (0-1)
    advisor_component: Decimal
    conviction: Decimal


class TradeExplanationRequest(BaseModel):
    symbol: str
    strategy_type: StrategyType
    direction: Direction
    candidate_trade: CandidateTrade
    feature_bundle: Dict[str, Any]  # Contains trend, vol, earnings, liquidity, macro as dicts
    # field_explanations included in feature_bundle


class TradeExplanationResponse(BaseModel):
    symbol: str
    strategy_type: StrategyType
    short_paragraph: str      # 2-4 sentences
    bullet_points: List[str]


class ExitExplanationRequest(BaseModel):
    symbol: str
    strategy_type: StrategyType
    exit_decision: ExitDecisionResponse
    entry_state: PositionEntryState
    current_state: PositionCurrentState
    risk_flags: RiskFlags


class ExitExplanationResponse(BaseModel):
    symbol: str
    strategy_type: StrategyType
    short_paragraph: str      # 2-4 sentences
    bullet_points: List[str]