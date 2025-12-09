from sqlalchemy import Column, Integer, String, Boolean, DateTime, Date, Numeric, Text, ForeignKey, JSON, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base
from decimal import Decimal
from datetime import datetime, date


class Symbol(Base):
    """
    Table: symbols
    Universe of tradable underlyings.
    """
    __tablename__ = "symbols"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String, unique=True, nullable=False, index=True)  # e.g. 'SPY', 'AAPL'
    name = Column(String)  # optional descriptive name
    type = Column(String, nullable=False)  # 'INDEX', 'ETF', 'LEVERAGED_ETF', 'STOCK'
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    recommendations = relationship("Recommendation", back_populates="symbol")
    positions = relationship("Position", back_populates="symbol")
    sentiment_snapshots = relationship("SentimentSnapshot", back_populates="symbol")


class Setting(Base):
    """
    Table: settings
    Key-value configuration store for strategy/system settings.
    """
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, nullable=False)  # e.g. 'min_conviction'
    value = Column(Text, nullable=False)  # e.g. '70'
    description = Column(Text)  # description of the setting
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class MacroSnapshot(Base):
    """
    Table: macro_snapshots
    Stores daily macro state from FRED.
    """
    __tablename__ = "macro_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    as_of_date = Column(Date, unique=True, nullable=False)  # e.g. the date for which this macro state applies

    risk_on_off_score = Column(Numeric(5, 2), nullable=False)  # 0–100
    rates_trend_tag = Column(String, nullable=False)  # 'rising', 'falling', 'flat'
    curve_tag = Column(String, nullable=False)  # 'normal', 'inverted', 'flat'

    raw_payload = Column(JSONB)  # optional: raw FRED series values
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (Index('idx_macro_snapshots_as_of_date', 'as_of_date'),)


class SentimentSnapshot(Base):
    """
    Table: sentiment_snapshots
    Per-symbol sentiment from LLM + news.
    """
    __tablename__ = "sentiment_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbols.id", ondelete="CASCADE"), nullable=False)
    as_of_time = Column(DateTime(timezone=True), nullable=False)  # when this sentiment was computed

    sentiment_score = Column(Numeric(5, 2), nullable=False)  # 0–100
    tone_tag = Column(String, nullable=False)  # 'very_bearish', 'bearish', 'neutral', 'bullish', 'very_bullish'

    summary_bullets = Column(JSONB)  # list of strings
    risk_flags = Column(JSONB)  # list of strings

    source_model = Column(String)  # which LLM/model was used
    raw_request = Column(JSONB)  # optional for debug
    raw_response = Column(JSONB)  # optional for debug

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    symbol = relationship("Symbol", back_populates="sentiment_snapshots")

    __table_args__ = (
        Index('idx_sentiment_snapshots_symbol_time', 'symbol_id', 'as_of_time'),
    )


class Scan(Base):
    """
    Table: scans
    Represents a single market scan run (every 15 minutes).
    """
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    started_at = Column(DateTime(timezone=True), nullable=False)
    completed_at = Column(DateTime(timezone=True))
    status = Column(String, nullable=False)  # 'SUCCESS', 'FAILED', 'PARTIAL'

    market_session_tag = Column(String, nullable=False)  # 'REGULAR', 'PRE', 'POST', 'CLOSED'
    notes = Column(Text)  # optional error or info message

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    recommendations = relationship("Recommendation", back_populates="scan")

    __table_args__ = (Index('idx_scans_started_at', 'started_at'),)


class Recommendation(Base):
    """
    Table: recommendations
    Trade recommendations associated with a particular scan.
    """
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id", ondelete="CASCADE"), nullable=False)
    symbol_id = Column(Integer, ForeignKey("symbols.id", ondelete="CASCADE"), nullable=False)

    # Strategy
    strategy_type = Column(String, nullable=False)  # 'LONG_CALL', 'LONG_PUT', 'BULL_PUT_SPREAD', 'BEAR_CALL_SPREAD'
    direction = Column(String, nullable=False)  # 'bullish', 'bearish'

    expiry_date = Column(Date, nullable=False)
    dte = Column(Integer, nullable=False)

    # Structure: for long options, only short leg fields are used
    short_strike = Column(Numeric(18, 4))
    long_strike = Column(Numeric(18, 4))
    option_side = Column(String)  # 'call' or 'put' for long trades (nullable for spreads if not needed)

    # Pricing & risk at time of recommendation
    entry_debit_credit = Column(Numeric(18, 6), nullable=False)  # positive number (debit or credit; sign stored separately)
    is_credit = Column(Boolean, nullable=False)  # TRUE for credit spreads, FALSE for debits/longs
    max_profit = Column(Numeric(18, 6), nullable=False)
    max_loss = Column(Numeric(18, 6), nullable=False)
    breakeven_price = Column(Numeric(18, 6))
    est_pop = Column(Numeric(5, 4))  # probability of profit estimate (0–1)

    margin_required = Column(Numeric(18, 6))  # advisory only

    # Scoring
    advisor_component = Column(Numeric(5, 2), nullable=False)  # quant-only score (0–100)
    sentiment_score = Column(Numeric(5, 2), nullable=False)  # latest sentiment (0–100)
    macro_score = Column(Numeric(5, 2), nullable=False)  # macro risk_on_off_score (0–100)
    conviction = Column(Numeric(5, 2), nullable=False)  # final 0–100

    flags = Column(JSONB)  # e.g. ["conflict_news_vs_quant", "leveraged_etf", "don_t_chase_filtered"]

    explanation_short = Column(Text)  # short text explanation
    explanation_details = Column(JSONB)  # structured explanation (LLM output)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    scan = relationship("Scan", back_populates="recommendations")
    symbol = relationship("Symbol", back_populates="recommendations")
    position = relationship("Position", back_populates="recommendation")

    __table_args__ = (
        Index('idx_recommendations_scan_id', 'scan_id'),
        Index('idx_recommendations_symbol_expiry', 'symbol_id', 'expiry_date'),
        Index('idx_recommendations_conviction_desc', 'conviction'),
    )


class Position(Base):
    """
    Table: positions
    Tracks trades the user actually executed (manually flagged).
    """
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id", ondelete="SET NULL"))  # Can be null if not from a recommendation
    symbol_id = Column(Integer, ForeignKey("symbols.id", ondelete="CASCADE"), nullable=False)

    strategy_type = Column(String, nullable=False)  # same as recommendation
    direction = Column(String, nullable=False)  # 'bullish', 'bearish'

    expiry_date = Column(Date, nullable=False)
    dte_at_entry = Column(Integer, nullable=False)  # DTE when position was opened
    quantity = Column(Integer, nullable=False)  # number of spreads / contracts (positive integer)

    entry_time = Column(DateTime(timezone=True), nullable=False)
    entry_price = Column(Numeric(18, 6), nullable=False)  # per-unit debit/credit
    is_credit = Column(Boolean, nullable=False)

    # Live tracking
    current_price = Column(Numeric(18, 6))
    pnl_pct = Column(Numeric(7, 3))  # current P&L as % of max loss or premium
    dte_current = Column(Integer)  # updated daily

    # Scores at entry and now
    conviction_entry = Column(Numeric(5, 2), nullable=False)
    advisor_component_entry = Column(Numeric(5, 2), nullable=False)
    sentiment_score_entry = Column(Numeric(5, 2), nullable=False)
    macro_score_entry = Column(Numeric(5, 2), nullable=False)

    conviction_now = Column(Numeric(5, 2))
    advisor_component_now = Column(Numeric(5, 2))
    sentiment_score_now = Column(Numeric(5, 2))
    macro_score_now = Column(Numeric(5, 2))

    # Exit signals
    last_exit_action = Column(String)  # 'EXIT_NOW', 'HOLD', 'REDUCE_SIZE', 'AVERAGE_DOWN_ONCE'
    last_exit_reason = Column(Text)
    last_exit_decided_at = Column(DateTime(timezone=True))

    # Position lifecycle
    status = Column(String, nullable=False)  # 'OPEN', 'PARTIALLY_CLOSED', 'CLOSED'
    closed_time = Column(DateTime(timezone=True))
    realized_pnl_pct = Column(Numeric(7, 3))  # realized % on position
    notes = Column(Text)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    recommendation = relationship("Recommendation", back_populates="position")
    symbol = relationship("Symbol", back_populates="positions")

    __table_args__ = (
        Index('idx_positions_symbol_status', 'symbol_id', 'status'),
        Index('idx_positions_expiry_date', 'expiry_date'),
        Index('idx_positions_entry_time_desc', 'entry_time'),
    )


class Log(Base):
    """
    Table: logs
    Stores errors, warnings, and key events for display in the Logs tab and debugging.
    """
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    level = Column(String, nullable=False)  # 'INFO', 'WARNING', 'ERROR'
    source = Column(String, nullable=False)  # e.g. 'scheduler', 'orats_client', 'llm_client', 'advisor', etc.
    message = Column(Text, nullable=False)
    details = Column(JSONB)  # structured context (exception info, payloads, identifiers)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index('idx_logs_created_at', 'created_at'),
        Index('idx_logs_level_created_at', 'level', 'created_at'),
    )


class LLMCall(Base):
    """
    Table: llm_calls (optional)
    This is optional but useful for debugging LLM behavior.
    """
    __tablename__ = "llm_calls"

    id = Column(Integer, primary_key=True, index=True)
    call_type = Column(String, nullable=False)  # 'NEWS_SENTIMENT', 'EXIT_DECISION', 'EXPLANATION'
    model_name = Column(String)
    symbol_id = Column(Integer, ForeignKey("symbols.id", ondelete="SET NULL"))
    position_id = Column(Integer, ForeignKey("positions.id", ondelete="SET NULL"))
    recommendation_id = Column(Integer, ForeignKey("recommendations.id", ondelete="SET NULL"))

    request_payload = Column(JSONB, nullable=False)
    response_payload = Column(JSONB)
    success = Column(Boolean, nullable=False)
    error_message = Column(Text)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    symbol = relationship("Symbol")
    position = relationship("Position")
    recommendation = relationship("Recommendation")

    __table_args__ = (
        Index('idx_llm_calls_type_created_at', 'call_type', 'created_at'),
        Index('idx_llm_calls_symbol_created_at', 'symbol_id', 'created_at'),
    )