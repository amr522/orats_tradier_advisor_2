import pytest
from decimal import Decimal
from app.domain.exits import compute_risk_flags, determine_allowed_actions
from app.domain.features_structs import SymbolFeatureBundle, TrendFeatures, VolRegimeFeatures, MacroFeatures
from app.utils.enums import ExitAction, StrategyType


def test_compute_risk_flags():
    """Test risk flag computation"""
    # Mock a position
    from app.domain.exits import Position
    
    position = Position(
        id=1,
        recommendation_id=1,
        symbol="SPY",
        strategy_type=StrategyType.BULL_PUT_SPREAD,
        direction="bullish",
        expiry_date=None,
        dte_at_entry=45,
        quantity=1,
        entry_time=None,
        entry_price=Decimal('1.0'),
        is_credit=True,
        current_price=Decimal('0.7'),
        pnl_pct=Decimal('30.0'),
        dte_current=30,
        conviction_entry=Decimal('80.0'),
        advisor_component_entry=Decimal('75.0'),
        sentiment_score_entry=Decimal('65.0'),
        macro_score_entry=Decimal('70.0'),
        conviction_now=Decimal('75.0'),
        advisor_component_now=Decimal('70.0'),
        sentiment_score_now=Decimal('60.0'),
        macro_score_now=Decimal('65.0'),
        last_exit_action=None,
        last_exit_reason=None,
        last_exit_decided_at=None
    )
    
    # Mock feature bundle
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
    
    macro_features = MacroFeatures(
        risk_on_off_score=Decimal('60.0'),
        rates_trend_tag="rising",
        curve_tag="normal"
    )
    
    from app.domain.features_structs import SkewFeatures, EarningsFeatures, LiquidityFeatures
    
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
    
    feature_bundle = SymbolFeatureBundle(
        symbol="SPY",
        trend=trend_features,
        vol=vol_features,
        skew=skew_features,
        earnings=earnings_features,
        liquidity=liquidity_features,
        macro=macro_features,
        advisor_component=Decimal('0'),
        as_of_date=None
    )
    
    # Test normal conditions
    risk_flags = compute_risk_flags(position, feature_bundle, False)
    assert risk_flags.near_earnings_window is False
    assert risk_flags.macro_shift_against is False
    assert risk_flags.within_7_dte_and_loss is False
    assert risk_flags.leveraged_etf is False  # SPY is not a leveraged ETF
    
    # Test 7 DTE loss condition
    position.dte_current = 7
    position.pnl_pct = Decimal('-10.0')  # In loss
    
    risk_flags = compute_risk_flags(position, feature_bundle, False)
    assert risk_flags.within_7_dte_and_loss is True
    
    # Test leveraged ETF
    position.symbol = "TQQQ"
    risk_flags = compute_risk_flags(position, feature_bundle, False)
    assert risk_flags.leveraged_etf is True


def test_determine_allowed_actions():
    """Test allowed actions determination"""
    # Mock a position
    from app.domain.exits import Position
    
    position = Position(
        id=1,
        recommendation_id=1,
        symbol="SPY",
        strategy_type=StrategyType.BULL_PUT_SPREAD,
        direction="bullish",
        expiry_date=None,
        dte_at_entry=45,
        quantity=1,
        entry_time=None,
        entry_price=Decimal('1.0'),
        is_credit=True,
        current_price=Decimal('0.7'),
        pnl_pct=Decimal('30.0'),
        dte_current=30,
        conviction_entry=Decimal('80.0'),
        advisor_component_entry=Decimal('75.0'),
        sentiment_score_entry=Decimal('65.0'),
        macro_score_entry=Decimal('70.0'),
        conviction_now=Decimal('75.0'),
        advisor_component_now=Decimal('70.0'),
        sentiment_score_now=Decimal('60.0'),
        macro_score_now=Decimal('65.0'),
        last_exit_action=None,
        last_exit_reason=None,
        last_exit_decided_at=None
    )
    
    # Mock risk flags
    from app.domain.exits import RiskFlags
    
    # Test normal conditions (should allow all actions except AVERAGE_DOWN_ONCE)
    risk_flags = RiskFlags(
        near_earnings_window=False,
        macro_shift_against=False,
        vol_regime_changed="flat",
        overextended_price_move=False,
        within_7_dte_and_loss=False,
        leveraged_etf=False
    )
    
    allowed_actions = determine_allowed_actions(position, risk_flags)
    assert ExitAction.EXIT_NOW in allowed_actions
    assert ExitAction.HOLD in allowed_actions
    assert ExitAction.REDUCE_SIZE in allowed_actions
    # AVERAGE_DOWN_ONCE should not be included by default due to conviction check
    
    # Test 7 DTE loss condition (should only allow EXIT_NOW)
    risk_flags.within_7_dte_and_loss = True
    allowed_actions = determine_allowed_actions(position, risk_flags)
    assert allowed_actions == [ExitAction.EXIT_NOW]
    
    # Test with high conviction (for AVERAGE_DOWN_ONCE eligibility)
    high_conviction_position = Position(
        id=1,
        recommendation_id=1,
        symbol="SPY",
        strategy_type=StrategyType.BULL_PUT_SPREAD,
        direction="bullish",
        expiry_date=None,
        dte_at_entry=45,
        quantity=1,
        entry_time=None,
        entry_price=Decimal('1.0'),
        is_credit=True,
        current_price=Decimal('0.7'),
        pnl_pct=Decimal('30.0'),
        dte_current=30,
        conviction_entry=Decimal('80.0'),
        advisor_component_entry=Decimal('75.0'),
        sentiment_score_entry=Decimal('65.0'),
        macro_score_entry=Decimal('70.0'),
        conviction_now=Decimal('80.0'),  # High conviction now
        advisor_component_now=Decimal('75.0'),
        sentiment_score_now=Decimal('65.0'),
        macro_score_now=Decimal('65.0'),
        last_exit_action=None,
        last_exit_reason=None,
        last_exit_decided_at=None
    )
    
    risk_flags.within_7_dte_and_loss = False  # Reset
    allowed_actions = determine_allowed_actions(high_conviction_position, risk_flags)
    assert ExitAction.EXIT_NOW in allowed_actions
    assert ExitAction.HOLD in allowed_actions
    assert ExitAction.REDUCE_SIZE in allowed_actions
    # AVERAGE_DOWN_ONCE may be included if other conditions pass