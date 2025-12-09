# Quick Start Guide - macOS

This guide will help you set up and run the ORATS-Tradier Advisor system on macOS.

## Prerequisites

- macOS with Python 3.11+
- Docker Desktop installed and running (for containerized deployment)
- Git installed
- PostgreSQL running (either via Docker or local installation)

## Setup Steps

### 1. Clone & Environment Setup

```bash
# Clone the repository
git clone https://github.com/your-org/orats-tradier-advisor.git
cd orats-tradier-advisor

# Go to the backend directory
cd backend

# Copy the example environment file from the repository root
cd ..
cp .env.example .env

# Edit .env file to add your API keys (from repository root)
nano .env
```

**Required .env file location**: The `.env` file must be located at the repository root (one level above backend/). The settings loader automatically looks for it there.

Fill in the following required API keys:
- `ORATS_API_KEY` - ORATS API key
- `TRADIER_API_KEY` - Tradier API key  
- `FRED_API_KEY` - FRED API key
- `LLM_API_KEY` - LLM provider API key (DeepSeek, OpenAI, etc.)
- `NEWS_API_KEY` - News API key (NewsAPI.org)

### 2. Python Virtual Environment Setup

```bash
# Go back to backend directory
cd backend

# Create and activate virtual environment (Python 3.11)
python3.11 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

### 3. Database Setup

**Option A: Using Docker (Recommended)**

```bash
# From repository root (not backend/)
cd ..

# Start Postgres database (using docker-compose.yml in root)
docker-compose up -d db

# Wait for database to be ready (this may take a moment)
sleep 30

# Run database migrations from backend directory
cd backend
python3 -m alembic upgrade head

# Seed the database
python3 scripts/seed_db.py
```

**Option B: Using Local Postgres**

```bash
# First, make sure PostgreSQL is running locally
brew services start postgresql  # If using Homebrew

# Run database migrations from backend directory
cd backend  # From repo root
python3 -m alembic upgrade head

# Seed the database
python3 scripts/seed_db.py
```

### 4. Running the System

**For development**:

```bash
# From the backend directory with venv activated (after activating .venv/bin/activate)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

**Or with Docker**:

```bash
# From repository root
cd ..

# Start the full system (backend + database)
docker-compose up --build

# Or to run in detached mode
docker-compose up -d --build
```

### 5. Verify the Installation

Once the backend is running, you can test it with curl:

```bash
# Check system status
curl http://localhost:8001/api/v1/control/status

# Get advisor trades (should return empty initially)
curl http://localhost:8001/api/v1/advisor/trades
```

### Running Tests

```bash
cd backend
source .venv/bin/activate
pip install -r requirements.txt
python3 -m pytest tests/test_crud_symbols.py
```

## Commands Summary

### Environment Setup
```bash
# Create and activate environment (Python 3.11)
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

### Database Commands
```bash
# Start database via Docker (from repo root)
cd .. && docker-compose up -d db && cd backend

# Run migrations (with virtual environment activated, from backend directory)
python3 -m alembic upgrade head

# Seed database (with virtual environment activated, from backend directory)
python3 scripts/seed_db.py
```

### Running Services
```bash
# Start backend only (development mode, from backend directory)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001

# Start backend + database via Docker (from repo root)
cd .. && docker-compose up --build
```

## macOS Specific Notes

1. **Python Version**: Make sure you're using Python 3.11+ (required by the project)
2. **Database Connection**: The .env file should be in the project root, not in the backend/ folder
3. **Virtual Environment**: Always activate the virtual environment before running Python commands:
   ```bash
   cd backend && source .venv/bin/activate
   ```
4. **API Keys**: When .env file is properly filled and in the project root, Settings will automatically load API keys regardless of your working directory within the project

## Troubleshooting

### Common Issues

- **"command not found: python3"**: Make sure Python 3.11+ is installed and in your PATH
- **"ValidationError: Field required"**: Check that your .env file is in the project root and contains all required API keys
- **Database connection errors**: Verify PostgreSQL is running and credentials in .env are correct
- **Settings not loading**: Confirm that .env file is in the repository root at `/path/to/repo/.env` not `/path/to/repo/backend/.env`

### Migration Issues

If you encounter issues with alembic migrations:

```bash
# Check the current migration status
python3 -m alembic current

# If there are issues with the migration environment, check that:
# 1. The .env file is at the repository root
# 2. Your virtual environment is activated
# 3. PostgreSQL is reachable at the configured host/port
```
