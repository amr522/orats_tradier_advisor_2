import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from app.domain.advisor import determine_direction, select_instrument_type, calculate_conviction
from app.utils.enums import Direction, StrategyType, SymbolType, TrendRegimeTag, VolRegimeTag
from app.domain.features_structs import SymbolFeatureBundle, TrendFeatures, VolRegimeFeatures, MacroFeatures


def test_determine_direction():
    """Test direction determination logic"""
    # Create mock trend features
    trend_features = TrendFeatures(
        change_1m_pct=Decimal('5.5'),
        change_6m_pct=Decimal('12.3'),
        change_1y_pct=Decimal('18.7'),
        beta_1m=Decimal('1.2'),
        beta_1y=Decimal('1.1'),
        correl_spy_1m=Decimal('0.85'),
        correl_spy_1y=Decimal('0.82'),
        correl_etf_1m=None,
        correl_etf_1y=None,
        adx_14=Decimal('25.0'),
        trend_regime_tag=TrendRegimeTag.BULL,
        direction="up"
    )
    
    # Mock other required features with placeholder values
    vol_features = VolRegimeFeatures(
        iv_30d=Decimal('0.22'),
        iv_60d=Decimal('0.24'),
        iv_90d=Decimal('0.25'),
        iv_6m=Decimal('0.26'),
        iv_1y=Decimal('0.27'),
        or_hv_xern_20d=Decimal('0.18'),
        or_hv_xern_60d=Decimal('0.19'),
        or_hv_xern_252d=Decimal('0.20'),
        iv_pctile_1y=Decimal('65.0'),
        iv_hv_xern_ratio=Decimal('1.22'),
        iv_spy_ratio=Decimal('1.05'),
        iv_etf_ratio=Decimal('0.98'),
        term_structure_slope=Decimal('0.02'),
        vol_regime_tag=VolRegimeTag.NORMAL
    )
    
    from app.domain.features_structs import SkewFeatures, EarningsFeatures, LiquidityFeatures
    
    skew_features = SkewFeatures(
        slope=Decimal('-0.015'),
        slope_pctile=Decimal('45.0'),
        slope_avg_1m=Decimal('-0.012'),
        slope_avg_1y=Decimal('-0.018'),
        deriv=Decimal('-0.005')
    )
    
    from app.domain.features_structs import EarningsFeatures
    earnings_features = EarningsFeatures(
        weeks_to_next=Decimal('4.0'),
        implied_earnings_move=Decimal('0.04'),
        abs_avg_ern_mv=Decimal('0.035'),
        ern_mv_stdv=Decimal('0.015'),
        earnings_risk_tag="far",
        earnings_window=False
    )
    
    liquidity_features = LiquidityFeatures(
        stock_volume=5000000,
        avg_opt_volu_20d=200000,
        oi=1500000,
        mkt_width_vol=Decimal('0.5'),
        confidence=Decimal('0.85'),
        liquidity_tag="good"
    )
    
    macro_features = MacroFeatures(
        risk_on_off_score=Decimal('60.0'),
        rates_trend_tag="rising",
        curve_tag="normal"
    )
    
    # Create the bundle
    bundle = SymbolFeatureBundle(
        symbol="TEST",
        trend=trend_features,
        vol=vol_features,
        skew=skew_features,
        earnings=earnings_features,
        liquidity=liquidity_features,
        macro=macro_features,
        advisor_component=Decimal('75.0'),
        as_of_date=None  # Assuming a date, using None for simplicity
    )
    
    # Test with bullish trend, positive sentiment, risk-on macro
    direction = determine_direction(bundle, Decimal('70.0'), Decimal('70.0'))
    assert direction == Direction.BULLISH
    
    # Test with bearish trend
    bearish_trend = TrendFeatures(
        change_1m_pct=Decimal('-5.5'),
        change_6m_pct=Decimal('-12.3'),
        change_1y_pct=Decimal('-18.7'),
        beta_1m=Decimal('1.2'),
        beta_1y=Decimal('1.1'),
        correl_spy_1m=Decimal('0.85'),
        correl_spy_1y=Decimal('0.82'),
        correl_etf_1m=None,
        correl_etf_1y=None,
        adx_14=Decimal('25.0'),
        trend_regime_tag=TrendRegimeTag.BEAR,
        direction="down"
    )
    
    bundle.trend = bearish_trend
    direction = determine_direction(bundle, Decimal('30.0'), Decimal('30.0'))
    assert direction == Direction.BEARISH
    
    # Test with choppy trend
    choppy_trend = TrendFeatures(
        change_1m_pct=Decimal('1.2'),
        change_6m_pct=Decimal('-2.3'),
        change_1y_pct=Decimal('3.7'),
        beta_1m=Decimal('0.8'),
        beta_1y=Decimal('0.7'),
        correl_spy_1m=Decimal('0.45'),
        correl_spy_1y=Decimal('0.42'),
        correl_etf_1m=None,
        correl_etf_1y=None,
        adx_14=Decimal('15.0'),
        trend_regime_tag=TrendRegimeTag.CHOP,
        direction="neutral"
    )
    
    bundle.trend = choppy_trend
    direction = determine_direction(bundle, Decimal('50.0'), Decimal('50.0'))
    assert direction == Direction.NEUTRAL


def test_select_instrument_type():
    """Test instrument type selection"""
    # Test leveraged ETF long options (should be blocked, only spreads allowed)
    result = select_instrument_type("TQQQ", SymbolType.LEVERAGED_ETF, Direction.BULLISH, VolRegimeTag.CHEAP)
    assert result == StrategyType.BULL_PUT_SPREAD  # Only spreads for leveraged ETFs
    
    result = select_instrument_type("SQQQ", SymbolType.LEVERAGED_ETF, Direction.BEARISH, VolRegimeTag.EXPENSIVE)
    assert result == StrategyType.BEAR_CALL_SPREAD  # Only spreads for leveraged ETFs
    
    # Test non-leveraged ETF with cheap volatility (should prefer long options)
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.BULLISH, VolRegimeTag.CHEAP)
    assert result == StrategyType.LONG_CALL
    
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.BEARISH, VolRegimeTag.CHEAP)
    assert result == StrategyType.LONG_PUT
    
    # Test expensive volatility (should prefer credit spreads)
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.BULLISH, VolRegimeTag.EXPENSIVE)
    assert result == StrategyType.BULL_PUT_SPREAD
    
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.BEARISH, VolRegimeTag.EXPENSIVE)
    assert result == StrategyType.BEAR_CALL_SPREAD
    
    # Test normal volatility (default to spreads)
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.BULLISH, VolRegimeTag.NORMAL)
    assert result == StrategyType.BULL_PUT_SPREAD
    
    # Test neutral direction (should return None)
    result = select_instrument_type("QQQ", SymbolType.ETF, Direction.NEUTRAL, VolRegimeTag.NORMAL)
    assert result is None


def test_calculate_conviction():
    """Test conviction calculation with quant-first and conflict rules"""
    # Base case: normal calculation
    conviction, flags = calculate_conviction(
        advisor_component=Decimal('70.0'),
        sentiment_score=Decimal('60.0'),
        macro_score=Decimal('50.0')
    )
    
    expected = (Decimal('0.6') * Decimal('70.0') + 
                Decimal('0.3') * Decimal('60.0') + 
                Decimal('0.1') * Decimal('50.0'))
    
    assert conviction == expected
    assert "quant_first_rule_applied" not in flags
    
    # Test quant-first rule: advisor_component < 60, resulting conviction < 70
    conviction, flags = calculate_conviction(
        advisor_component=Decimal('55.0'),
        sentiment_score=Decimal('80.0'),
        macro_score=Decimal('75.0')
    )
    
    base_calc = (Decimal('0.6') * Decimal('55.0') + 
                 Decimal('0.3') * Decimal('80.0') + 
                 Decimal('0.1') * Decimal('75.0'))
    
    # Should be capped at 69.9 due to quant-first rule
    assert conviction < base_calc
    assert conviction <= Decimal('69.9')
    assert "quant_first_rule_applied" in flags
    
    # Test conflict rule: advisor_component >= 82 AND sentiment_score <= 30
    conviction, flags = calculate_conviction(
        advisor_component=Decimal('85.0'),
        sentiment_score=Decimal('25.0'),
        macro_score=Decimal('60.0')
    )
    
    # Should use conflict calculation and be capped at 82
    assert conviction <= Decimal('82.0')
    assert "conflict_news_vs_quant" in flags