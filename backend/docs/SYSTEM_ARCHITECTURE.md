# ORATS-Tradier Advisor - System Architecture & Implementation Guide

## Overview

The ORATS-Tradier Advisor is a sophisticated AI-assisted options trading advisor system that integrates multiple data sources to provide high-probability trade recommendations. The system is designed to run locally, ensuring all trading data and decisions remain private to the user.

## Architecture Summary

The system follows a Domain-Driven Design architecture with strict separation of concerns:

```
app/
├── api/                 # FastAPI endpoints (thin wrappers)
├── core/               # Infrastructure (config, scheduler, etc.)
├── data/               # External API clients (ORATS, Tradier, etc.)
├── db/                 # SQLAlchemy models and CRUD operations  
├── domain/             # Core business logic (advisor, exits, features)
└── utils/              # Common utilities (enums, typing, etc.)
```

## Component Specifications

### Domain Layer
Located in `app/domain/`, contains all business logic:

- `features_structs.py`: Dataclasses for feature representations
- `features_orats.py`: Processing of ORATS analytics
- `features_ta.py`: Technical analysis computations
- `advisor.py`: Entry logic and trade candidate generation
- `exits.py`: Exit decision algorithms
- `llm_payloads.py`: Request/response schemas for LLM calls
- `llm_mappers.py`: Mapping between internal and LLM representations
- `services/`: Orchestration of domain logic

### Data Layer
Located in `app/data/`, handles external API interactions:

- `orats_client.py`: ORATS data access (primary source for greeks, IV/HV, skew, etc.)
- `tradier_client.py`: Tradier for live underlying/option quotes
- `fred_client.py`: FRED for daily macro snapshot
- `news_client.py`: News and sentiment collection
- `llm_client.py`: LLM interactions for sentiment/exit decisions

### Database Layer
Located in `app/db/`, manages persistence:

- `models.py`: SQLAlchemy ORM models
- `crud/`: Database operations (create, read, update, delete)
- `base.py`: Base definitions and session management

### API Layer
Located in `app/api/v1/`, provides REST interface:

- `endpoints/`: Individual route handlers
- `api.py`: Router composition

## Core Business Logic

### Advisor Logic
The advisor module implements the following process every 15 minutes:

1. **Feature Building**: Combines ORATS + TA + Macro to create feature bundles
2. **Direction Determination**: Uses trend, sentiment, and macro to determine direction
3. **Instrument Selection**: Chooses strategy based on vol regime and symbol type
4. **Candidate Generation**: Creates specific trade ideas with structure
5. **Scoring**: Calculates advisor_component (ORATS/TA only) and conviction (with sentiment/macro)
6. **Selection**: Applies filters and constraints to select best ideas

### Exit Logic
The exit module continuously monitors positions:

1. **Feature Refresh**: Updates ORATS, sentiment, macro for open positions
2. **Hard Rules**: Applies time-based and loss-based triggers (e.g. 7 DTE loss rule)
3. **Risk Assessment**: Evaluates earnings, macro shifts, volatility changes
4. **LLM Decision**: Requests exit decision within allowed action space
5. **Fallback**: Uses rule-based decisions if LLM fails

### Conviction Scoring
The system implements strict quant-first methodology:

- Base calculation: `0.6 * advisor_component + 0.3 * sentiment + 0.1 * macro`
- **Quant-first rule**: If `advisor_component < 60`, `conviction` capped at 69.9
- **Conflict rule**: If `advisor_component ≥ 82` AND `sentiment ≤ 30`, use heavier quant weight and cap at 82.0

## Risk Management

### Position Limits
- Max 3 new trades per day
- Max 2 positions per symbol
- Max 2 leveraged ETF spread positions total

### Hard Rules
- 7 DTE loss rule: Exit positions with DTE ≤ 7 that are in loss
- No long naked options on leveraged ETFs
- Stricter requirements for leveraged ETF spreads

### Sentiment Integration
- Sentiment cannot override weak quant signals
- Conflict detection when ORATS and sentiment disagree
- Different handling for indices/ETFs vs single stocks

## API Specifications

### Advisor Routes
```
GET /api/v1/advisor/trades
- Returns top trade recommendations from most recent successful scan
- Query params: symbol, min_conviction, limit
```

### Positions Routes
```
GET /api/v1/positions/open
- Returns all open positions
- Query params: symbol, include_closed

POST /api/v1/positions/execute
- Marks a recommendation as executed
- Body: {recommendation_id, quantity, execution_price, execution_time?}
```

### Settings Routes
```
GET /api/v1/settings
- Returns current settings values

POST /api/v1/settings  
- Updates settings (partial updates allowed)

GET /api/v1/settings/symbols
- Returns current symbol universe

POST /api/v1/settings/symbols
- Adds/updates a symbol in the universe
```

### Control Routes
```
GET /api/v1/control/status
- Returns scan/panic status

POST /api/v1/control/scan-toggle
- Pauses/resumes 15-minute scan loop

POST /api/v1/control/panic
- Activates/deactivates panic mode (kill-switch)
```

## Configuration

All settings are configurable via environment variables (`.env`) or database settings table:

### Required API Keys
- ORATS_API_KEY
- TRADIER_API_KEY  
- FRED_API_KEY
- LLM_API_KEY
- NEWS_API_KEY

### Runtime Settings
- min_conviction (default: 70)
- max_new_trades_per_day (default: 3)
- max_positions_per_symbol (default: 2)
- scan_interval_minutes (default: 15)

## Data Flow

### Entry Pipeline
1. `Scheduler` triggers 15-min scan during market hours
2. `ORATSClient` fetches Cores, Summaries/Monies, Strikes for each symbol
3. `TAProcessor` calculates technical indicators
4. `FeatureBuilder` creates SymbolFeatureBundle from ORATS+TA+Macro
5. `AdvisorService` generates candidates with conviction scores
6. `DB` persists Scan and Recommendations
7. `API` serves to frontend

### Exit Pipeline  
1. `Scheduler` monitors positions every 15-min
2. `FeatureBuilder` updates position features
3. `ExitService` checks hard rules and computes risk flags
4. `LLM` recommends exit action within allowed set
5. `Position` updated with recommendation
6. `UI` displays exit signals

### Sentiment Pipeline
1. `Scheduler` triggers hourly during market hours plus at open/after events
2. `NewsClient` gathers headlines for each symbol
3. `LLM` analyzes sentiment and scores (0-100)
4. `DB` stores sentiment snapshots
5. `Advisor/Exit` services access for conviction calculations

## Implementation Notes

### Code Structure Constraints
- All trading logic must be in `app/domain/` (no logic in API or data layers)
- LLMs are assistants, not calculators (no price/greek computation by LLMs)
- ORATS is single source of truth for greeks and analytics (not Tradier)
- No order routing or auto-execution (advisory only)

### Error Handling  
- Fallback to rule-based decisions if LLM fails
- Graceful degradation if external APIs are unavailable
- Comprehensive logging for troubleshooting
- Panic mode for emergency stop

### Performance Considerations
- Async HTTP clients for concurrent API calls
- Caching of expensive computations
- Database indexing for scan/recommendation lookups
- Efficient data structures for real-time processing

## Security & Privacy

### Local-Only Operation
- System designed to run only on local machines
- No data transmitted to external systems beyond API calls
- No auto-execution functionality (advisory only)

### API Key Management
- Keys stored in environment variables only
- No hardcoded credentials  
- Session-based authentication not needed (local service)

## Deployment

### Local Setup
```bash
# With Docker
docker-compose up --build

# Or directly with Python
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

### System Requirements
- Python 3.11
- PostgreSQL (or Docker to run database container)
- At least 4GB RAM
- Stable internet for API calls

## Maintenance

### Daily Operations
- Monitor scan logs for completion
- Check LLM API usage and rate limits
- Review position alerts from exit decisions

### Performance Tuning
- Adjust scan intervals based on system resources
- Optimize database queries with proper indexing
- Monitor API call volume and costs

## Testing

### Test Coverage
- Unit tests for domain logic
- Integration tests for API endpoints  
- End-to-end tests for critical workflows
- Mock services for external API dependencies

### Test Commands
```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html
```

## Troubleshooting

### Common Issues
1. **API Key Errors**: Verify all keys are set correctly in .env
2. **Database Connection**: Check PostgreSQL is running and credentials are correct
3. **LLM Connection**: Verify LLM API key and endpoint are accessible
4. **ORATS Data**: Ensure ORATS subscription includes required datasets

### Logging
- System logs available via `/api/v1/logs/recent`
- Detailed error logs in configured log file
- LLM call logs available if llm_calls table is used

## Future Enhancements

### Potential Extensions
- Additional data sources (alternative data, sentiment)
- Advanced ML models for feature processing
- Enhanced risk management algorithms
- Portfolio-level position management
- Backtesting framework integration

This architecture ensures a robust, secure, and maintainable system for AI-assisted options trading with full local control of all data and decisions.
