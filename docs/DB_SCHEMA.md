Filename: docs/DB_SCHEMA.md

# Database Schema – orats-tradier-advisor

> This document defines the **relational schema** for PostgreSQL.  
> Any AI assistant or developer must keep the schema logically consistent with the specs and only extend it in compatible ways.

---

## 0. Overview

Core concepts:

- **symbols** – instruments in the universe (SPY, QQQ, TQQQ, etc.)
- **settings** – strategy & system configuration
- **macro_snapshots** – daily macro state from FRED
- **sentiment_snapshots** – per-symbol sentiment from LLM + news
- **scans** – each 15-minute market scan run
- **recommendations** – trade ideas produced by a scan
- **positions** – trades you executed (manually marked)
- **logs** – system + error logs for the UI
- (Optional) **llm_calls** – debugging records for LLM requests/responses

All timestamps should be stored in **UTC** (`TIMESTAMPTZ`).

---

## 1. Table: `symbols`

Universe of tradable underlyings.

```sql
CREATE TABLE symbols (
  id              SERIAL PRIMARY KEY,
  ticker          TEXT NOT NULL UNIQUE, -- e.g. 'SPY', 'AAPL'
  name            TEXT,                 -- optional descriptive name
  type            TEXT NOT NULL,        -- 'INDEX', 'ETF', 'LEVERAGED_ETF', 'STOCK'
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	UNIQUE(ticker)
	•	INDEX ON (type)

⸻

2. Table: settings

Key–value configuration store for strategy/system settings.

CREATE TABLE settings (
  id              SERIAL PRIMARY KEY,
  key             TEXT NOT NULL UNIQUE,
  value           TEXT NOT NULL,
  description     TEXT,
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Examples of keys:
	•	min_conviction (e.g. "70")
	•	max_new_trades_per_day (e.g. "3")
	•	max_positions_per_symbol (e.g. "2")
	•	max_leveraged_spread_positions (e.g. "2")
	•	dte_long_min (e.g. "30")
	•	dte_long_max (e.g. "60")
	•	dte_spread_min (e.g. "30")
	•	dte_spread_max (e.g. "100")
	•	scan_interval_minutes (e.g. "15")
	•	sentiment_refresh_minutes (e.g. "60")

Backend code should deserialize values to correct types.

⸻

3. Table: macro_snapshots

Stores daily macro state from FRED.

CREATE TABLE macro_snapshots (
  id                  SERIAL PRIMARY KEY,
  as_of_date          DATE NOT NULL UNIQUE, -- e.g. the date for which this macro state applies

  risk_on_off_score   NUMERIC(5,2) NOT NULL,   -- 0–100
  rates_trend_tag     TEXT NOT NULL,          -- 'rising', 'falling', 'flat'
  curve_tag           TEXT NOT NULL,          -- 'normal', 'inverted', 'flat'

  raw_payload         JSONB,                  -- optional: raw FRED series values
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	UNIQUE(as_of_date)

The advisor uses the latest macro_snapshots.as_of_date <= current_date.

⸻

4. Table: sentiment_snapshots

Per-symbol sentiment from LLM + news.

CREATE TABLE sentiment_snapshots (
  id                  SERIAL PRIMARY KEY,
  symbol_id           INT NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
  as_of_time          TIMESTAMPTZ NOT NULL,         -- when this sentiment was computed

  sentiment_score     NUMERIC(5,2) NOT NULL,        -- 0–100
  tone_tag            TEXT NOT NULL,                -- 'very_bearish', 'bearish', 'neutral', 'bullish', 'very_bullish'

  summary_bullets     JSONB,                        -- list of strings
  risk_flags          JSONB,                        -- list of strings

  source_model        TEXT,                         -- which LLM/model was used
  raw_request         JSONB,                        -- optional for debug
  raw_response        JSONB,                        -- optional for debug

  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (symbol_id, as_of_time DESC)
	•	Optionally partial index on recent time window.

Retention:
We keep roughly 1 year of data; older rows can be pruned if needed.

⸻

5. Table: scans

Represents a single market scan run (every 15 minutes).

CREATE TABLE scans (
  id                  SERIAL PRIMARY KEY,
  started_at          TIMESTAMPTZ NOT NULL,
  completed_at        TIMESTAMPTZ,
  status              TEXT NOT NULL,           -- 'SUCCESS', 'FAILED', 'PARTIAL'

  market_session_tag  TEXT NOT NULL,           -- 'REGULAR', 'PRE', 'POST', 'CLOSED'
  notes               TEXT,                    -- optional error or info message

  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (started_at DESC)

⸻

6. Table: recommendations

Trade recommendations associated with a particular scan.

CREATE TABLE recommendations (
  id                      SERIAL PRIMARY KEY,
  scan_id                 INT NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  symbol_id               INT NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,

  -- Strategy
  strategy_type           TEXT NOT NULL,      -- 'LONG_CALL', 'LONG_PUT', 'BULL_PUT_SPREAD', 'BEAR_CALL_SPREAD'
  direction               TEXT NOT NULL,      -- 'bullish', 'bearish'

  expiry_date             DATE NOT NULL,
  dte                     INT NOT NULL,

  -- Structure: for long options, only short leg fields are used
  short_strike            NUMERIC(18,4),
  long_strike             NUMERIC(18,4),
  option_side             TEXT,              -- 'call' or 'put' for long trades (nullable for spreads if not needed)

  -- Pricing & risk at time of recommendation
  entry_debit_credit      NUMERIC(18,6) NOT NULL, -- positive number (debit or credit; sign stored separately)
  is_credit               BOOLEAN NOT NULL,       -- TRUE for credit spreads, FALSE for debits/longs
  max_profit              NUMERIC(18,6) NOT NULL,
  max_loss                NUMERIC(18,6) NOT NULL,
  breakeven_price         NUMERIC(18,6),
  est_pop                 NUMERIC(5,4),          -- probability of profit estimate (0–1)

  margin_required         NUMERIC(18,6),         -- advisory only

  -- Scoring
  advisor_component       NUMERIC(5,2) NOT NULL, -- quant-only score (0–100)
  sentiment_score         NUMERIC(5,2) NOT NULL, -- latest sentiment (0–100)
  macro_score             NUMERIC(5,2) NOT NULL, -- macro risk_on_off_score (0–100)
  conviction              NUMERIC(5,2) NOT NULL, -- final 0–100

  flags                   JSONB,                 -- e.g. ["conflict_news_vs_quant", "leveraged_etf", "don_t_chase_filtered"]

  explanation_short       TEXT,                  -- short text explanation
  explanation_details     JSONB,                 -- structured explanation (LLM output)

  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (scan_id)
	•	INDEX ON (symbol_id, expiry_date)
	•	INDEX ON (conviction DESC)

This table is central for:
	•	UI (Top ideas table)
	•	Historical export of recommendations vs executed/not executed.

⸻

7. Table: positions

Tracks trades the user actually executed (manually flagged).

CREATE TABLE positions (
  id                      SERIAL PRIMARY KEY,
  recommendation_id       INT REFERENCES recommendations(id) ON DELETE SET NULL,
  symbol_id               INT NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,

  strategy_type           TEXT NOT NULL,     -- same as recommendation
  direction               TEXT NOT NULL,     -- 'bullish', 'bearish'

  expiry_date             DATE NOT NULL,
  dte_at_entry            INT NOT NULL,      -- DTE when position was opened
  quantity                INT NOT NULL,      -- number of spreads / contracts (positive integer)

  entry_time              TIMESTAMPTZ NOT NULL,
  entry_price             NUMERIC(18,6) NOT NULL, -- per-unit debit/credit
  is_credit               BOOLEAN NOT NULL,

  -- Live tracking
  current_price           NUMERIC(18,6),
  pnl_pct                 NUMERIC(7,3),         -- current P&L as % of max loss or premium
  dte_current             INT,                  -- updated daily

  -- Scores at entry and now
  conviction_entry        NUMERIC(5,2) NOT NULL,
  advisor_component_entry NUMERIC(5,2) NOT NULL,
  sentiment_score_entry   NUMERIC(5,2) NOT NULL,
  macro_score_entry       NUMERIC(5,2) NOT NULL,

  conviction_now          NUMERIC(5,2),
  advisor_component_now   NUMERIC(5,2),
  sentiment_score_now     NUMERIC(5,2),
  macro_score_now         NUMERIC(5,2),

  -- Exit signals
  last_exit_action        TEXT,                -- 'EXIT_NOW', 'HOLD', 'REDUCE_SIZE', 'AVERAGE_DOWN_ONCE'
  last_exit_reason        TEXT,
  last_exit_decided_at    TIMESTAMPTZ,

  -- Position lifecycle
  status                  TEXT NOT NULL,      -- 'OPEN', 'PARTIALLY_CLOSED', 'CLOSED'
  closed_time             TIMESTAMPTZ,
  realized_pnl_pct        NUMERIC(7,3),       -- realized % on position
  notes                   TEXT,

  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (symbol_id, status)
	•	INDEX ON (expiry_date)
	•	INDEX ON (entry_time DESC)

This table is the source for:
	•	Open Positions panel in UI
	•	Exit evaluations
	•	Historical P&L analysis (via export).

⸻

8. Table: logs

Stores errors, warnings, and key events for display in the Logs tab and debugging.

CREATE TABLE logs (
  id              SERIAL PRIMARY KEY,
  level           TEXT NOT NULL,            -- 'INFO', 'WARNING', 'ERROR'
  source          TEXT NOT NULL,            -- e.g. 'scheduler', 'orats_client', 'llm_client', 'advisor', etc.
  message         TEXT NOT NULL,
  details         JSONB,                    -- structured context (exception info, payloads, identifiers)
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (created_at DESC)
	•	INDEX ON (level, created_at DESC)

UI uses this table to show:
	•	Recent errors/warnings
	•	Last few LLM/news calls statuses
	•	Last ORATS/Tradier/FRED fetch failures

⸻

9. Optional Table: llm_calls

This is optional but useful for debugging LLM behavior.

CREATE TABLE llm_calls (
  id              SERIAL PRIMARY KEY,
  call_type       TEXT NOT NULL,            -- 'NEWS_SENTIMENT', 'EXIT_DECISION', 'EXPLANATION'
  model_name      TEXT,
  symbol_id       INT REFERENCES symbols(id) ON DELETE SET NULL,
  position_id     INT REFERENCES positions(id) ON DELETE SET NULL,
  recommendation_id INT REFERENCES recommendations(id) ON DELETE SET NULL,

  request_payload JSONB NOT NULL,
  response_payload JSONB,
  success         BOOLEAN NOT NULL,
  error_message   TEXT,

  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Indexes:
	•	INDEX ON (call_type, created_at DESC)
	•	INDEX ON (symbol_id, created_at DESC)

This table should not be required for UI, but is valuable for monitoring and debugging.

⸻

10. Relationships Summary
	•	symbols ↔ recommendations
	•	recommendations.symbol_id → symbols.id
	•	symbols ↔ positions
	•	positions.symbol_id → symbols.id
	•	scans ↔ recommendations
	•	recommendations.scan_id → scans.id
	•	recommendations ↔ positions
	•	positions.recommendation_id → recommendations.id (nullable)
	•	symbols ↔ sentiment_snapshots
	•	sentiment_snapshots.symbol_id → symbols.id
	•	macro_snapshots
	•	Linked to scans/positions logically via as_of_date, not foreign keys
	•	logs and llm_calls
	•	Independent, but may reference IDs in their details / request_payload.

⸻

11. Migrations
	•	Use a migration tool such as Alembic for schema evolution.
	•	Migration scripts must:
	•	Create the tables as defined here.
	•	Add appropriate indexes and constraints.
	•	Any schema change impacting logic must also be reflected in:
	•	SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md
	•	PIPELINE_ORATS_TRADIER_ADVISOR.md
	•	This DB_SCHEMA.md.

This schema is the canonical reference for the database layer.
All backend code (ORM models, CRUD, services) must remain consistent with it.

When you’re ready for the next file, reply with **`next`**.