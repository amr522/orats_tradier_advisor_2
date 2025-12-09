# orats-tradier-advisor

An **AI-assisted options trading advisor** that scans ORATS + Tradier + macro + news/sentiment and suggests **high-probability swing trades** (long options and credit spreads) on a small universe of highly liquid underlyings.

**Important:**  
This is an **advisory system only**. It does **not** place trades. You decide what to execute.

---

## 1. What this project does

`orats-tradier-advisor` runs locally and:

- Monitors a universe of:
  - `SPY`, `QQQ`
  - Leveraged ETFs: `TQQQ`, `SQQQ`, `SPXL` (credit spreads only)
  - 5–10 liquid stocks (configurable)
- Uses **ORATS** as the primary source of:
  - Option greeks
  - IV/HV
  - Skew & term structure
  - Earnings metrics
  - Liquidity & surface quality
- Uses **Tradier** only for:
  - Live underlying + option quotes
  - P&L tracking
- Uses **FRED** for:
  - Daily macro snapshot (risk-on/off score)
- Uses **LLMs** for:
  - News + sentiment scoring (using Google News-like sources via NewsAPI.org per symbol + market)
  - Exit decisions (EXIT / HOLD / REDUCE / AVERAGE_DOWN_ONCE), within strict guardrails
  - Human-readable explanations for ideas and exits

The system:

- Runs a **market scan every 15 minutes** during US market hours
- Refreshes **sentiment hourly**, plus at open and after major macro events
- Suggests **3–5 best trades** (or “no trade now”) with a **conviction score (0–100)**
- Tracks only the trades **you mark as executed** and monitors them for:
  - Take-profit opportunities
  - Time-based exits
  - Exit vs average-down decisions

---

## 2. Key principles

- **Advisory only** – no order routing, no auto-execution
- **Quant-first** – ORATS + TA drive the core score; sentiment is a modifier, not a replacement
- **Risk-first** – leveraged ETFs have stricter rules & caps; 7 DTE loss is a hard exit rule
- **Small universe, deep analysis** – indices + a handful of liquid names, done well
- **LLMs are assistants, not calculators** – they do not price options or compute greeks

---

## 3. Tech stack

**Backend**

- Python **3.11**
- FastAPI
- PostgreSQL
- ORATS API
- Tradier API
- FRED API
- Async HTTP client for LLMs (DeepSeek or similar)
- Type hints everywhere, with:
  - `black` (formatter)
  - `ruff` (linter)
  - `mypy` (type checker)

**Frontend**

- React + TypeScript
- Component library (e.g. MUI)
- Recharts (for price/IV charts)
- Dark mode by default (trading style), light mode optional

**Deployment**

- Local-only
- Docker + docker-compose (backend + Postgres, and optionally frontend)
- Configuration via `.env` (see `.env.example`)

---

## 4. High-level architecture

- **Backend** (FastAPI)
  - `domain/` – trading logic (features, advisor, exits, LLM payloads)
  - `data/` – ORATS, Tradier, FRED, news client wrappers
  - `db/` – SQLAlchemy models & DB session
  - `core/` – config, scheduler, market hours
  - `services/` – application services (recommendations, positions, logs, settings)
  - `api/v1/` – REST endpoints only; no strategy logic lives here

- **Frontend** (React)
  - Dashboard with:
    - Market overview (SPY, QQQ, VIX, overall sentiment)
    - Top 3–5 trade ideas table
    - Trade detail drawer
    - Open Positions panel (with exit signals)
    - Logs tab
    - News & sentiment tab
    - Settings panel

---

## 5. Behavior summary

### 5.1 Entries

- Scans every 15 min during US market hours
- For each symbol:
  - Builds ORATS + TA + Macro feature bundle
  - Pulls latest Sentiment snapshot
  - Decides **direction**: bullish / bearish / neutral
  - Chooses instrument:
    - Long calls/puts when vol is cheap + strong trend
    - Credit spreads when vol is expensive or for leveraged ETFs
  - Generates candidates:
    - Long options: ~30–60 DTE, smart delta targeting (0.35–0.50 vs 0.50–0.65)
    - Spreads: ~30–100 DTE (30–60 for leveraged), short leg ~0.15–0.30 delta
  - Filters by POP, liquidity, earnings risk, “don’t chase” logic

- Computes **advisor_component** (quant-only) and combines with sentiment + macro into **conviction (0–100)**.

- **Quant-first rule**:
  - If `advisor_component < 60`, conviction cannot reach 70 (no sentiment-only trades)

- **Conflict rule**:
  - If quant very strong and sentiment very negative:
    - Trade can still be suggested, but conviction is capped and flagged with a warning.

- Applies portfolio rules:
  - Max **3 new trades per day**
  - Max **2 open positions per symbol**
  - Max **1–2 leveraged ETF spreads** in total

- Returns top **3–5 trades** or **“No trade right now”**.

### 5.2 Exits

- For each **executed** trade (you mark it in the UI):

  - Recomputes updated features, sentiment, macro.
  - Recomputes `conviction_now`.
  - Checks:
    - Take-profit zone for spreads (~50–70% of max profit).
    - Time decay / stagnation ( >50% of DTE gone with no progress).
    - 7 DTE loss hard rule – if DTE ≤ 7 and in loss, recommend EXIT.
    - Gap moves at open (1.5–2 ATR moves).

- Pre-filters valid actions (Python guardrails):
  - `EXIT_NOW`, `HOLD`, `REDUCE_SIZE`, `AVERAGE_DOWN_ONCE`
  - `AVERAGE_DOWN_ONCE` only if strict conditions are met (strong conviction_now, no near earnings, risk caps, etc.)

- Builds `ExitDecisionRequest` and sends to Exit LLM (Model B):
  - LLM picks 1 allowed action and explains why.
  - System treats that as the official recommendation for UI.

- If LLM fails:
  - Fallback to rule-based exit logic.
  - Position is marked: `"Rule-based exit (LLM failed)"` with a yellow warning.

---

## 6. Getting started (high-level)

> Exact commands and Docker details will be defined once implementation starts.  
> This section is intentionally minimal at repo creation time.

1. **Clone repo** (local only).
2. Create and edit `.env` based on `.env.example`.
3. Ensure Python 3.11 and Docker are installed.
4. (Later) Start services:
   - `docker-compose up` (backend + DB, and optionally frontend dev container)
5. Access dashboard in browser once frontend is running.

Detailed setup instructions will live in future sections once the code is generated.

---

## 7. Configuration

All configuration is driven by environment variables and DB `settings` table.

Examples (see `.env.example`):

- API keys:
  - `ORATS_API_KEY`
  - `TRADIER_API_KEY`
  - `FRED_API_KEY`
  - `LLM_PROVIDER_API_KEY`
- DB settings:
  - `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- App settings:
  - `ENV=local`
  - `SCAN_INTERVAL_MINUTES=15`
  - `SENTIMENT_REFRESH_MINUTES=60`

Runtime-tunable settings (in DB / UI):

- Min conviction threshold (default 70)
- DTE ranges for long options and spreads
- Trade / position caps
- Symbol universe list
- Optional notification settings (sound / popup)

---

## 8. Documentation map

All implementation must respect the following docs:

- **System behavior & strategy**
  - `SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md`
- **Pipelines**
  - `PIPELINE_ORATS_TRADIER_ADVISOR.md`
- **Backend architecture**
  - `docs/ARCH_BACKEND.md`
- **Database schema**
  - `docs/DB_SCHEMA.md`
- **API endpoints and payloads**
  - `docs/API_SPEC.md`
- **LLM contracts and prompts**
  - `docs/LLM_CONTRACTS.md`
- **Guidance for AI tools**
  - `docs/AI_WORKFLOW.md`

Any AI code generator should:

1. Read those files first.
2. Implement code that matches the described behavior.
3. Not change the strategy logic unless explicitly requested.

---

## 9. Development notes

- Use:
  - `black` for formatting,
  - `ruff` for linting,
  - `mypy` for type checking.
- All trading logic should live in **`backend/app/domain/`**:
  - Feature building
  - Advisor (entry logic)
  - Exits (exit logic)
  - LLM payload definitions
- API routes should be **thin wrappers** that call domain services.

---

## 10. Status

At repo creation, this project is in **specification phase**:

- No code is assumed to exist yet.
- The next step is to generate backend and frontend code **strictly following** the spec and pipeline docs.