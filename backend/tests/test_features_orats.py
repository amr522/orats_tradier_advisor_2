import pytest
from decimal import Decimal
from app.domain.features_structs import SymbolFeatureBundle, TrendFeatures, VolRegimeFeatures
from app.domain.features_orats import compute_advisor_component


def test_compute_advisor_component():
    """Test the advisor component calculation"""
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
        trend_regime_tag="bull",
        direction="up"
    )
    
    # Create mock vol features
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
        vol_regime_tag="normal"
    )
    
    # Mock other required features with placeholder values
    from app.domain.features_structs import SkewFeatures, EarningsFeatures, LiquidityFeatures, MacroFeatures
    
    skew_features = SkewFeatures(
        slope=Decimal('-0.015'),
        slope_pctile=Decimal('45.0'),
        slope_avg_1m=Decimal('-0.012'),
        slope_avg_1y=Decimal('-0.018'),
        deriv=Decimal('-0.005')
    )
    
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
        advisor_component=Decimal('0'),  # This will be calculated
        as_of_date=None  # Assuming a date, using None for simplicity
    )
    
    # Calculate advisor component
    result = compute_advisor_component(
        trend_features, 
        vol_features, 
        skew_features, 
        earnings_features,
        liquidity_features
    )
    
    # Check that result is within expected range (0-100)
    assert 0 <= result <= 100
    assert isinstance(result, Decimal)