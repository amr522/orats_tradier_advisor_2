# Frontend (React) Dashboard

## Prerequisites
- Node.js >= 18

## Setup
```bash
cd frontend
npm install
```

## Running alongside the backend
```bash
# Backend (terminal 1)
cd backend
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001

# Frontend (terminal 2)
cd frontend
npm run start
```

Default dev URL: http://127.0.0.1:3000

Configure API base URL via environment variable:
```
REACT_APP_API_BASE_URL=http://127.0.0.1:8001/api/v1
```

## Key API helpers (src/api/api.ts)
- `getControlStatus()` -> `/api/v1/control/status`
- `getHealth()` -> `/api/v1/control/health`
- `getAdvisorTrades(params)` -> `/api/v1/advisor/trades`
- `getAdvisorDebug(params)` -> `/api/v1/advisor/debug`
- `getRecentLogs(params)` -> `/api/v1/logs/recent`
- `getOpenPositions(params)` -> `/api/v1/positions/open`
- `getSettings()/updateSettings()` -> `/api/v1/settings`
- `getSymbols()` -> `/api/v1/settings/symbols`
- Advisor responses include `data_freshness` (`live|stale_after_close|weekend_stale`) and `data_timestamp` so the dashboard can show when results are outside market hours.
