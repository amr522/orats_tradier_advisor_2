from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any
import numpy as np
from app.utils.enums import TrendRegimeTag


def _require_pandas():
    try:
        import pandas as pd  # type: ignore
        return pd
    except ImportError as e:
        raise RuntimeError("Pandas is required for TA computations but is not installed") from e


def calculate_true_range(high, low, prev_close):
    """
    Calculate True Range (TR) for ATR calculation
    TR = max[(high - low), abs(high - prev_close), abs(low - prev_close)]
    """
    pd = _require_pandas()

    tr1 = high - low
    tr2 = (high - prev_close.shift()).abs()
    tr3 = (low - prev_close.shift()).abs()

    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range


def calculate_atr(high, low, close, period: int = 20):
    """
    Calculate Average True Range (ATR) - a measure of volatility
    Uses Wilder's smoothing method (EMA with alpha = 1/n instead of 2/(n+1))
    """
    pd = _require_pandas()

    true_range = calculate_true_range(high, low, close)

    # Calculate initial ATR value (simple average of first period values)
    initial_atr = true_range.iloc[:period].mean()

    # Calculate subsequent values using Wilder's smoothing (1/n smoothing factor)
    atr_values = pd.Series(index=true_range.index, dtype='float64')
    atr_values.iloc[period-1] = initial_atr

    # Calculate subsequent ATR values using smoothing
    for i in range(period, len(true_range)):
        if i > period-1:  # Only calculate from period onwards
            atr_values.iloc[i] = (atr_values.iloc[i-1] * (period - 1) + true_range.iloc[i]) / period

    return atr_values


def calculate_directional_movement(high, low, period: int = 14):
    """
    Calculate +DM and -DM (Positive and Negative Directional Movements)
    """
    pd = _require_pandas()

    # Calculate directional movements
    up_move = high - high.shift(1)
    down_move = low.shift(1) - low

    # Determine Positive and Negative Directional Movements
    plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0), index=high.index)
    minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0), index=low.index)

    return plus_dm, minus_dm


def calculate_directional_indicators(high, low, close, period: int = 14):
    """
    Calculate +DI and -DI and TR (Positive and Negative Directional Indicators)
    """
    pd = _require_pandas()

    plus_dm, minus_dm = calculate_directional_movement(high, low, period)

    # Smooth the DM values using Wilder's smoothing method
    smoothed_plus_dm = pd.Series(dtype='float64', index=high.index)
    smoothed_minus_dm = pd.Series(dtype='float64', index=high.index)

    # Calculate initial smoothed values
    if len(plus_dm) >= period:
        smoothed_plus_dm.iloc[period-1] = plus_dm.iloc[:period].sum()
        smoothed_minus_dm.iloc[period-1] = minus_dm.iloc[:period].sum()

        # Calculate subsequent values using Wilder's smoothing
        for i in range(period, len(plus_dm)):
            smoothed_plus_dm.iloc[i] = (smoothed_plus_dm.iloc[i-1] - smoothed_plus_dm.iloc[i-1]/period + plus_dm.iloc[i])
            smoothed_minus_dm.iloc[i] = (smoothed_minus_dm.iloc[i-1] - smoothed_minus_dm.iloc[i-1]/period + minus_dm.iloc[i])

    # Calculate True Range
    tr = calculate_true_range(high, low, close)
    smoothed_tr = pd.Series(dtype='float64', index=high.index)

    if len(tr) >= period:
        smoothed_tr.iloc[period-1] = tr.iloc[:period].sum()

        # Calculate subsequent smoothed TR values
        for i in range(period, len(tr)):
            smoothed_tr.iloc[i] = (smoothed_tr.iloc[i-1] - smoothed_tr.iloc[i-1]/period + tr.iloc[i])

    # Calculate DI (Directional Indicator)
    plus_di = pd.Series(dtype='float64', index=high.index)
    minus_di = pd.Series(dtype='float64', index=high.index)

    for i in range(period-1, len(high)):
        if smoothed_tr.iloc[i] != 0:
            plus_di.iloc[i] = (smoothed_plus_dm.iloc[i] / smoothed_tr.iloc[i]) * 100
            minus_di.iloc[i] = (smoothed_minus_dm.iloc[i] / smoothed_tr.iloc[i]) * 100
        else:
            plus_di.iloc[i] = 0
            minus_di.iloc[i] = 0

    return plus_di, minus_di, tr


def calculate_adx(high, low, close, period: int = 14):
    """
    Calculate Average Directional Index (ADX) - measures trend strength
    Values:
    - 0–25: Weak trend or no trend
    - 25–50: Strong trend (bull/bear)
    - 50+: Very strong trend
    """
    pd = _require_pandas()

    plus_di, minus_di, _ = calculate_directional_indicators(high, low, close, period)

    # Calculate Directional Movement Index (DX)
    di_sum = (plus_di + minus_di).abs()
    di_diff = (plus_di - minus_di).abs()

    dx = pd.Series(dtype='float64', index=high.index)

    for i in range(len(high)):
        if di_sum.iloc[i] != 0 and not pd.isna(di_sum.iloc[i]):
            dx.iloc[i] = (di_diff.iloc[i] / di_sum.iloc[i]) * 100
        else:
            dx.iloc[i] = 0

    # Calculate ADX with Wilder's smoothing
    adx = pd.Series(dtype='float64', index=high.index)

    # Initial ADX calculation after DI and DX calculation
    start_idx = period * 2 - 1  # Need period for DI, then period for DX
    if len(dx) > start_idx and not pd.isna(dx.iloc[start_idx]):
        # Average of first period DX values
        first_dx_avg = dx.iloc[period:start_idx+1].mean()
        adx.iloc[start_idx] = first_dx_avg if not pd.isna(first_dx_avg) else 20.0

        # Calculate subsequent ADX values using Wilder's smoothing
        for i in range(start_idx + 1, len(high)):
            if not pd.isna(adx.iloc[i-1]) and not pd.isna(dx.iloc[i]):
                adx.iloc[i] = ((adx.iloc[i-1] * (period - 1)) + dx.iloc[i]) / period

    return adx


def calculate_regime_tag(adx_value: Decimal, trend_direction: str) -> TrendRegimeTag:
    """
    Determine market regime based on ADX value and trend direction
    """
    if adx_value < Decimal('25'):
        return TrendRegimeTag.CHOP
    elif adx_value >= Decimal('50'):
        if trend_direction == "up":
            return TrendRegimeTag.BULL
        else:
            return TrendRegimeTag.BEAR
    else:  # ADX 25-50
        if trend_direction == "up":
            return TrendRegimeTag.BULL
        elif trend_direction == "down":
            return TrendRegimeTag.BEAR
        else:
            return TrendRegimeTag.CHOP


def detect_overextension(close: pd.Series, atr_series: pd.Series,
                        atr_multiplier: Decimal = Decimal('2.0')) -> tuple[bool, Decimal]:
    """
    Detect if price is overextended beyond recent levels in ATR units
    Returns (is_overextended, distance_in_atr_units)
    """
    if len(close) < 2 or len(atr_series) < 2:
        return False, Decimal('0')

    latest_close = Decimal(str(close.iloc[-1]))
    latest_atr = Decimal(str(atr_series.iloc[-1])) if atr_series.iloc[-1] > 0 else Decimal('1.0')  # Avoid division by zero

    # Calculate simple moving average as a reference point
    ma_20 = close.rolling(window=20).mean()
    if len(ma_20) > 0 and not pd.isna(ma_20.iloc[-1]):
        ma_val = Decimal(str(ma_20.iloc[-1]))
        dist_from_ma = abs(latest_close - ma_val)

        distance_in_atr = dist_from_ma / latest_atr
        if distance_in_atr > atr_multiplier:
            return True, distance_in_atr

    # If no overextension detected
    return False, Decimal('0')


def compute_vol_regime(atr_value: Decimal, atr_history: pd.Series) -> str:
    """
    Determine volatility regime based on current ATR vs its historical values
    """
    if len(atr_history) < 2:
        return "normal"

    # Calculate percentile rank of current ATR in its history
    atr_series = atr_history.dropna()
    if len(atr_series) == 0:
        return "normal"

    current_atr = float(atr_value)
    historical_atrs = atr_series.astype(float)

    # If ATR is 0 or ATR history is all the same, default to normal
    if current_atr == 0 or historical_atrs.std() == 0:
        return "normal"

    # Calculate percentile rank
    lower_values = (historical_atrs < current_atr).sum()
    total_values = len(historical_atrs)
    percentile_rank = (lower_values / total_values) * 100

    if percentile_rank < 25:
        return "low"
    elif percentile_rank > 75:
        return "high"
    else:
        return "normal"


def determine_trend_direction(close: pd.Series) -> str:
    """
    Simple method to determine trend direction based on moving averages
    """
    if len(close) < 50:
        return "neutral"

    ma_20 = close.rolling(window=20).mean()
    ma_50 = close.rolling(window=50).mean()

    current_price = close.iloc[-1]
    ma_20_current = ma_20.iloc[-1] if not pd.isna(ma_20.iloc[-1]) else current_price
    ma_50_current = ma_50.iloc[-1] if not pd.isna(ma_50.iloc[-1]) else current_price

    if current_price > ma_20_current > ma_50_current:
        return "up"
    elif current_price < ma_20_current < ma_50_current:
        return "down"
    else:
        return "neutral"


def build_ta_outputs(symbol: str, price_df: pd.DataFrame) -> TAOutputs:
    """
    Build TA outputs from price history data
    Args:
        symbol: The ticker symbol
        price_df: DataFrame with columns: date, high, low, close, volume (and optionally open)
    Returns:
        TAOutputs: Technical analysis metrics for the symbol
    """
    if price_df.empty or len(price_df) < 20:
        # Return default values if insufficient data
        return TAOutputs(
            symbol=symbol,
            adx_14=Decimal('20.0'),  # Default to weak trend
            atr_20=Decimal('2.0'),   # Default ATR value
            regime_tag=TrendRegimeTag.CHOP,
            direction="neutral",
            is_overextended=False,
            overextension_distance=Decimal('0'),
            volatility_regime="normal"
        )

    # Ensure we have the required columns
    required_cols = ['high', 'low', 'close']
    for col in required_cols:
        if col not in price_df.columns:
            raise ValueError(f"Price DataFrame missing required column: {col}")

    # Use the price data to calculate indicators
    high = pd.Series(price_df['high'].astype(float))
    low = pd.Series(price_df['low'].astype(float))
    close = pd.Series(price_df['close'].astype(float))

    # Calculate ATR
    atr_20_series = calculate_atr(high, low, close, period=20)
    latest_atr = atr_20_series.iloc[-1] if len(atr_20_series) > 0 and not pd.isna(atr_20_series.iloc[-1]) else 2.0
    latest_atr_decimal = Decimal(str(latest_atr))

    # Calculate ADX
    adx_14_series = calculate_adx(high, low, close, period=14)
    latest_adx = adx_14_series.iloc[-1] if len(adx_14_series) > 0 and not pd.isna(adx_14_series.iloc[-1]) else 20.0
    latest_adx_decimal = Decimal(str(latest_adx))

    # Determine trend direction
    trend_direction = determine_trend_direction(close)

    # Determine regime tag
    regime_tag = calculate_regime_tag(latest_adx_decimal, trend_direction)

    # Detect overextension
    is_overextended, overex_dist = detect_overextension(
        close,
        atr_20_series,
        atr_multiplier=Decimal('2.0')
    )

    # Determine volatility regime
    vol_regime = compute_vol_regime(latest_atr_decimal, atr_20_series)

    return TAOutputs(
        symbol=symbol,
        adx_14=latest_adx_decimal,
        atr_20=latest_atr_decimal,
        regime_tag=regime_tag,
        direction=trend_direction,
        is_overextended=is_overextended,
        overextension_distance=overex_dist,
        volatility_regime=vol_regime
    )


@dataclass
class TAOutputs:
    """Technical analysis outputs for a symbol"""
    symbol: str
    adx_14: Decimal  # Average Directional Index - trend strength
    atr_20: Decimal  # Average True Range - volatility measure
    regime_tag: TrendRegimeTag  # "bull" | "bear" | "chop"
    direction: str  # "up", "down", "neutral" - based on moving averages
    is_overextended: bool  # True if price has moved significantly beyond recent swing points (e.g. > 2 ATR)
    overextension_distance: Decimal  # Distance from last swing in ATR units
    volatility_regime: str  # "low" | "normal" | "high" based on ATR relative to its history
    # Additional TA metrics
    additional_metrics: Optional[Dict[str, Any]] = None


def calculate_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """
    Calculate Average Directional Index (ADX)
    """
    # Calculate True Range
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Calculate directional movement
    up_move = high - high.shift()
    down_move = low.shift() - low

    # Positive and negative directional movements
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0)

    # Smoothed directional movements
    plus_di = 100 * (plus_dm.rolling(window=period).mean() / true_range.rolling(window=period).mean())
    minus_di = 100 * (minus_dm.rolling(window=period).mean() / true_range.rolling(window=period).mean())

    # Calculate DX and ADX
    dx = (abs(plus_di - minus_di) / abs(plus_di + minus_di)) * 100
    adx = dx.rolling(window=period).mean()

    return adx


def calculate_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """
    Calculate Average True Range (ATR)
    """
    # Calculate True Range
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Calculate ATR
    atr = true_range.rolling(window=period).mean()
    return atr


def calculate_regime_tag(close: pd.Series, period_short: int = 20, period_long: int = 50) -> TrendRegimeTag:
    """
    Determine the regime tag based on moving averages and trend strength
    """
    ma_short = close.rolling(window=period_short).mean()
    ma_long = close.rolling(window=period_long).mean()

    current_price = close.iloc[-1]
    ma_short_current = ma_short.iloc[-1]
    ma_long_current = ma_long.iloc[-1]

    # Determine if it's above/below moving averages
    above_short = current_price > ma_short_current
    above_long = current_price > ma_long_current

    # Calculate trend strength based on rate of change
    roc_short = (current_price - close.shift(period_short).iloc[-1]) / close.shift(period_short).iloc[-1]
    roc_long = (current_price - close.shift(period_long).iloc[-1]) / close.shift(period_long).iloc[-1]

    # Regime classification
    if above_short and above_long and (roc_short > 0.02 or roc_long > 0.02):  # Bullish
        return TrendRegimeTag.BULL
    elif not above_short and not above_long and (roc_short < -0.02 or roc_long < -0.02):  # Bearish
        return TrendRegimeTag.BEAR
    else:  # Choppy
        return TrendRegimeTag.CHOP


def calculate_moving_average_direction(close: pd.Series, periods: List[int] = [20, 50]) -> str:
    """
    Determine the direction based on moving averages
    """
    ma_20 = close.rolling(window=20).mean()
    ma_50 = close.rolling(window=50).mean()

    current_price = close.iloc[-1]
    ma_20_current = ma_20.iloc[-1]
    ma_50_current = ma_50.iloc[-1]

    # Determine direction based on relationship to moving averages
    if current_price > ma_20_current > ma_50_current:
        return "up"
    elif current_price < ma_20_current < ma_50_current:
        return "down"
    else:
        return "neutral"


def detect_overextension(close: pd.Series, atr: pd.Series, ma_period: int = 20) -> List[str]:
    """
    Detect if price is overextended from moving averages
    """
    flags = []

    # Calculate moving average
    ma = close.rolling(window=ma_period).mean()

    # Calculate how far the price is from the moving average in ATR units
    if len(atr) > 0 and atr.iloc[-1] > 0:
        distance_from_ma = abs(close.iloc[-1] - ma.iloc[-1]) / atr.iloc[-1]

        # If price is more than 2 ATRs beyond the moving average, mark as overextended
        if distance_from_ma > 2.0:
            flags.append("price_too_far_from_ma")

    return flags


def build_ta_outputs(symbol: str, price_df: pd.DataFrame) -> TAOutputs:
    """
    Build TA outputs from price history data
    Args:
        symbol: The ticker symbol
        price_df: DataFrame with columns: date, high, low, close, volume (and optionally open)
    Returns:
        TAOutputs: Technical analysis metrics for the symbol
    """
    if price_df.empty or len(price_df) < 20:
        # Return default values if insufficient data
        return TAOutputs(
            symbol=symbol,
            adx_14=Decimal('20.0'),  # Default to weak trend
            atr_20=Decimal('2.0'),   # Default ATR value
            regime_tag=TrendRegimeTag.CHOP,
            direction="neutral",
            is_overextended=False,
            overextension_distance=Decimal('0'),
            volatility_regime="normal"
        )

    # Ensure we have the required columns
    required_cols = ['high', 'low', 'close']
    for col in required_cols:
        if col not in price_df.columns:
            raise ValueError(f"Price DataFrame missing required column: {col}")

    # Use the price data to calculate indicators
    high = pd.Series(price_df['high'].astype(float))
    low = pd.Series(price_df['low'].astype(float))
    close = pd.Series(price_df['close'].astype(float))

    # Calculate ATR
    atr_20_series = calculate_atr(high, low, close, period=20)
    latest_atr = atr_20_series.iloc[-1] if len(atr_20_series) > 0 and not pd.isna(atr_20_series.iloc[-1]) else 2.0
    latest_atr_decimal = Decimal(str(latest_atr))

    # Calculate ADX
    adx_14_series = calculate_adx(high, low, close, period=14)
    latest_adx = adx_14_series.iloc[-1] if len(adx_14_series) > 0 and not pd.isna(adx_14_series.iloc[-1]) else 20.0
    latest_adx_decimal = Decimal(str(latest_adx))

    # Determine trend direction
    trend_direction = determine_trend_direction(close)

    # Determine regime tag
    regime_tag = calculate_regime_tag(latest_adx_decimal, trend_direction)

    # Detect overextension
    is_overextended, overex_dist = detect_overextension(
        close,
        atr_20_series,
        atr_multiplier=Decimal('2.0')
    )

    # Determine volatility regime
    vol_regime = compute_vol_regime(latest_atr_decimal, atr_20_series)

    return TAOutputs(
        symbol=symbol,
        adx_14=latest_adx_decimal,
        atr_20=latest_atr_decimal,
        regime_tag=regime_tag,
        direction=trend_direction,
        is_overextended=is_overextended,
        overextension_distance=overex_dist,
        volatility_regime=vol_regime
    )
