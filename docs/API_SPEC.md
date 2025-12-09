Here’s the next file.

Filename: docs/API_SPEC.md

# API Specification – orats-tradier-advisor

> This document defines the **public REST API** for the backend (FastAPI).  
> Any AI assistant or developer must respect these contracts and not change routes/semantics unless explicitly instructed.

Base URL (local dev, typical):  
`http://localhost:<PORT>/api/v1`

All responses are JSON. All timestamps are ISO 8601 in UTC.

---

## 0. Common Types

### 0.1 StrategyType

```ts
type StrategyType =
  | "LONG_CALL"
  | "LONG_PUT"
  | "BULL_PUT_SPREAD"
  | "BEAR_CALL_SPREAD";

0.2 PositionStatus

type PositionStatus =
  | "OPEN"
  | "PARTIALLY_CLOSED"
  | "CLOSED";

0.3 ExitAction

type ExitAction =
  | "EXIT_NOW"
  | "HOLD"
  | "REDUCE_SIZE"
  | "AVERAGE_DOWN_ONCE";


⸻

1. Advisor – Recommendations

1.1 GET /advisor/trades

Return current top trade recommendations for the most recent successful scan.

Query params (optional):
	•	symbol – filter by ticker (e.g. SPY)
	•	min_conviction – override minimum conviction (float, default uses settings)
	•	limit – max number of trades to return (default 5, max 20)

Response 200:

{
  "scan": {
    "id": 123,
    "started_at": "2025-01-02T14:30:00Z",
    "completed_at": "2025-01-02T14:30:02Z",
    "status": "SUCCESS",
    "market_session_tag": "REGULAR"
  },
  "trades": [
    {
      "id": 456,
      "symbol": "SPY",
      "symbol_type": "ETF",
      "strategy_type": "BULL_PUT_SPREAD",
      "direction": "bullish",
      "expiry_date": "2025-03-21",
      "dte": 45,
      "short_strike": 470.0,
      "long_strike": 465.0,
      "option_side": "put",
      "entry_debit_credit": 1.25,
      "is_credit": true,
      "max_profit": 125.0,
      "max_loss": 375.0,
      "breakeven_price": 468.75,
      "est_pop": 0.68,
      "margin_required": 375.0,
      "advisor_component": 82.5,
      "sentiment_score": 64.0,
      "macro_score": 55.0,
      "conviction": 78.2,
      "flags": [
        "leveraged_etf:false",
        "conflict_news_vs_quant:false",
        "don_t_chase_filtered:false"
      ],
      "explanation_short": "Bullish spread in SPY with rich puts and supportive trend.",
      "created_at": "2025-01-02T14:30:01Z"
    }
  ]
}

If there is no successful scan yet:

Response 200:

{
  "scan": null,
  "trades": []
}


⸻

1.2 GET /advisor/trades/{scan_id}

Return recommendations for a specific past scan.

Path params:
	•	scan_id – integer id from scans table

Response 200:

Same shape as /advisor/trades, but for the requested scan:

{
  "scan": { "...": "..." },
  "trades": [ { "...": "..." } ]
}

Response 404:

{
  "detail": "Scan not found"
}


⸻

2. Positions – Executed Trades & Monitoring

2.1 GET /positions/open

Return all open positions.

Query params (optional):
	•	symbol – filter by ticker
	•	strategy_type – filter by strategy type
	•	include_closed – boolean, if true return closed positions as well (default false)

Response 200:

{
  "positions": [
    {
      "id": 101,
      "symbol": "SPY",
      "symbol_type": "ETF",
      "strategy_type": "BULL_PUT_SPREAD",
      "direction": "bullish",

      "expiry_date": "2025-03-21",
      "dte_at_entry": 60,
      "dte_current": 45,
      "quantity": 2,

      "entry_time": "2025-01-02T15:10:00Z",
      "entry_price": 1.25,
      "is_credit": true,

      "current_price": 0.75,
      "pnl_pct": 13.33,

      "conviction_entry": 82.5,
      "advisor_component_entry": 80.0,
      "sentiment_score_entry": 60.0,
      "macro_score_entry": 55.0,

      "conviction_now": 78.2,
      "advisor_component_now": 79.0,
      "sentiment_score_now": 62.0,
      "macro_score_now": 55.0,

      "last_exit_action": "HOLD",
      "last_exit_reason": "Trend still supportive, TP not fully reached.",
      "last_exit_decided_at": "2025-01-03T14:45:00Z",

      "status": "OPEN",
      "closed_time": null,
      "realized_pnl_pct": null,
      "notes": null,

      "exit_flags": [
        "tp_zone:partial",
        "near_earnings:false",
        "within_7_dte_and_loss:false"
      ]
    }
  ]
}


⸻

2.2 POST /positions/execute

Mark a recommendation as executed to create a tracked position.

Body:

{
  "recommendation_id": 456,
  "quantity": 2,
  "execution_price": 1.28,
  "execution_time": "2025-01-02T15:10:00Z"
}

	•	execution_time may be omitted → backend uses current time.
	•	quantity must be positive integer.

Response 201:

{
  "position": {
    "id": 101,
    "symbol": "SPY",
    "strategy_type": "BULL_PUT_SPREAD",
    "direction": "bullish",
    "expiry_date": "2025-03-21",
    "dte_at_entry": 60,
    "quantity": 2,
    "entry_time": "2025-01-02T15:10:00Z",
    "entry_price": 1.28,
    "is_credit": true,
    "status": "OPEN",
    "conviction_entry": 82.5,
    "advisor_component_entry": 80.0,
    "sentiment_score_entry": 60.0,
    "macro_score_entry": 55.0
  }
}

Response 400 examples:
	•	If recommendation does not exist or is invalid.
	•	If symbol/universe constraints disallow new positions.

⸻

2.3 POST /positions/update

Manual update hook for position status / notes.
(Used sparingly; main updates are automated.)

Body:

{
  "position_id": 101,
  "status": "CLOSED",
  "closed_time": "2025-01-10T20:00:00Z",
  "realized_pnl_pct": 24.5,
  "notes": "Closed manually at EOD."
}

All fields optional except position_id. Backend must:
	•	Only apply provided fields.
	•	Recalculate/correct derived fields where necessary.

Response 200:

{
  "position": {
    "...": "updated position object..."
  }
}

Response 404:

{
  "detail": "Position not found"
}


⸻

3. Settings & Symbols

3.1 GET /settings

Return current settings values.

Response 200:

{
  "settings": {
    "min_conviction": 70.0,
    "max_new_trades_per_day": 3,
    "max_positions_per_symbol": 2,
    "max_leveraged_spread_positions": 2,
    "dte_long_min": 30,
    "dte_long_max": 60,
    "dte_spread_min": 30,
    "dte_spread_max": 100,
    "scan_interval_minutes": 15,
    "sentiment_refresh_minutes": 60
  }
}

Implementation detail: backend may read from settings table and cast values.

⸻

3.2 POST /settings

Update settings values (partial updates supported).

Body:

{
  "min_conviction": 72.0,
  "max_new_trades_per_day": 3,
  "max_positions_per_symbol": 2
}

Backend:
	•	Validates values.
	•	Saves to settings table.
	•	May require restart of scheduler for some changes; that can be documented.

Response 200:

{
  "settings": {
    "min_conviction": 72.0,
    "max_new_trades_per_symbol": 2,
    "...": "other settings, unchanged"
  }
}


⸻

3.3 GET /symbols

Return current universe of symbols.

Response 200:

{
  "symbols": [
    {
      "id": 1,
      "ticker": "SPY",
      "name": "SPDR S&P 500 ETF",
      "type": "ETF",
      "is_active": true
    },
    {
      "id": 2,
      "ticker": "TQQQ",
      "name": "ProShares UltraPro QQQ",
      "type": "LEVERAGED_ETF",
      "is_active": true
    }
  ]
}


⸻

3.4 POST /symbols

Add or update a symbol in the universe.

Body:

{
  "ticker": "AAPL",
  "name": "Apple Inc.",
  "type": "STOCK",
  "is_active": true
}

If ticker exists, this acts as an update for name and is_active.

Response 200:

{
  "symbol": {
    "id": 10,
    "ticker": "AAPL",
    "name": "Apple Inc.",
    "type": "STOCK",
    "is_active": true
  }
}

Response 400:
	•	If type is invalid or ticker is blank.

⸻

4. Logs & Monitoring

4.1 GET /logs/recent

Return recent logs for the Logs tab.

Query params (optional):
	•	limit – max number of log entries (default 50, max 500)
	•	level – "INFO" | "WARNING" | "ERROR"

Response 200:

{
  "logs": [
    {
      "id": 999,
      "level": "ERROR",
      "source": "orats_client",
      "message": "Failed to fetch ORATS core snapshot for SPY",
      "details": {
        "symbol": "SPY",
        "http_status": 503
      },
      "created_at": "2025-01-02T14:30:05Z"
    }
  ]
}


⸻

4.2 GET /logs/llm

Optional endpoint for LLM call history (if llm_calls table is used).

Query params (optional):
	•	limit – max entries (default 50)
	•	call_type – "NEWS_SENTIMENT" | "EXIT_DECISION" | "EXPLANATION"

Response 200:

{
  "llm_calls": [
    {
      "id": 321,
      "call_type": "EXIT_DECISION",
      "model_name": "deepseek-reasoner",
      "symbol": "SPY",
      "position_id": 101,
      "success": true,
      "error_message": null,
      "created_at": "2025-01-02T14:45:00Z"
    }
  ]
}

Backend can omit request_payload / response_payload or return only minimal info for privacy.

⸻

5. Control & Status

5.1 GET /control/status

Return status of scanning & sentiment loops and panic mode.

Response 200:

{
  "scan_enabled": true,
  "panic_mode": false,
  "last_scan": {
    "id": 123,
    "started_at": "2025-01-02T14:30:00Z",
    "completed_at": "2025-01-02T14:30:02Z",
    "status": "SUCCESS"
  },
  "last_sentiment_refresh": "2025-01-02T14:00:00Z",
  "market_open": true
}


⸻

5.2 POST /control/scan-toggle

Temporarily pause/resume the 15-minute scan loop.

Body:

{
  "scan_enabled": false
}

Response 200:

{
  "scan_enabled": false
}

Implementation:
	•	Updates an in-memory flag and/or a DB flag in settings / service_control.
	•	Scheduler checks this flag before launching scans.

⸻

5.3 POST /control/panic

Kill-switch / panic mode.
	•	Immediately stops:
	•	Scan loop
	•	Exit alerts (no new exit decisions)
	•	Marks system as panic_mode = true until manually reset (by another call).

Body:

{
  "panic_mode": true
}

Response 200:

{
  "panic_mode": true
}

Implementation:
	•	Must be checked by all scheduled jobs:
	•	If panic_mode = true, no scans or exit evaluations are run.
	•	UI should display a clear indicator when system is in panic mode.

⸻

6. Exports

6.1 GET /export/recommendations/today

Export today’s recommendations (for user’s analysis).

Query params (optional):
	•	format – "csv" or "json" (default "json")

Response 200 (JSON):

{
  "date": "2025-01-02",
  "recommendations": [
    {
      "id": 456,
      "symbol": "SPY",
      "strategy_type": "BULL_PUT_SPREAD",
      "direction": "bullish",
      "expiry_date": "2025-03-21",
      "dte": 45,
      "conviction": 78.2,
      "advisor_component": 82.5,
      "sentiment_score": 64.0,
      "macro_score": 55.0,
      "max_profit": 125.0,
      "max_loss": 375.0,
      "est_pop": 0.68,
      "created_at": "2025-01-02T14:30:01Z"
    }
  ]
}

Response for CSV:
	•	Content-Type: text/csv
	•	Backend returns CSV data matching the same fields.

⸻

6.2 GET /export/history

Export historical recommendations + execution info.

Query params (optional):
	•	start_date – ISO date (inclusive)
	•	end_date – ISO date (inclusive)
	•	symbol – optional ticker filter
	•	format – "csv" or "json" (default "csv" is fine)

Response 200 (CSV typical):

Each row may include:
	•	recommendation id, symbol, strategy type, expiry, dte, conviction, advisor score, sentiment, macro, max profit/loss, POP
	•	executed flag, position id if executed, realized P&L if closed.

Example JSON form:

{
  "rows": [
    {
      "recommendation_id": 456,
      "symbol": "SPY",
      "strategy_type": "BULL_PUT_SPREAD",
      "conviction": 78.2,
      "executed": true,
      "position_id": 101,
      "status": "CLOSED",
      "realized_pnl_pct": 24.5
    }
  ]
}


⸻

7. LLM & Sentiment Endpoints (internal / optional)

These may be internal-only endpoints, not exposed in UI, but helpful for debugging.

7.1 GET /sentiment/latest

Return the latest sentiment snapshot per symbol.

Response 200:

{
  "symbols": [
    {
      "symbol": "SPY",
      "sentiment_score": 64.0,
      "tone_tag": "bullish",
      "as_of_time": "2025-01-02T14:00:00Z",
      "summary_bullets": [
        "Macro tone mildly risk-on.",
        "Recent headlines show limited downside catalysts."
      ]
    }
  ]
}


⸻

8. Error Format

Standard error responses:

4xx/5xx:

{
  "detail": "Human-readable error message"
}

For validation errors, use FastAPI’s default structure, or wrap in:

{
  "detail": [
    {
      "loc": ["body", "field_name"],
      "msg": "error message",
      "type": "type_error"
    }
  ]
}


⸻

9. Rules for Implementations
	1.	Do not invent new endpoints unless necessary. If added, they must be consistent with the schema and specs.
	2.	Do not change semantics of existing endpoints without updating this file.
	3.	API routes must be thin:
	•	No trading logic in route functions.
	•	Routes should call domain.services and db.crud only.
	4.	All numeric values should be in sane units:
	•	Prices in the underlying currency (e.g. USD).
	•	P&L % as percentage (e.g. 24.5 = 24.5%).
	•	Probabilities (POP) as fraction 0–1.

This file is the canonical reference for how the frontend communicates with the backend.
