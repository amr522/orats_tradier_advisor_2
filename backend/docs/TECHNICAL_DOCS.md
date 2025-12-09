# ORATS-Tradier Advisor - Complete Documentation

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Installation](#installation)
4. [Configuration](#configuration)
5. [API Documentation](#api-documentation)
6. [Development](#development)
7. [Maintenance](#maintenance)
8. [Troubleshooting](#troubleshooting)

## Overview

The ORATS-Tradier Advisor is an AI-assisted options trading advisor that scans ORATS, Tradier, macro, and news/sentiment data to suggest high-probability swing trades (long options and credit spreads) on a small universe of highly liquid underlyings. It runs locally and provides advisory recommendations only - no auto-execution.

### Key Features
- Monitors SPY, QQQ, TQQQ, SQQQ, SPXL and configurable stocks
- Leverages ORATS for option analytics and Tradier for live quotes
- Uses LLMs for sentiment analysis, exit decisions, and trade explanations
- Implements risk management with quant-first approach
- Runs market scans every 15 minutes during market hours

## Architecture

### Tech Stack
- **Backend**: Python 3.11, FastAPI
- **Database**: PostgreSQL
- **Frontend**: React + TypeScript (separate implementation)
- **APIs**: ORATS, Tradier, FRED, NewsAPI, LLM provider

### Core Components

#### Domain Layer (app/domain/)
All trading logic resides here:
- `advisor.py`: Entry logic and candidate generation
- `exits.py`: Exit decision logic
- `features_orats.py`: Feature processing from ORATS data
- `features_ta.py`: Technical analysis computations
- `llm_payloads.py`: LLM request/response schemas
- `llm_mappers.py`: Mapping between domain and LLM contexts
- `services/`: Business logic orchestrators

#### Data Layer (app/data/)
External API clients:
- `orats_client.py`: ORATS data access
- `tradier_client.py`: Tradier for quotes
- `fred_client.py`: FRED for macro data
- `news_client.py`: News/sentiment gathering
- `llm_client.py`: LLM interactions

#### Database Layer (app/db/)
SQLAlchemy models and operations:
- `models.py`: Database schema definitions
- `crud/`: Create, Read, Update, Delete operations
- `base.py`: SQLAlchemy base and session management

#### API Layer (app/api/v1/)
Route endpoints (thin wrappers around domain services):
- `/advisor/*`: Trade recommendations
- `/positions/*`: Position management
- `/settings/*`: Configuration
- `/logs/*`: System logs
- `/control/*`: System controls

## Installation

### Prerequisites
- Python 3.11
- PostgreSQL (either local or Docker)
- API keys for all required services

### Setup

#### Step 1: Clone Repository
```bash
git clone https://github.com/your-org/orats-tradier-advisor.git
cd orats-tradier-advisor/backend
```

#### Step 2: Set Up Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### Step 3: Configure Environment Variables
```bash
cp .env.example .env
# Edit .env with your actual API keys
nano .env
```

Required API keys:
- ORATS_API_KEY
- TRADIER_API_KEY 
- FRED_API_KEY
- LLM_API_KEY
- NEWS_API_KEY

#### Step 4: Run Migrations
```bash
# If using Alembic for database migrations:
alembic upgrade head
```

#### Step 5: Start Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

### Docker Setup

Alternatively, use Docker for easier setup:

```bash
# Build and run with Docker
docker-compose up --build
```

## Configuration

### Settings

The system uses multiple configuration levels:

1. **Environment Variables**: Core settings in `.env`
2. **Database Settings**: Runtime-modifiable settings in settings table
3. **Symbol Universe**: Configurable list of symbols to monitor

#### Key Settings
- `MIN_CONVICTION`: Minimum conviction for trade recommendations (default: 70)
- `MAX_NEW_TRADES_PER_DAY`: Daily limit on new trades (default: 3)
- `MAX_POSITIONS_PER_SYMBOL`: Max positions per symbol (default: 2)
- `SCAN_INTERVAL_MINUTES`: Market scan interval (default: 15)
- `SENTIMENT_REFRESH_MINUTES`: Sentiment refresh interval (default: 60)

### Symbol Universe

By default, the system monitors:
- SPY, QQQ
- TQQQ, SQQQ, SPXL (credit spreads only)
- Configurable liquid stocks

To add/remove symbols, use the `/api/v1/settings/symbols` endpoints.

## API Documentation

The primary API routes follow the v1 specification:

### Advisor Routes
```
GET /api/v1/advisor/trades
  Query Parameters:
  - symbol: Filter by ticker (optional)
  - min_conviction: Override minimum conviction (optional) 
  - limit: Max number of trades (1-20, default 5)
  
  Response:
  {
    "scan": {
      "id": 123,
      "started_at": "2025-01-02T14:30:00Z",
      "completed_at": "2025-01-02T14:30:02Z", 
      "status": "SUCCESS",
      "market_session_tag": "REGULAR",
      "notes": "string"
    },
    "trades": [...]
  }
```

### Positions Routes
```
GET /api/v1/positions/open
  Query Parameters:
  - symbol: Filter by ticker (optional)
  - include_closed: Include closed positions (default: false)

POST /api/v1/positions/execute
  Body:
  {
    "recommendation_id": 123,
    "quantity": 1,
    "execution_price": 1.25,
    "execution_time": "2025-01-02T15:10:00Z"  # Optional
  }
```

### Settings Routes
```
GET /api/v1/settings
  Response: All current settings

POST /api/v1/settings
  Body: Settings to update (partial updates allowed)
```

### Control Routes
```
GET /api/v1/control/status
  Response: System operational status

POST /api/v1/control/scan-toggle
  Body: {"scan_enabled": true/false}

POST /api/v1/control/panic
  Body: {"panic_mode": true/false}
```

## Development

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test files
pytest tests/test_advisor.py -v
pytest tests/test_exits.py -v
```

### Code Standards
- Use type hints throughout (Python 3.11+)
- Follow domain-driven design - all trading logic in domain layer
- Use Pydantic for data validation
- Use SQLAlchemy for database operations
- Write unit tests for business logic, integration tests for external dependencies

### Architecture Principles
1. **Domain Logic Separation**: All trading logic must be in `app/domain/`
2. **No Raw Names**: LLMs never see raw ORATS field names
3. **Quant-First**: Sentiment cannot override weak quant signals
4. **No Auto-Execution**: Advisory system only
5. **Defensive Defaults**: Sensible defaults if external services fail

### Adding New Features

1. **Domain First**: Add business logic to appropriate domain module
2. **Model Updates**: Update database models if needed
3. **API Wrappers**: Create thin API endpoints that call domain services
4. **Testing**: Add unit and integration tests
5. **Documentation**: Update API docs and system documentation

## Maintenance

### Daily Operations
- Monitor logs for API key errors or LLM failures
- Check that scans are running during market hours
- Verify sentiment data is updating regularly
- Review positions for any manual interventions needed

### Weekly Tasks
- Review trading performance vs recommendations
- Update symbol universe if needed
- Check for API key renewals
- Review and update settings based on market conditions

### Monthly Tasks
- Clean up old log entries if using file-based logging
- Update dependencies if needed
- Review and adjust trading parameters
- Check for any new market hours or holiday changes

## Troubleshooting

### Common Issues

#### API Key Issues
- Verify all required API keys are in environment variables
- Check for trailing spaces in .env file
- Ensure API keys have appropriate permissions

#### Database Issues
- Verify PostgreSQL is running
- Check connection credentials in .env
- Run migrations: `alembic upgrade head`

#### LLM Issues
- Verify LLM API key is valid
- Check rate limits with provider
- Ensure the right model names are configured

#### Scan Issues
- Verify market hours settings
- Check that ORATS and Tradier APIs are responding
- Review logs for specific error details

#### Docker Issues
- Ensure Docker has sufficient resources allocated
- Check that ports are not in use by other applications
- Review Docker logs: `docker-compose logs -f`

### Performance Tips

- Monitor memory usage as the system processes many symbols
- Use SSD storage for database to improve scan performance
- Ensure stable internet connection for external API calls
- Monitor LLM token usage and costs

### Error Resolution

Most errors are logged with detailed context. For API errors, check:
1. Network connectivity to external services
2. Validity and permissions of API keys
3. Correctness of request parameters

For business logic errors:
1. Check that all required data is available
2. Verify trading rules are followed
3. Ensure proper risk management checks pass

## Security

### Local-Only Design
- System intended for local operation only
- No cloud deployment features
- No order execution functionality

### API Key Security
- Store API keys in environment variables only
- Never commit .env file to version control
- Use strong, unique keys for each service
- Monitor API usage and set spending limits where available

### Data Security
- All trading data stored locally
- Personal trading decisions not sent to external services
- Local-only LLM deployment recommended when possible

## Support

For additional support:
- Check the GitHub issues page
- Review the logs for detailed error information
- Verify all prerequisites and configuration steps

---

For any additional queries, please reach out to your development team.
