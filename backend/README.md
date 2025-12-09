# ORATS-Tradier Advisor System

## Overview

The ORATS-Tradier Advisor is an AI-assisted options trading advisor that monitors market data from ORATS, Tradier, FRED, and news feeds to suggest high-probability swing trades. This system is designed to run locally and provides advisory recommendations only - it does not place trades automatically.

## Prerequisites

### System Requirements
- Python 3.11
- Docker and Docker Compose (optional, for containerized deployment)
- PostgreSQL (if running locally without Docker)
- At least 4GB RAM for optimal performance

### API Keys Required
- ORATS API Key (for options analytics)
- Tradier API Key (for live quotes)
- FRED API Key (for macro data)
- LLM Provider API Key (e.g. DeepSeek, OpenAI, etc.)
- News API Key (for sentiment analysis)

## Installation

### Option 1: Using Docker (Recommended)

1. Clone the repository:
```bash
git clone https://github.com/your-org/orats-tradier-advisor.git
cd orats-tradier-advisor/backend
```

2. Copy the example environment file:
```bash
cp .env.example .env
```

3. Update the `.env` file with your API keys:
```bash
nano .env
```

4. Build and start the services:
```bash
docker-compose up --build
```

The application will be available at `http://localhost:8001`

### Option 2: Local Installation (Python 3.11)

1. Clone the repository:
```bash
git clone https://github.com/your-org/orats-tradier-advisor.git
cd orats-tradier-advisor/backend
```

2. Create a virtual environment:
```bash
python3.11 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

4. Set up environment variables:
Copy and update the example environment file:
```bash
cp .env.example .env
```

Update `.env` with your API keys and database configuration.

5. Start the application:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

## Configuration

### Environment Variables

The system is configured through the `.env` file. Key variables include:

- `ORATS_API_KEY`: ORATS API key for options analytics
- `TRADIER_API_KEY`: Tradier API key for live quotes
- `FRED_API_KEY`: FRED API key for macro data
- `LLM_API_KEY`: LLM provider API key
- `NEWS_API_KEY`: News API key for sentiment
- `POSTGRES_*`: PostgreSQL connection settings
- `SCAN_INTERVAL_MINUTES`: Interval for market scans (default: 15)
- `SENTIMENT_REFRESH_MINUTES`: Interval for sentiment refresh (default: 60)

### Trading Parameters

Adjustable trading parameters in the settings:

- `MIN_CONVICTION`: Minimum conviction score for trade recommendations (default: 70)
- `MAX_NEW_TRADES_PER_DAY`: Maximum new trades per day (default: 3)
- `MAX_POSITIONS_PER_SYMBOL`: Maximum positions per symbol (default: 2)
- `MAX_LEVERAGED_SPREAD_POSITIONS`: Maximum leveraged ETF spread positions (default: 2)

## Usage

### API Endpoints

The system exposes the following API endpoints:

#### Advisor Endpoints
- `GET /api/v1/advisor/trades`: Get current top trade recommendations
- `GET /api/v1/advisor/trades/{scan_id}`: Get recommendations for a specific scan
  - Responses include `data_freshness` (`live|stale_after_close|weekend_stale`) and `data_timestamp` to indicate staleness when scanned outside market hours.

#### Positions Endpoints
- `GET /api/v1/positions/open`: Get open positions
- `POST /api/v1/positions/execute`: Mark recommendation as executed
- `POST /api/v1/positions/update`: Update position status/notes

#### Settings Endpoints
- `GET /api/v1/settings`: Get current settings
- `POST /api/v1/settings`: Update settings
- `GET /api/v1/settings/symbols`: Get symbol universe
- `POST /api/v1/settings/symbols`: Add/update symbol in universe

#### Logs Endpoints
- `GET /api/v1/logs/recent`: Get recent logs for UI
- `GET /api/v1/logs/llm`: Get LLM call history (optional)

#### Control Endpoints
- `GET /api/v1/control/status`: Get scan/panic status
- `POST /api/v1/control/scan-toggle`: Pause/resume scan loop
- `POST /api/v1/control/panic`: Activate/deactivate panic mode

### Endpoint quick reference

```bash
# Control and health
curl http://127.0.0.1:8001/api/v1/control/status
curl http://127.0.0.1:8001/api/v1/control/health

# Advisor and positions
curl "http://127.0.0.1:8001/api/v1/advisor/trades"
curl "http://127.0.0.1:8001/api/v1/positions/open"

# Settings and symbols
curl http://127.0.0.1:8001/api/v1/settings
curl http://127.0.0.1:8001/api/v1/settings/symbols

# Logs and exports
curl http://127.0.0.1:8001/api/v1/logs/recent
curl "http://127.0.0.1:8001/api/v1/exports/recommendations/today?format=json"
```

### System Behavior

#### Market Scanning
- The system performs market scans every 15 minutes during US market hours
- Each scan evaluates the configured symbol universe based on ORATS data, volatility, trend, earnings, and liquidity
- Top 3-5 recommendations are generated based on conviction score

#### Sentiment Analysis
- News sentiment is refreshed hourly during market hours
- Additional sentiment refreshes occur at market open and after major macro events
- Sentiment scores influence conviction calculations

#### Exit Management
- The system monitors open positions for exit signals
- Exit decisions are made using LLMs within allowed action constraints
- Hard rules are enforced (e.g. 7 DTE loss rule)

### Risk Management

The system implements several risk management features:

- **Quant-first**: Sentiment cannot push conviction above 70 if advisor component is below 60
- **Conflict handling**: When ORATS is strong but sentiment is negative, conviction is capped
- **Leveraged ETF restrictions**: Higher thresholds and position limits
- **7 DTE loss rule**: Positions within 7 days to expiry and in loss trigger immediate exit
- **Position caps**: Limits on new trades per day and positions per symbol
- **Panic mode**: Emergency kill-switch to stop all scanning and alerts

## Development

### Running Tests

```bash
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
python3 -m pytest tests/test_crud_symbols.py
# or run the full suite:
pytest tests/ -v
```

### Checking your API keys

```bash
# CLI check
python3 scripts/check_external_apis.py

# HTTP check
curl http://127.0.0.1:8001/api/v1/control/health
```

- Health checks are per-provider and always return HTTP 200; each entry reports `ok/latency_ms/error` without blocking others. DeepSeek uses `https://api.deepseek.com` by default and prefers `DEEPSEEK_API_KEY` when `LLM_PROVIDER=deepseek`.

### Code Structure

```
backend/
  app/
    api/                 # API routes (v1 endpoints)
    core/                # Core infrastructure (config, scheduler, etc.)
    data/                # External API clients (ORATS, Tradier, etc.)
    db/                  # Database models and CRUD operations
    domain/              # Business logic (advisor, exits, features, etc.)
    utils/               # Utilities (enums, typing, etc.)
  tests/                 # Test suite
  requirements.txt       # Dependencies
  Dockerfile             # Docker configuration
  docker-compose.yml     # Docker Compose configuration
```

### Architecture Notes

- All trading logic must reside in the `domain/` layer
- The `data/` layer handles external API interactions
- The `api/` layer should be thin and only call domain services
- Database models are defined in `db/models.py`
- Configuration is managed in `core/config.py`

## Troubleshooting

### Common Issues

1. **API Key Issues**: Ensure all required API keys are properly configured in the environment
2. **Database Connection**: Verify PostgreSQL is running and connection details are correct
3. **Market Hours**: Scans only run during US market hours by default
4. **LLM Timeout**: Increase timeout values in LLM client configuration if experiencing timeouts

### Logs

Check the logs for errors and system status:

- If using Docker: `docker-compose logs -f`
- If running locally: Check the console output or configured log file

## Security

- The system is designed to run locally only
- No order execution functionality is implemented
- API keys are loaded from environment variables only
- All sensitive data should be kept private and secure

## Support

For support, please check the documentation and issue tracker on the GitHub repository.
