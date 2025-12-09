
Filename: docs/LLM_CONTRACTS.md

# LLM Contracts – orats-tradier-advisor

> This document defines the **exact JSON contracts** for all LLM interactions.  
> Any AI assistant or developer must adhere strictly to these schemas and behaviors.

LLMs are used for:

1. **News & Sentiment** – per symbol + overall market tone.
2. **Exit Decisions** – choose between EXIT / HOLD / REDUCE / AVERAGE_DOWN_ONCE within strict guardrails.
3. **Explanations** – human-readable summaries for trades and exits.

LLMs **must not**:

- Compute greeks, prices, POP, or any numeric pricing.
- Override hard risk rules (e.g., 7 DTE loss exit).
- Invent new actions not present in `allowed_actions`.

All calls must be **low temperature**, with reasoning enabled and enough context to be accurate.

---

## 0. Shared Concepts

### 0.1 Field explanations

LLMs never see raw ORATS field names like `ivHvXernRatio1y`.  
Instead, they see simplified keys plus a dictionary of explanations:

```json
"field_explanations": {
  "iv_30d": "30-day at-the-money implied volatility, excluding earnings effects.",
  "hv_20d_ex_earn": "20-day historical volatility of daily returns, excluding earnings days.",
  "iv_hv_ratio": "Implied volatility divided by historical volatility, a measure of option expensiveness.",
  "iv_percentile_1y": "Percentile rank of current implied volatility versus the past year.",
  "iv_vs_spy_ratio": "Implied volatility of this symbol divided by SPY's implied volatility."
}

All LLM payloads that contain numeric ORATS-derived fields should also include field_explanations.

0.2 Guidance to the model

Each prompt must clearly instruct the LLM to:
	•	Read the numeric context.
	•	Use it as support, not something to override with vibes.
	•	Output valid JSON only, no prose outside JSON.
	•	Only choose from allowed enum values (actions, tone tags, etc.).

⸻

1. News & Sentiment LLM (Model A)

1.1 Request: NewsSentimentRequest

{
  "symbol": "SPY",
  "is_index_or_etf": true,
  "price_context": {
    "last_price": 480.25,
    "change_1d_pct": 0.85,
    "change_5d_pct": 1.75,
    "change_1m_pct": 3.40
  },
  "orats_context": {
    "symbol": "SPY",
    "volatility_regime": {
      "iv_30d": 0.22,
      "hv_20d_ex_earn": 0.16,
      "iv_hv_ratio": 1.38,
      "iv_percentile_1y": 72,
      "iv_vs_spy_ratio": 1.0,
      "iv_vs_etf_ratio": 0.95
    },
    "earnings": {
      "weeks_to_next": null,
      "implied_earnings_move_pct": null,
      "hist_avg_move_pct": null,
      "hist_move_std_pct": null
    },
    "trend": {
      "change_1m_pct": 3.4,
      "change_6m_pct": 12.8,
      "change_1y_pct": 18.2,
      "trend_regime_tag": "bull"
    },
    "liquidity": {
      "stock_volume_tag": "high",
      "options_liquidity_tag": "good",
      "orats_confidence_tag": "high"
    },
    "field_explanations": {
      "iv_30d": "30-day at-the-money implied volatility.",
      "iv_hv_ratio": "Implied volatility divided by historical volatility.",
      "iv_percentile_1y": "Percentile rank of IV versus the last year."
    }
  },
  "macro_summary": {
    "risk_on_off_score": 60.0,
    "rates_trend_tag": "rising",
    "curve_tag": "inverted"
  },
  "headlines": [
    {
      "source": "bloomberg",
      "title": "U.S. stocks climb as tech leads rally",
      "snippet": "Major indices advance as investors digest mixed economic data.",
      "url": "https://example.com/news1",
      "timestamp": "2025-01-02T13:45:00Z"
    },
    {
      "source": "reddit",
      "title": "Retail traders still buying the dip in QQQ",
      "snippet": "Sentiment in retail forums remains positive.",
      "url": "https://example.com/reddit1",
      "timestamp": "2025-01-02T13:30:00Z"
    }
  ],
  "recent_sentiment_history": [55.0, 58.0, 60.0]
}

Types:

type HeadlineItem = {
  source: string;       // 'bloomberg', 'wsj', 'reddit', 'twitter', etc.
  title: string;
  snippet: string;
  url: string;
  timestamp: string;    // ISO 8601
};

type PriceContext = {
  last_price: number;
  change_1d_pct: number;
  change_5d_pct: number;
  change_1m_pct: number;
};

type OratsContextForLLM = {
  symbol: string;
  volatility_regime: Record<string, any>;
  earnings: Record<string, any>;
  trend: Record<string, any>;
  liquidity: Record<string, any>;
  field_explanations: Record<string, string>;
};

type NewsSentimentRequest = {
  symbol: string;
  is_index_or_etf: boolean;
  price_context: PriceContext;
  orats_context: OratsContextForLLM;
  macro_summary: Record<string, any>;
  headlines: HeadlineItem[];
  recent_sentiment_history: number[];
};

1.2 Response: NewsSentimentResponse

{
  "symbol": "SPY",
  "sentiment_score": 64.0,
  "tone_tag": "bullish",
  "summary_bullets": [
    "Macro tone is mildly risk-on with tech leadership.",
    "No major negative catalysts in the last 24 hours.",
    "Options appear somewhat expensive but not extreme."
  ],
  "risk_flags": [
    "macro_inversion_warning"
  ]
}

Types:

type ToneTag =
  | "very_bearish"
  | "bearish"
  | "neutral"
  | "bullish"
  | "very_bullish";

type NewsSentimentResponse = {
  symbol: string;
  sentiment_score: number;   // 0–100
  tone_tag: ToneTag;
  summary_bullets: string[];
  risk_flags: string[];      // e.g. ['regulatory_risk', 'earnings_surprise']
};

LLM Instructions (for prompt):
	•	Use headlines + context to assign sentiment_score (0–100) and tone_tag.
	•	Indices/ETFs:
	•	Weight analyst/macro news more heavily, social less.
	•	Single stocks:
	•	Let social matter more, but not override obviously bad fundamentals/macro.
	•	Output only a JSON object matching NewsSentimentResponse.

⸻

2. Exit Decision LLM (Model B)

2.1 Request: ExitDecisionRequest

The backend pre-filters allowed actions based on hard rules and then asks the LLM to choose one.

{
  "symbol": "SPY",
  "strategy_type": "BULL_PUT_SPREAD",
  "allowed_actions": ["EXIT_NOW", "HOLD"],
  "entry_state": {
    "conviction_entry": 82.5,
    "advisor_component_entry": 80.0,
    "sentiment_score_entry": 60.0,
    "macro_score_entry": 55.0,
    "entry_price": 1.25,
    "entry_dte": 60,
    "entry_timestamp": "2025-01-02T15:10:00Z"
  },
  "current_state": {
    "conviction_now": 78.2,
    "advisor_component_now": 79.0,
    "sentiment_score_now": 62.0,
    "macro_score_now": 55.0,
    "current_price": 0.7,
    "pnl_pct": 14.67,
    "dte_now": 45,
    "is_gap_move": false
  },
  "orats_context": {
    "symbol": "SPY",
    "volatility_regime": {
      "iv_30d": 0.22,
      "hv_20d_ex_earn": 0.16,
      "iv_hv_ratio": 1.38,
      "iv_percentile_1y": 72
    },
    "earnings": {
      "weeks_to_next": null
    },
    "trend": {
      "change_1m_pct": 3.4,
      "trend_regime_tag": "bull"
    },
    "liquidity": {
      "stock_volume_tag": "high",
      "options_liquidity_tag": "good"
    },
    "field_explanations": {
      "iv_hv_ratio": "Implied volatility divided by historical volatility.",
      "iv_percentile_1y": "Percentile rank of current 30-day IV vs last year."
    }
  },
  "ta_context": {
    "atr_20": 5.2,
    "is_overextended": false,
    "regime_tag": "trend"
  },
  "risk_flags": {
    "near_earnings_window": false,
    "macro_shift_against": false,
    "vol_regime_changed": "up",
    "overextended_price_move": false,
    "within_7_dte_and_loss": false,
    "leveraged_etf": false
  }
}

Types:

type StrategyType =
  | "LONG_CALL"
  | "LONG_PUT"
  | "BULL_PUT_SPREAD"
  | "BEAR_CALL_SPREAD";

type ExitAction =
  | "EXIT_NOW"
  | "HOLD"
  | "REDUCE_SIZE"
  | "AVERAGE_DOWN_ONCE";

type PositionEntryState = {
  conviction_entry: number;
  advisor_component_entry: number;
  sentiment_score_entry: number;
  macro_score_entry: number;
  entry_price: number;
  entry_dte: number;
  entry_timestamp: string;
};

type PositionCurrentState = {
  conviction_now: number;
  advisor_component_now: number;
  sentiment_score_now: number;
  macro_score_now: number;
  current_price: number;
  pnl_pct: number;
  dte_now: number;
  is_gap_move: boolean;
};

type RiskFlags = {
  near_earnings_window: boolean;
  macro_shift_against: boolean;
  vol_regime_changed: "up" | "down" | "flat";
  overextended_price_move: boolean;
  within_7_dte_and_loss: boolean;
  leveraged_etf: boolean;
};

type ExitDecisionRequest = {
  symbol: string;
  strategy_type: StrategyType;
  allowed_actions: ExitAction[];
  entry_state: PositionEntryState;
  current_state: PositionCurrentState;
  orats_context: OratsContextForLLM;
  ta_context: Record<string, any>;
  risk_flags: RiskFlags;
};

2.2 Response: ExitDecisionResponse

{
  "symbol": "SPY",
  "chosen_action": "HOLD",
  "reason": "The trade is in profit but has not yet reached the preferred take-profit zone, trend and volatility context remain supportive, and there is no imminent earnings or macro shock.",
  "confidence": 0.87
}

Types:

type ExitDecisionResponse = {
  symbol: string;
  chosen_action: ExitAction;
  reason: string;
  confidence?: number;  // optional, 0–1 if the model self-estimates confidence
};

LLM Instructions (for prompt):
	•	You must choose exactly one action from allowed_actions.
	•	Do not invent new actions.
	•	Use numeric context (conviction, P&L, DTE, risk flags) to justify your choice.
	•	Examples:
	•	If close to expiry with loss and within_7_dte_and_loss = true, EXIT_NOW.
	•	If conviction_now has dropped significantly and the trade is stagnant, lean to EXIT_NOW or REDUCE_SIZE.
	•	If conviction is still strong and P&L is modest, HOLD can be appropriate.
	•	Output only a JSON object matching ExitDecisionResponse.

Backend rules around this:
	•	Backend enforces hard rules before requesting:
	•	If within_7_dte_and_loss = true, allowed_actions will be ["EXIT_NOW"] only.
	•	AVERAGE_DOWN_ONCE is included only when strict risk conditions are satisfied.
	•	Backend can still override if necessary, but by design it should trust the chosen action within the allowed set.

⸻

3. Explanation LLM (Model C or reused B)

3.1 Trade Explanation

Used to create human-readable summaries for recommended trades.

3.1.1 Request: TradeExplanationRequest

{
  "symbol": "SPY",
  "strategy_type": "BULL_PUT_SPREAD",
  "direction": "bullish",
  "candidate_trade": {
    "expiry_date": "2025-03-21",
    "dte": 45,
    "short_strike": 470.0,
    "long_strike": 465.0,
    "option_side": "put",
    "entry_debit_credit": 1.25,
    "is_credit": true,
    "max_profit": 125.0,
    "max_loss": 375.0,
    "est_pop": 0.68,
    "advisor_component": 82.5,
    "conviction": 78.2
  },
  "feature_bundle": {
    "trend": {
      "change_1m_pct": 3.4,
      "change_6m_pct": 12.8,
      "trend_regime_tag": "bull"
    },
    "vol": {
      "iv_30d": 0.22,
      "iv_hv_ratio": 1.38,
      "iv_percentile_1y": 72,
      "vol_regime_tag": "expensive"
    },
    "earnings": {
      "weeks_to_next": null,
      "earnings_risk_tag": "none"
    },
    "liquidity": {
      "liquidity_tag": "good"
    },
    "macro": {
      "risk_on_off_score": 60.0
    },
    "field_explanations": {
      "iv_hv_ratio": "Implied volatility divided by historical volatility.",
      "iv_percentile_1y": "Percentile rank of IV versus last year."
    }
  }
}

Types:

type TradeExplanationRequest = {
  symbol: string;
  strategy_type: StrategyType;
  direction: "bullish" | "bearish";
  candidate_trade: {
    expiry_date: string;
    dte: number;
    short_strike?: number | null;
    long_strike?: number | null;
    option_side?: "call" | "put" | null;
    entry_debit_credit: number;
    is_credit: boolean;
    max_profit: number;
    max_loss: number;
    est_pop: number;
    advisor_component: number;
    conviction: number;
  };
  feature_bundle: {
    trend: Record<string, any>;
    vol: Record<string, any>;
    earnings: Record<string, any>;
    liquidity: Record<string, any>;
    macro: Record<string, any>;
    field_explanations: Record<string, string>;
  };
};

3.1.2 Response: TradeExplanationResponse

{
  "symbol": "SPY",
  "strategy_type": "BULL_PUT_SPREAD",
  "short_paragraph": "This trade sells downside premium in SPY while the broader trend remains bullish and option prices appear moderately elevated relative to realized volatility. The structure benefits if SPY holds above the short put strike and volatility normalizes.",
  "bullet_points": [
    "SPY has a positive 1-month and 6-month trend.",
    "Implied volatility is higher than historical, favoring premium selling.",
    "No near-term earnings events or stock-specific shocks.",
    "Liquidity is strong, which supports tighter execution."
  ]
}

Types:

type TradeExplanationResponse = {
  symbol: string;
  strategy_type: StrategyType;
  short_paragraph: string; // 2–4 sentences
  bullet_points: string[];
};

LLM Instructions (for prompt):
	•	Explain in plain language why this trade makes sense:
	•	Trend context.
	•	Volatility context (cheap vs expensive).
	•	Earnings risk.
	•	Liquidity.
	•	Avoid numbers that contradict the provided context.
	•	Avoid making promises of profit; describe conditions under which the trade works.
	•	Output only a JSON object.

⸻

3.2 Exit Explanation

Optionally separate from ExitDecision; sometimes reuses its reason, but can be richer.

3.2.1 Request: ExitExplanationRequest

{
  "symbol": "SPY",
  "strategy_type": "BULL_PUT_SPREAD",
  "exit_decision": {
    "symbol": "SPY",
    "chosen_action": "EXIT_NOW",
    "reason": "The trade is close to expiry, still in a loss, and recent sentiment and trend have deteriorated.",
    "confidence": 0.88
  },
  "entry_state": {
    "conviction_entry": 82.5,
    "advisor_component_entry": 80.0,
    "sentiment_score_entry": 60.0,
    "macro_score_entry": 55.0,
    "entry_price": 1.25,
    "entry_dte": 60,
    "entry_timestamp": "2025-01-02T15:10:00Z"
  },
  "current_state": {
    "conviction_now": 55.0,
    "advisor_component_now": 57.0,
    "sentiment_score_now": 40.0,
    "macro_score_now": 48.0,
    "current_price": 2.0,
    "pnl_pct": -20.0,
    "dte_now": 5,
    "is_gap_move": false
  },
  "risk_flags": {
    "near_earnings_window": false,
    "macro_shift_against": true,
    "vol_regime_changed": "up",
    "overextended_price_move": false,
    "within_7_dte_and_loss": true,
    "leveraged_etf": false
  }
}

Types:

type ExitExplanationRequest = {
  symbol: string;
  strategy_type: StrategyType;
  exit_decision: ExitDecisionResponse;
  entry_state: PositionEntryState;
  current_state: PositionCurrentState;
  risk_flags: RiskFlags;
};

3.2.2 Response: ExitExplanationResponse

{
  "symbol": "SPY",
  "strategy_type": "BULL_PUT_SPREAD",
  "short_paragraph": "The position is near expiry, underwater, and both the quantitative score and sentiment have deteriorated since entry. With only a few days left and downside risks still present, exiting now avoids further time decay and adverse moves.",
  "bullet_points": [
    "Conviction score has dropped significantly from entry to now.",
    "The trade is within 7 days to expiry and currently in a loss.",
    "Macro and sentiment have shifted against the original bullish thesis.",
    "Staying in the trade offers limited recovery time relative to the remaining risk."
  ]
}

Types:

type ExitExplanationResponse = {
  symbol: string;
  strategy_type: StrategyType;
  short_paragraph: string;
  bullet_points: string[];
};


⸻

4. LLM Configuration & Behavior Rules
	1.	Temperature & Reasoning
	•	Use low temperature for all calls.
	•	Prefer models with strong reasoning ability over raw speed.
	•	For news/exit decisions, allow enough tokens for rich context, not just a few headlines.
	2.	No pricing/math
	•	LLMs must not:
	•	Compute greeks.
	•	Price options.
	•	Recalculate POP.
	•	All pricing context is read-only.
	3.	Action boundaries
	•	For exit decisions:
	•	allowed_actions defines the entire action space.
	•	LLM must pick exactly one, no additions.
	•	Backend pre-filters allowed_actions based on hard rules:
	•	within_7_dte_and_loss = true → only EXIT_NOW.
	•	AVERAGE_DOWN_ONCE offered only when risk conditions are met.
	4.	Fallback behavior
	•	If model output is invalid JSON or missing required fields:
	•	Backend must fall back to rule-based decision.
	•	Mark decision as “Rule-based exit (LLM failed)” in logs and UI.
	5.	Privacy / Logging
	•	raw_request and raw_response may be stored in DB (as JSONB) for debug.
	•	For production use, consider truncating or anonymizing as necessary.

⸻

5. Implementation Notes for AI Tools
	•	When generating prompts:
	•	Include a clear instruction at the end:
“Respond with a single JSON object matching the provided schema. Do not include any additional text.”
	•	Always include field_explanations for any non-obvious numeric fields.
	•	Keep payloads compact but informative:
	•	Don’t dump entire historical series, just high-level aggregates and tags.
	•	The LLM must always be treated as a helper, not the final authority:
	•	Hard risk rules live in Python and are applied before and after LLM calls.

This file is the canonical reference for how the backend communicates with LLMs.
