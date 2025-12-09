Here’s the next file.

Filename: docs/ARCH_BACKEND.md

# Backend Architecture – orats-tradier-advisor

> This document defines the **backend architecture**.  
> Any AI assistant or developer must follow this structure and keep all trading logic in the domain layer.

---

## 1. Overview

The backend is a **FastAPI** application that:

- Exposes REST endpoints for:
  - Trade recommendations
  - Positions & exits
  - Settings & symbols
  - Logs & system status
- Runs scheduled jobs for:
  - Market scans (every 15 mins during market hours)
  - Sentiment refresh (hourly + at open + major events)
  - Daily macro refresh (FRED)
- Integrates with:
  - **ORATS** (analytics, greeks, IV/HV, skew, earnings)
  - **Tradier** (live quotes, P&L)
  - **FRED** (macro)
  - **LLMs** (news/sentiment, exits, explanations)
- Persists data in **PostgreSQL** via SQLAlchemy.

**Important:**  
All **strategy logic** (signals, scoring, exits) must live under `backend/app/domain/`.  
API routes must be thin and must not contain trading logic.

---

## 2. Folder Structure

The backend must follow this structure:

```text
backend/
  app/
    api/
      v1/
        __init__.py
        routes_advisor.py
        routes_positions.py
        routes_settings.py
        routes_logs.py
        routes_control.py
    core/
      __init__.py
      config.py
      logging_config.py
      scheduler.py
      market_hours.py
    data/
      __init__.py
      orats_client.py
      tradier_client.py
      fred_client.py
      news_client.py
      llm_client.py
    db/
      __init__.py
      base.py
      session.py
      models.py
      crud/
        __init__.py
        crud_symbols.py
        crud_settings.py
        crud_macro.py
        crud_sentiment.py
        crud_scans.py
        crud_recommendations.py
        crud_positions.py
        crud_logs.py
    domain/
      __init__.py
      orats_raw.py
      features_structs.py
      features_ta.py
      features_orats.py
      advisor.py
      exits.py
      llm_payloads.py
      llm_mappers.py
      services/
        __init__.py
        service_advisor.py
        service_positions.py
        service_sentiment.py
        service_macro.py
        service_control.py
    utils/
      __init__.py
      time_utils.py
      enums.py
      errors.py
      typing.py
  tests/
    ...

If additional modules are added, they must fit this pattern and not move trading logic into api/ or data/.

⸻

3. Module Responsibilities

3.1 app/api/v1/

Purpose: HTTP layer only.

Files:
	•	routes_advisor.py
	•	GET /advisor/trades – get current top trade recommendations.
	•	GET /advisor/trades/{scan_id} – get recommendations for a past scan.
	•	routes_positions.py
	•	GET /positions/open
	•	POST /positions/execute – mark a recommendation as executed.
	•	POST /positions/update – manually adjust position status if needed.
	•	routes_settings.py
	•	GET /settings
	•	POST /settings – update symbol universe, thresholds, etc.
	•	routes_logs.py
	•	GET /logs/recent – fetch recent error/event logs for UI Logs tab.
	•	routes_control.py
	•	GET /control/status – scan loop status, panic mode status.
	•	POST /control/scan-toggle – turn scanning ON/OFF.
	•	POST /control/panic – trigger panic mode (kill switch).

Strict rule:
Routes must only:
	•	Parse inputs
	•	Call domain.services / db.crud functions
	•	Return responses

They must not implement any trading logic.

⸻

3.2 app/core/

Core infrastructure and environment.
	•	config.py
	•	Reads .env
	•	Holds typed settings (pydantic BaseSettings or similar)
	•	Examples:
	•	API keys (ORATS, Tradier, FRED, LLM)
	•	DB connection details
	•	Scan intervals (15m scan, 60m sentiment)
	•	Feature toggles (panic mode default false, etc.)
	•	logging_config.py
	•	Configures Python logging
	•	File logging + console logging
	•	Integrates with logs DB table via a custom handler (optional).
	•	scheduler.py
	•	Orchestrates:
	•	15-min market scan job
	•	Hourly sentiment refresh job
	•	Daily macro refresh job
	•	Gap-check at open
	•	Uses market_hours.py to determine when scans should run.
	•	Uses async tasks where appropriate.
	•	market_hours.py
	•	Knows US market calendar:
	•	Regular market hours
	•	Weekends
	•	Holidays (can be static to start)
	•	Provides:
	•	is_market_open(now) → bool
	•	is_regular_session(now) → bool
	•	Possibly helpers for pre/post market recognition.

⸻

3.3 app/data/

All external I/O clients. No strategy logic.
	•	orats_client.py
	•	Handles ORATS API calls.
	•	Fetches:
	•	Cores
	•	Summaries/Monies
	•	Strikes
	•	Converts raw JSON/CSV into domain.orats_raw dataclasses.
	•	Must not compute scores or make trading decisions.
	•	tradier_client.py
	•	Handles Tradier API calls.
	•	Fetches:
	•	Underlying quotes
	•	Option quotes (last, bid, ask)
	•	Used for:
	•	Live prices
	•	P&L calculations
	•	Must not compute greeks (ORATS only).
	•	fred_client.py
	•	Fetches macro series from FRED.
	•	Provides daily MacroSnapshot objects used in domain.features_orats.
	•	news_client.py
	•	Fetches raw headlines:
	•	Google/News API
	•	Optionally Twitter/Reddit via APIs or 3rd-party services.
	•	Does not analyze sentiment directly.
	•	Output is a list of HeadlineItem objects.
	•	llm_client.py
	•	Unified client for all LLM calls.
	•	Exposes async methods:
	•	fetch_news_sentiment(request: NewsSentimentRequest) -> NewsSentimentResponse
	•	decide_exit(request: ExitDecisionRequest) -> ExitDecisionResponse
	•	explain_trade(request: TradeExplanationRequest) -> TradeExplanationResponse
	•	Handles:
	•	Authentication
	•	Timeouts
	•	Retrying (if safe)
	•	Does not contain trading logic; it only translates domain.llm_payloads to API calls.

⸻

3.4 app/db/

Database layer.
	•	base.py
	•	Declarative base for SQLAlchemy models.
	•	session.py
	•	Engine and session factory.
	•	Provides get_db() dependency for FastAPI.
	•	models.py
	•	SQLAlchemy ORM models.
	•	Tables include (see docs/DB_SCHEMA.md for exact fields):
	•	symbols
	•	settings
	•	macro_snapshots
	•	sentiment_snapshots
	•	scans
	•	recommendations
	•	positions
	•	logs
	•	(Optional) orats_snapshots / orats_strikes if we store raw snapshots.
	•	crud/
	•	crud_symbols.py – CRUD for universe symbols.
	•	crud_settings.py – CRUD for strategy/config settings.
	•	crud_macro.py – store/retrieve macro snapshots.
	•	crud_sentiment.py – store/retrieve sentiment snapshots.
	•	crud_scans.py – record each scan run and link recommendations.
	•	crud_recommendations.py – store candidate trades & selected trades.
	•	crud_positions.py – executed trades, P&L, state.
	•	crud_logs.py – DB-backed logs for UI.

Rule:
CRUD modules must not do any scoring / strategy decisions, only data access.

⸻

3.5 app/domain/

This is the heart of the system. All trading logic lives here.
	•	orats_raw.py
	•	Dataclasses matching the subset of ORATS fields we use:
	•	OratsCoreSnapshot
	•	OratsStrikeRow
	•	Optional OratsSummarySnapshot
	•	These are low-level data containers.
	•	features_structs.py
	•	Defines mid-level feature dataclasses:
	•	TrendFeatures
	•	VolRegimeFeatures
	•	SkewFeatures
	•	EarningsFeatures
	•	LiquidityFeatures
	•	MacroFeatures
	•	SymbolFeatureBundle (the main “feature bundle” per symbol).
	•	Also holds MacroFeatures structure.
	•	features_ta.py
	•	Computes TA-based indicators from price history:
	•	TAOutputs (ADX, ATR, regimes, overextension flags, etc.).
	•	No API calls here; just math over historical prices.
	•	features_orats.py
	•	Connects ORATS + TA + macro:
	•	Functions to convert OratsCoreSnapshot + TAOutputs + MacroSnapshot into SymbolFeatureBundle.
	•	Computes advisor_component (0–100) from ORATS + TA only.
	•	No LLM usage here.
	•	advisor.py
	•	Implements the entry logic:
	•	Direction classification (bullish/bearish/neutral).
	•	Instrument selection:
	•	Long options vs spreads.
	•	Special rules for leveraged ETFs (spreads only).
	•	Candidate generation:
	•	Long calls/puts: DTE filters, delta targeting.
	•	Spreads: DTE filters, short leg delta, long leg width.
	•	POP & liquidity filtering.
	•	“Don’t chase” logic.
	•	Conviction calculation:
	•	advisor_component, SentimentScore, MacroScore.
	•	Quant-first & conflict rules.
	•	Selection of top trades (global caps, per-symbol caps, leveraged caps).
	•	Outputs:
	•	List of CandidateTrade objects with conviction scores.
	•	exits.py
	•	Implements the exit logic:
	•	Recomputes updated features for open positions.
	•	Recomputes conviction_now.
	•	Sets risk flags (7 DTE loss, near earnings, macro shift, gap move, etc.).
	•	Pre-filters allowed actions:
	•	EXIT_NOW, HOLD, REDUCE_SIZE, AVERAGE_DOWN_ONCE.
	•	Builds ExitDecisionRequest for LLM.
	•	Applies hard rules on top of LLM output if needed.
	•	Also implements rule-based fallback when LLM fails.
	•	llm_payloads.py
	•	Pydantic models for:
	•	NewsSentimentRequest / NewsSentimentResponse
	•	ExitDecisionRequest / ExitDecisionResponse
	•	TradeExplanationRequest / TradeExplanationResponse
	•	These models define exact JSON shapes passed to/received from LLMs.
	•	llm_mappers.py
	•	Functions that:
	•	Take SymbolFeatureBundle / TA outputs / ORATS raw data.
	•	Produce cleaned, LLM-friendly contexts:
	•	Simple keys like iv_30d, iv_hv_ratio, iv_percentile_1y.
	•	field_explanations dict mapping those keys to English descriptions.
	•	Ensures LLM never sees raw ORATS field names.
	•	services/ (domain services, not FastAPI “services”):
	•	service_advisor.py
	•	Called by scheduler and API.
	•	Orchestrates:
	•	Fetch ORATS data.
	•	Build TA + features.
	•	Pull latest sentiment & macro from DB.
	•	Call advisor.py to generate candidates.
	•	Persist scan & recommendations in DB.
	•	service_positions.py
	•	For managing positions:
	•	Mark recommendation as executed.
	•	Trigger exit evaluation for positions.
	•	Solicit exit decisions from LLM via exits.py and llm_client.
	•	service_sentiment.py
	•	For sentiment refresh jobs:
	•	Gather headlines via news_client.
	•	Build NewsSentimentRequest.
	•	Call LLM and persist results.
	•	service_macro.py
	•	For daily macro jobs:
	•	Call fred_client.
	•	Compute MacroSnapshot.
	•	Persist to DB.
	•	service_control.py
	•	For scan ON/OFF toggle, panic mode, etc.

⸻

3.6 app/utils/

Utility helpers.
	•	time_utils.py
	•	Timezone-aware helpers
	•	Convenient functions for scanning windows, durations, etc.
	•	enums.py
	•	Shared enums:
	•	Strategy types
	•	Direction tags
	•	Regime tags
	•	Exit action types, etc.
	•	errors.py
	•	Custom exception types (e.g. ExternalAPIError, LLMError, DataMissingError).
	•	typing.py
	•	Common type aliases.

⸻

4. Tests

backend/tests/ should mirror the structure of app/ at a high level:
	•	Unit tests for:
	•	domain.features_orats
	•	domain.advisor
	•	domain.exits
	•	domain.llm_mappers
	•	Integration tests for:
	•	Advisor service with mocked ORATS/Tradier/LLMs.
	•	Exit service with mocked data & LLM decisions.

The tests should not change business rules; they should assert that the code matches the behavior described in:
	•	SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md
	•	PIPELINE_ORATS_TRADIER_ADVISOR.md
	•	docs/DB_SCHEMA.md
	•	docs/API_SPEC.md
	•	docs/LLM_CONTRACTS.md

⸻

5. Non-Negotiable Architectural Rules
	1.	No trading logic in api/ or data/.
All signal generation, scoring, entry/exit decisions, and risk rules must live in domain/.
	2.	ORATS is the single source of truth for greeks and analytics.
Tradier is only for live quotes and P&L.
	3.	LLMs are called only via llm_client.py, with payloads defined in domain.llm_payloads.
	4.	No order execution.
No function should send orders to brokers. This system is advisory-only.
	5.	Any changes to the trading logic should be reflected:
	•	First in the spec docs (SYSTEM_SPEC_*.md, PIPELINE_*.md),
	•	Then in domain/ code.

This document should be treated as the canonical backend architecture reference.