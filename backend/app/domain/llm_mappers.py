from decimal import Decimal
from typing import Dict, Any
from app.domain.features_structs import SymbolFeatureBundle


def create_field_explanations() -> Dict[str, str]:
    """
    Create a mapping of field names to human-readable explanations
    This ensures LLMs never see raw ORATS field names
    """
    return {
        # Volatility fields
        "iv_30d": "30-day at-the-money implied volatility, excluding earnings effects.",
        "iv_60d": "60-day at-the-money implied volatility, excluding earnings effects.",
        "iv_90d": "90-day at-the-money implied volatility, excluding earnings effects.",
        "hv_20d_ex_earn": "20-day historical volatility of daily returns, excluding earnings days.",
        "hv_60d_ex_earn": "60-day historical volatility of daily returns, excluding earnings days.",
        "iv_hv_ratio": "Implied volatility divided by historical volatility, a measure of option expensiveness.",
        "iv_percentile_1y": "Percentile rank of current implied volatility versus the past year.",
        "iv_vs_spy_ratio": "Implied volatility of this symbol divided by SPY's implied volatility.",
        "iv_vs_etf_ratio": "Implied volatility of this symbol divided by relevant sector ETF's implied volatility.",

        # Trend fields
        "change_1m_pct": "Price percentage change over the past month.",
        "change_6m_pct": "Price percentage change over the past 6 months.",
        "change_1y_pct": "Price percentage change over the past year.",
        "beta_1m": "1-month beta relative to SPY (sensitivity to market).",
        "beta_1y": "1-year beta relative to SPY (sensitivity to market).",
        "correl_spy_1m": "1-month correlation of volatility to SPY.",
        "correl_spy_1y": "1-year correlation of volatility to SPY.",
        "adx_14": "14-period Average Directional Index, measuring trend strength.",

        # Skew fields
        "slope": "Option skew slope, measuring how implied volatility changes with strike price.",
        "slope_pctile": "Percentile rank of the current skew slope versus the past year.",
        "slope_avg_1m": "1-month average of the skew slope.",
        "slope_avg_1y": "1-year average of the skew slope.",
        "deriv": "Option skew curvature, measuring the rate of change of the slope.",

        # Earnings fields
        "weeks_to_next": "Number of weeks until the next earnings announcement.",
        "implied_earnings_move": "Market implied percentage move expected from next earnings.",
        "abs_avg_ern_mv": "Historical average absolute percentage move on earnings day.",
        "ern_mv_stdv": "Standard deviation of historical earnings moves.",

        # Liquidity fields
        "stock_volume": "Daily stock trading volume.",
        "avg_opt_volu_20d": "20-day average daily options volume.",
        "total_oi": "Total options open interest.",
        "mkt_width_vol": "Market width in volatility terms (bid-ask spread).",
        "confidence": "ORATS confidence score in the data quality (0-1).",

        # Technical analysis fields
        "atr_20": "20-day Average True Range, a measure of volatility.",
        "regime_tag": "Market regime: 'bull', 'bear', or 'chop'.",
        "direction": "Price direction relative to moving averages: 'up', 'down', 'neutral'."
    }


def map_features_to_llm_context(symbol_feature_bundle: SymbolFeatureBundle) -> Dict[str, Any]:
    """
    Convert SymbolFeatureBundle to LLM-friendly context dictionary
    with simplified field names and explanations
    """
    feature_explanations = create_field_explanations()

    llm_context = {
        "symbol": symbol_feature_bundle.symbol,
        "volatility_regime": {
            "iv_30d": float(symbol_feature_bundle.vol.iv_30d),
            "iv_60d": float(symbol_feature_bundle.vol.iv_60d),
            "iv_90d": float(symbol_feature_bundle.vol.iv_90d),
            "hv_20d_ex_earn": float(symbol_feature_bundle.vol.or_hv_xern_20d),
            "hv_60d_ex_earn": float(symbol_feature_bundle.vol.or_hv_xern_60d),
            "iv_hv_ratio": float(symbol_feature_bundle.vol.iv_hv_xern_ratio),
            "iv_percentile_1y": float(symbol_feature_bundle.vol.iv_pctile_1y),
            "iv_vs_spy_ratio": float(symbol_feature_bundle.vol.iv_spy_ratio) if symbol_feature_bundle.vol.iv_spy_ratio else None,
            "iv_vs_etf_ratio": float(symbol_feature_bundle.vol.iv_etf_ratio) if symbol_feature_bundle.vol.iv_etf_ratio else None,
            "vol_regime_tag": symbol_feature_bundle.vol.vol_regime_tag  # Already a string value
        },
        "trend": {
            "change_1m_pct": float(symbol_feature_bundle.trend.change_1m_pct),
            "change_6m_pct": float(symbol_feature_bundle.trend.change_6m_pct),
            "change_1y_pct": float(symbol_feature_bundle.trend.change_1y_pct),
            "beta_1m": float(symbol_feature_bundle.trend.beta_1m),
            "beta_1y": float(symbol_feature_bundle.trend.beta_1y),
            "correl_spy_1m": float(symbol_feature_bundle.trend.correl_spy_1m),
            "correl_spy_1y": float(symbol_feature_bundle.trend.correl_spy_1y),
            "correl_etf_1m": float(symbol_feature_bundle.trend.correl_etf_1m) if symbol_feature_bundle.trend.correl_etf_1m else None,
            "correl_etf_1y": float(symbol_feature_bundle.trend.correl_etf_1y) if symbol_feature_bundle.trend.correl_etf_1y else None,
            "adx_14": float(symbol_feature_bundle.trend.adx_14) if symbol_feature_bundle.trend.adx_14 else 0.0,
            "trend_regime_tag": symbol_feature_bundle.trend.trend_regime_tag,  # Already a string value
            "direction": symbol_feature_bundle.trend.direction
        },
        "field_explanations": feature_explanations
    }

    # Add earnings data if available
    if symbol_feature_bundle.earnings:
        llm_context["earnings"] = {
            "weeks_to_next": float(symbol_feature_bundle.earnings.weeks_to_next) if symbol_feature_bundle.earnings.weeks_to_next else None,
            "implied_earnings_move": float(symbol_feature_bundle.earnings.implied_earnings_move) if symbol_feature_bundle.earnings.implied_earnings_move else None,
            "abs_avg_ern_mv": float(symbol_feature_bundle.earnings.abs_avg_ern_mv),
            "ern_mv_stdv": float(symbol_feature_bundle.earnings.ern_mv_stdv),
            "earnings_risk_tag": symbol_feature_bundle.earnings.earnings_risk_tag,  # Already a string value
            "earnings_window": symbol_feature_bundle.earnings.earnings_window
        }
    else:
        llm_context["earnings"] = {}

    # Add liquidity data if available
    if symbol_feature_bundle.liquidity:
        llm_context["liquidity"] = {
            "stock_volume": symbol_feature_bundle.liquidity.stock_volume,
            "avg_opt_volu_20d": symbol_feature_bundle.liquidity.avg_opt_volu_20d,
            "total_oi": symbol_feature_bundle.liquidity.oi,
            "mkt_width_vol": float(symbol_feature_bundle.liquidity.mkt_width_vol),
            "confidence": float(symbol_feature_bundle.liquidity.confidence),
            "liquidity_tag": symbol_feature_bundle.liquidity.liquidity_tag  # Already a string value
        }
    else:
        llm_context["liquidity"] = {}

    # Add macro data if available
    if symbol_feature_bundle.macro:
        llm_context["macro"] = {
            "risk_on_off_score": float(symbol_feature_bundle.macro.risk_on_off_score),
            "rates_trend_tag": symbol_feature_bundle.macro.rates_trend_tag,
            "curve_tag": symbol_feature_bundle.macro.curve_tag
        }
    else:
        llm_context["macro"] = {}

    return llm_context


def map_ta_outputs_to_llm_context(ta_outputs) -> Dict[str, Any]:
    """
    Convert TA outputs to LLM-friendly context
    """
    return {
        "atr_20": float(ta_outputs.atr_20),
        "regime_tag": ta_outputs.regime_tag,  # Already a string value
        "direction": ta_outputs.direction,
        "overextension_flags": ta_outputs.overextension_flags
    }