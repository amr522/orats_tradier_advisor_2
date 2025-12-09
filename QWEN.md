# orats-tradier-advisor Project Context

## Project Overview

The `orats-tradier-advisor` is an AI-assisted options trading advisor that scans ORATS, Tradier, macroeconomic data (FRED), and news/sentiment feeds to suggest high-probability swing trades (long options and credit spreads) for a small universe of highly liquid underlyings. This is an advisory system only - it does NOT place trades automatically. Users decide what to execute based on the system's recommendations.

## Core Functionality

### Trading Universe
The system monitors:
- Indices: `SPY`, `QQQ`
- Leveraged ETFs: `TQQQ`, `SQQQ`, `SPXL` (credit spreads only)
- 5-10 configurable liquid stocks

### Data Sources & Responsibilities
- **ORATS**: Primary source for option greeks, IV/HV, skew, term structure, earnings metrics, liquidity & surface quality
- **Tradier**: Live underlying and option quotes, P&L tracking only
- **FRED**: Daily macro snapshot (risk-on/off score)
- **LLMs**: News + sentiment scoring, exit decisions (EXIT/HOLD/REDUCE/AVERAGE_DOWN_ONCE), human-readable explanations

### Trading Logic
- **Timeframe**: Swing trading with 30-100 DTE
- **Strategies**: Directional long options and credit spreads
- **Schedule**: Market scan every 15 minutes during US market hours, sentiment refresh hourly plus at open and after major events
- **Output**: 3-5 best trades or "no trade now" with conviction score (0-100)

## Architecture

### Tech Stack
- **Backend**: Python 3.11, FastAPI
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Frontend**: React + TypeScript with MUI components
- **LLMs**: DeepSeek or similar for reasoning tasks

### Backend Structure
```
backend/
  app/
    api/v1/          # FastAPI routes (thin wrappers)
    core/            # Config, scheduler, market hours
    data/            # ORATS, Tradier, FRED, news clients
    db/              # SQLAlchemy models & CRUD operations
    domain/          # *Core trading logic* (advisor, exits, features)
    utils/           # Helpers, enums, error types, typing
```

### Critical Architecture Rule
**All trading logic must live in `backend/app/domain/`**. API routes must be thin wrappers that call domain services and should not contain any trading logic.

## Key Trading Rules

### Conviction Scoring
- `conviction = 0.6*advisor_component + 0.3*SentimentScore + 0.1*MacroScore`
- Quant-first rule: if `advisor_component < 60`, conviction cannot reach ≥70
- Conflict rule: if ORATS very strong (≥82) & sentiment very negative (≤30), use heavier quant weighting and cap at 82

### Restrictions
- Max 3 new trades per day
- Max 2 open positions per symbol
- Max 1-2 leveraged ETF spreads total
- 7 DTE loss rule: if DTE ≤ 7 and in loss, recommend EXIT_NOW
- Leveraged ETFs: spreads only, stricter POP (≥70-75%) and conviction (≥75) requirements

### Entry Logic
1. Fetch ORATS data and build feature bundle
2. Determine direction (bullish/bearish/neutral) from trend + sentiment + macro
3. Choose instrument type based on volatility regime and symbol type
4. Apply "don't chase" logic to avoid chasing overextended moves
5. Generate candidates with DTE and delta targeting
6. Apply POP and liquidity filters
7. Calculate conviction with quant-first formula
8. Apply portfolio-level constraints to select top 3-5 trades

### Exit Logic
1. Recompute features, sentiment, and conviction for open positions
2. Check hard rules (7 DTE loss, earnings proximity, etc.)
3. Pre-filter allowed actions (EXIT_NOW, HOLD, REDUCE_SIZE, AVERAGE_DOWN_ONCE)
4. Build ExitDecisionRequest with feature bundle and risk flags
5. Call LLM to choose action from allowed set
6. Apply decision to position

## System Behavior

### Safety Mechanisms
- NO auto-execution of trades
- LLMs cannot override hard risk rules
- LLM failures trigger fallback to rule-based decisions
- Panic mode for emergency shutdown
- Quant-first approach prevents sentiment-only trades

### Pipelines
1. **Market Scan Pipeline**: 15-min scans during market hours
2. **Sentiment Pipeline**: Hourly updates plus at open and after events
3. **Macro Pipeline**: Daily refresh
4. **Exit Pipeline**: Per-position monitoring with special gap checks at open
5. **LLM Orchestration**: Parallel calls with concurrency limits and fallbacks

## Development Guidelines

### Code Organization
- Strategy logic: `backend/app/domain/` (advisor.py, exits.py, features_*.py)
- API routes: `backend/app/api/v1/` (thin, no trading logic)
- Data clients: `backend/app/data/` (ORATS/Tradier/FRED/LLM clients)
- Database: `backend/app/db/` (models and CRUD operations)

### ORATS Usage
- ORATS is the single source of truth for greeks and option analytics
- Never compute greeks from Tradier or LLM sources
- Use ORATS ex-earnings IV (orIvXern) for volatility analysis

### LLM Contracts
- Use `backend/app/domain/llm_payloads.py` for all LLM schemas
- Only allow pre-filtered actions for exit decisions
- Include field explanations to avoid raw ORATS names
- Implement fallbacks for LLM failures

## Configuration

The system is configured through environment variables (`.env`) including:
- API keys for ORATS, Tradier, FRED, and LLM provider
- Database settings
- Trading parameters (conviction thresholds, position limits, etc.)
- Scan intervals and market hours

## Frontend Interface

React-based dashboard with:
- Market overview strip showing SPY/QQQ trends
- Left filters panel for symbol, strategy, and conviction filtering
- Center panel with top trade recommendations table
- Right/bottom pane with open positions, logs, and news/sentiment tabs
- Trade detail drawer with charts, metrics, and explanations
- Settings panel for configuration

## Status

This project is currently in the specification phase. All the required documentation is in place, including system specifications, pipeline details, backend architecture, database schema, API specifications, and LLM contracts. The system is designed as a local-only, Dockerized application with all trading logic in the domain layer as specified.