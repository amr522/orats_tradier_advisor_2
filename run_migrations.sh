#!/bin/bash
# macOS developer script to run migrations

# Ensure we're in the backend directory
cd "$(dirname "$0")/.."

# Activate the virtual environment
source backend/.venv/bin/activate

# Run alembic migrations
cd backend
python3 -m alembic upgrade head