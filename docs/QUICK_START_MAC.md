# Quick Start Guide - macOS

This guide will help you set up and run the ORATS-Tradier Advisor system on macOS.

## Prerequisites

- macOS with Python 3.11+
- Docker Desktop installed and running
- Postgres via Docker running
- python3 is available

## Setup Steps

### 1. Clone & Environment Setup

```bash
# Clone the repository
git clone <your-repo-url>
cd orats-tradier-advisor

# Copy the example environment file
cp .env.example .env

# Edit .env file to add your API keys (minimum required):
# ORATS_API_KEY=your_orats_api_key_here
# TRADIER_API_KEY=your_tradier_api_key_here
# FRED_API_KEY=your_fred_api_key_here
# LLM_API_KEY=your_llm_api_key_here
# NEWS_API_KEY=your_news_api_key_here

# Fill in the required keys in .env
nano .env
```

### 2. Python Environment Setup (using venv)

```bash
# Navigate to the backend directory
cd backend

# Create and activate Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Database Setup

**Start Postgres via Docker** (from project root directory):

```bash
# Go back to the project root
cd ..

# Start database with Docker Compose
docker-compose up -d db

# Wait for database to be ready (this may take a minute)
sleep 30
```

**Run Alembic Migrations** (from backend directory):

```bash
# Go to the backend directory (with virtual environment activated)
cd backend
source .venv/bin/activate

# Run database migrations
python3 -m alembic upgrade head
```

### 4. Seeding Data

**Run the seed script** (from backend directory, with virtual environment activated):

```bash
# Make sure you're in the backend directory with environment activated
cd backend
source .venv/bin/activate

# Run the seed script to create default symbols and settings
python3 scripts/seed_db.py
```

### 5. Running the Backend

**Start the backend service** on port 8001 (from backend directory with virtual environment activated):

```bash
# From the backend directory with venv activated
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

**Or using Docker** (from project root):

```bash
# From the project root directory (not the backend subdirectory)
docker-compose up --build
```

### 6. Verification

Verify the installation works with sample requests. Once backend is running on port 8001:

```bash
# Check system status (from any directory)
curl http://localhost:8001/control/status

# Get advisor trades (or with limit - from any directory) 
curl http://localhost:8001/advisor/trades?limit=3
```

### 7. Common macOS Gotchas

- **Using python3 vs python**: Use `python3` and `pip3` to ensure you're using Python 3 specifically
- **Virtual environment**: Always activate the environment before running Python commands: `source .venv/bin/activate`
- **Docker Compose command**: On newer Docker Desktop installations, you might need to use `docker compose` (with a space) instead of `docker-compose` (with a hyphen):
  ```bash
  # If docker-compose fails, try:
  docker compose up -d db
  docker compose up --build
  ```
- **API keys**: Make sure all required API keys are properly set in your `.env` file before starting the services