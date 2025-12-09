from enum import Enum


class StrategyType(str, Enum):
    LONG_CALL = "LONG_CALL"
    LONG_PUT = "LONG_PUT"
    BULL_PUT_SPREAD = "BULL_PUT_SPREAD"
    BEAR_CALL_SPREAD = "BEAR_CALL_SPREAD"


class PositionStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_CLOSED = "PARTIALLY_CLOSED"
    CLOSED = "CLOSED"


class ExitAction(str, Enum):
    EXIT_NOW = "EXIT_NOW"
    HOLD = "HOLD"
    REDUCE_SIZE = "REDUCE_SIZE"
    AVERAGE_DOWN_ONCE = "AVERAGE_DOWN_ONCE"


class SymbolType(str, Enum):
    INDEX = "INDEX"
    ETF = "ETF"
    LEVERAGED_ETF = "LEVERAGED_ETF"
    STOCK = "STOCK"


class MarketSessionTag(str, Enum):
    REGULAR = "REGULAR"
    PRE = "PRE"
    POST = "POST"
    CLOSED = "CLOSED"


class ToneTag(str, Enum):
    VERY_BEARISH = "very_bearish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    BULLISH = "bullish"
    VERY_BULLISH = "very_bullish"


class TrendRegimeTag(str, Enum):
    BULL = "bull"
    BEAR = "bear"
    CHOP = "chop"


class VolRegimeTag(str, Enum):
    CHEAP = "cheap"
    EXPENSIVE = "expensive"
    NORMAL = "normal"


class EarningsRiskTag(str, Enum):
    NONE = "none"
    FAR = "far"
    APPROACHING = "approaching"
    NEAR_SMALL = "near_small"
    NEAR_LARGE = "near_large"


class LiquidityTag(str, Enum):
    GOOD = "good"
    OK = "ok"
    BAD = "bad"


class Direction(str, Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


class ScanStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"


class LogLevel(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    DEBUG = "DEBUG"


class RateTrendTag(str, Enum):
    RISING = "rising"
    FALLING = "falling"
    FLAT = "flat"


class CurveTag(str, Enum):
    NORMAL = "normal"
    INVERTED = "inverted"
    FLAT = "flat"


class MarketSessionTag(str, Enum):
    REGULAR = "REGULAR"
    PRE = "PRE"
    POST = "POST"
    CLOSED = "CLOSED"