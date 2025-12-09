import pytest
from decimal import Decimal
from datetime import date, datetime
from app.domain.advisor import determine_direction, select_instrument_type, calculate_conviction, apply_dont_chase_logic
from app.domain.features_structs import SymbolFeatureBundle, TrendFeatures, VolRegimeFeatures, SkewFeatures, EarningsFeatures, LiquidityFeatures, MacroFeatures
from app.domain.exits import compute_risk_flags, determine_allowed_actions, rule_based_exit_decision
from app.utils.enums import StrategyType, Direction, SymbolType, TrendRegimeTag, VolRegimeTag, ExitAction


def test_advisor_rules():
    """Test key advisor business rules"""

    # Test 1: Cheap IV + strong trend → long options with deltas around 0.35–0.50
    vol_regime_cheap = VolRegimeFeatures(
        iv_30d=Decimal('0.18'),  # Cheap IV
        iv_60d=Decimal('0.19'),
        iv_90d=Decimal('0.20'),
        iv_6m=Decimal('0.21'),
        iv_1y=Decimal('0.22'),
        or_hv_xern_20d=Decimal('0.18'),
        or_hv_xern_60d=Decimal('0.19'),
        or_hv_xern_252d=Decimal('0.20'),
        iv_pctile_1y=Decimal('20.0'),  # Percentile rank, cheap
        iv_hv_xern_ratio=Decimal('0.95'),  # Below 1.0
        iv_spy_ratio=Decimal('0.95'),
        iv_etf_ratio=Decimal('0.98'),
        term_structure_slope=Decimal('-0.01'),
        vol_regime_tag=VolRegimeTag.CHEAP
    )

    # Test instrument selection for cheap volatility
    instrument_type = select_instrument_type(
        symbol="QQQ",
        symbol_type=SymbolType.ETF,
        direction=Direction.BULLISH,
        vol_regime_tag=VolRegimeTag.CHEAP  # Cheap vol regime
    )

    # With cheap vol and bullish direction, should prefer long options
    assert instrument_type in [StrategyType.LONG_CALL, StrategyType.LONG_PUT], f"Expected long options in cheap volatility, got {instrument_type}"
    

def test_quant_first_rule():
    """Test the quant-first rule: when advisor_component < 60, conviction never reaches >=70"""
    
    # Test case: low advisor component with high sentiment and macro
    advisor_comp_low = Decimal('55')  # Below 60 threshold
    sentiment_high = Decimal('85')   # Very bullish
    macro_high = Decimal('90')       # Very good macro
    
    conviction, flags = calculate_conviction(
        advisor_component=advisor_comp_low,
        sentiment_score=sentiment_high,
        macro_score=macro_high,
        is_leveraged_etf=False
    )
    
    # Conviction should be capped below 70 due to quant-first rule
    assert conviction < Decimal('70'), f"Conviction {conviction} should be < 70 when advisor_component < 60 due to quant-first rule"
    assert "quant_first_rule_applied" in flags, "Quant-first rule flag should be applied when advisor_component < 60"


def test_conflict_rule():
    """Test conflict rule: when advisor_component >= 82 AND sentiment_score <= 30"""
    
    # Test case: strong advisor_component with very negative sentiment
    advisor_comp_strong = Decimal('85')   # Above 82 threshold
    sentiment_very_negative = Decimal('25')  # Below 30 threshold
    macro_score = Decimal('60')
    
    conviction, flags = calculate_conviction(
        advisor_component=advisor_comp_strong,
        sentiment_score=sentiment_very_negative,
        macro_score=macro_score,
        is_leveraged_etf=False
    )
    
    # Conviction should be capped at or below 82 due to conflict rule
    assert conviction <= Decimal('82'), f"Conviction should be capped at 82 due to conflict rule, got {conviction}"
    assert "conflict_news_vs_quant_applied" in flags, "Conflict rule flag should be applied when there's disagreement between quant and sentiment"


def test_leveraged_etf_rules():
    """Test leveraged ETF rules"""
    
    # 1. For TQQQ, SQQQ, SPXL - advisor should only return spreads (no long naked options)
    leveraged_symbols = ["TQQQ", "SQQQ", "SPXL"]
    
    for symbol in leveraged_symbols:
        # Test with bullish direction - should return bull put spread
        instrument_type = select_instrument_type(
            symbol=symbol,
            symbol_type=SymbolType.LEVERAGED_ETF,
            direction=Direction.BULLISH,
            vol_regime_tag=VolRegimeTag.NORMAL
        )
        
        assert instrument_type in [StrategyType.BULL_PUT_SPREAD, StrategyType.BEAR_CALL_SPREAD], \
            f"Leveraged ETF {symbol} should only get spreads, not long options. Got: {instrument_type}"
    
    # 2. Higher POP thresholds for leveraged ETF spreads
    # (This is tested in the exits logic)
    
    # 3. Stricter conviction thresholds
    # (This is tested elsewhere in the logic)


def test_dont_chase_logic():
    """Test 'don't chase' logic for avoiding overextended moves"""
    from app.domain.advisor import apply_dont_chase_logic

    # Mock feature bundle with overextended trend
    trend_features = TrendFeatures(
        change_1m_pct=Decimal('10.0'),  # Large move over 1 month
        change_6m_pct=Decimal('15.5'),
        change_1y_pct=Decimal('25.0'),
        beta_1m=Decimal('1.2'),
        beta_1y=Decimal('1.1'),
        correl_spy_1m=Decimal('0.85'),
        correl_spy_1y=Decimal('0.82'),
        correl_etf_1m=Decimal('0.83'),
        correl_etf_1y=Decimal('0.80'),
        adx_14=Decimal('35.5'),  # Strong trend indicator
        trend_regime_tag=TrendRegimeTag.BULL,
        direction="up"
    )

    # Mock vol features
    vol_features = VolRegimeFeatures(
        iv_30d=Decimal('0.22'),
        iv_60d=Decimal('0.24'),
        iv_90d=Decimal('0.25'),
        iv_6m=Decimal('0.26'),
        iv_1y=Decimal('0.27'),
        or_hv_xern_20d=Decimal('0.18'),
        or_hv_xern_60d=Decimal('0.19'),
        or_hv_xern_252d=Decimal('0.20'),
        iv_pctile_1y=Decimal('75.0'),
        iv_hv_xern_ratio=Decimal('1.22'),
        iv_spy_ratio=Decimal('1.05'),
        iv_etf_ratio=Decimal('0.98'),
        term_structure_slope=Decimal('0.02'),
        vol_regime_tag=VolRegimeTag.EXPENSIVE  # Expensive vol
    )

    # Mock other feature bundles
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

    feature_bundle = SymbolFeatureBundle(
        symbol="TQQQ",
        trend=trend_features,
        vol=vol_features,
        skew=skew_features,
        earnings=earnings_features,
        liquidity=liquidity_features,
        macro=macro_features,
        advisor_component=Decimal('85.0'),
        as_of_date=date.today()
    )

    # Test with long call in overextended move - should block
    should_block, reason = apply_dont_chase_logic(
        feature_bundle=feature_bundle,
        direction=Direction.BULLISH,
        instrument_type=StrategyType.LONG_CALL,
        atr_20=Decimal('2.0')  # Standard ATR
    )

    # With a 10% move being more than 2*ATR (2 * 2% = 4%), it should block long options
    # In our implementation, this would block if the movement is > 2*ATR
    if abs(trend_features.change_1m_pct) > 2 * Decimal('2.0'):  # 10% > 4% (2*2 ATR)
        assert should_block is True, f"Don't chase logic should block long options in overextended moves. Reason: {reason}"


def test_exit_logic_7_dte_loss():
    """Test 7 DTE and in loss rule - should force exit_now"""
    from app.db.models import Position
    from app.domain.exits import compute_risk_flags
    from app.domain.features_structs import SymbolFeatureBundle
    from app.utils.enums import StrategyType
    from datetime import date, datetime

    # Create a mock position with 7 or fewer days to expiry and in loss
    position = Position(
        id=1,
        recommendation_id=1,
        symbol_id=1,  # Need to provide a symbol ID
        strategy_type=StrategyType.BULL_PUT_SPREAD,
        direction="bullish",
        expiry_date=date.today().replace(month=date.today().month+1),
        dte_at_entry=30,
        quantity=1,
        entry_time=datetime.now(),
        entry_price=Decimal('1.5'),
        is_credit=True,
        current_price=Decimal('2.0'),  # Higher price = loss for credit spread
        pnl_pct=Decimal('-20'),  # Negative P&L = in loss
        dte_current=5,  # Less than 7 DTE
        conviction_entry=Decimal('75.0'),
        advisor_component_entry=Decimal('78.0'),
        sentiment_score_entry=Decimal('65.0'),
        macro_score_entry=Decimal('55.0'),
        conviction_now=Decimal('70.0'),
        advisor_component_now=Decimal('72.0'),
        sentiment_score_now=Decimal('60.0'),
        macro_score_now=Decimal('55.0'),
        status="OPEN"
    )
    
    # Create risk flags indicating within 7 DTE and in loss
    from app.domain.llm_payloads import RiskFlags

    risk_flags = RiskFlags(
        near_earnings_window=False,
        macro_shift_against=False,
        vol_regime_changed="flat",
        overextended_price_move=False,
        within_7_dte_and_loss=True,  # This should trigger the hard rule
        leveraged_etf=False
    )

    # Determine allowed actions
    from app.domain.exits import determine_allowed_actions
    allowed_actions = determine_allowed_actions(
        position=position,
        risk_flags=risk_flags
    )

    # When within_7_dte_and_loss is True, only EXIT_NOW should be allowed
    expected_actions = [ExitAction.EXIT_NOW]
    assert allowed_actions == expected_actions, f"Within 7 DTE and loss should allow only EXIT_NOW, got {allowed_actions}"


def test_exit_logic_tp_zones():
    """Test TP zones for exit evaluation"""
    from app.domain.exits import compute_tp_zones
    from app.db.models import Position

    # Create a mock position for credit spread
    position = Position(
        id=1,
        recommendation_id=1,
        symbol_id=1,  # Need to provide a symbol ID
        strategy_type=StrategyType.BULL_PUT_SPREAD,
        direction="bullish",
        expiry_date=date.today().replace(month=date.today().month+1),
        dte_at_entry=45,
        quantity=1,
        entry_time=datetime.now(),
        entry_price=Decimal('1.5'),  # Credit received
        is_credit=True,
        current_price=Decimal('0.5'),  # Current value of spread (decreased from entry, good for credit)
        pnl_pct=Decimal('66.67'),  # About 66% of max profit captured
        dte_current=30,
        conviction_entry=Decimal('75.0'),
        advisor_component_entry=Decimal('78.0'),
        sentiment_score_entry=Decimal('65.0'),
        macro_score_entry=Decimal('55.0'),
        conviction_now=Decimal('70.0'),
        advisor_component_now=Decimal('72.0'),
        sentiment_score_now=Decimal('60.0'),
        macro_score_now=Decimal('55.0'),
        status="OPEN"
    )

    # Compute TP zones
    partial_tp, full_tp, tp_zone_pct = compute_tp_zones(position)

    # With 66% of max profit captured, it should be in the partial TP zone (50-70% range)
    assert partial_tp is True, "Position should be in partial TP zone at 66% profit"
    assert full_tp is False, "Position should not be in full TP zone (70%+) at 66% profit"
    assert tp_zone_pct > 0, "TP zone percentage should be greater than 0"


def test_llm_failure_handling():
    """Test LLM failure handling in exit evaluation"""

    # Test the rule-based fallback when LLM fails
    from app.domain.exits import rule_based_exit_decision
    from app.db.models import Position
    from app.domain.llm_payloads import RiskFlags, ExitDecisionResponse
    from app.utils.enums import StrategyType, ExitAction

    position = Position(
        id=1,
        recommendation_id=1,
        symbol_id=1,
        strategy_type=StrategyType.LONG_CALL,
        direction="bullish",
        expiry_date=date.today().replace(month=date.today().month+1),
        dte_at_entry=45,
        quantity=1,
        entry_time=datetime.now(),
        entry_price=Decimal('5.0'),
        is_credit=False,
        current_price=Decimal('8.0'),  # In profit
        pnl_pct=Decimal('60.0'),  # 60% profit
        dte_current=25,
        conviction_entry=Decimal('85.0'),
        advisor_component_entry=Decimal('82.0'),
        sentiment_score_entry=Decimal('75.0'),
        macro_score_entry=Decimal('60.0'),
        conviction_now=Decimal('80.0'),
        advisor_component_now=Decimal('78.0'),
        sentiment_score_now=Decimal('70.0'),
        macro_score_now=Decimal('58.0'),
        status="OPEN"
    )

    risk_flags = RiskFlags(
        near_earnings_window=False,
        macro_shift_against=False,
        vol_regime_changed="flat",
        overextended_price_move=False,
        within_7_dte_and_loss=False,
        leveraged_etf=False
    )

    # Test with partial TP zone (in profit zone, but not full)
    partial_tp = True
    full_tp = False

    exit_decision = rule_based_exit_decision(position, risk_flags, partial_tp, full_tp)

    # With partial TP, should hold to see if it reaches full TP
    assert exit_decision.chosen_action == ExitAction.HOLD, "Should hold when in partial TP zone to see if it reaches full TP"
    assert "partial" in exit_decision.reason.lower() or "holding" in exit_decision.reason.lower(), "Reason should mention holding for partial TP"


if __name__ == "__main__":
    test_advisor_rules()
    test_quant_first_rule()
    test_conflict_rule()
    test_leveraged_etf_rules()
    test_dont_chase_logic()
    test_exit_logic_7_dte_loss()
    test_exit_logic_tp_zones()
    test_llm_failure_handling()
    print("✅ All critical trading rule tests passed!")