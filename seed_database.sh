#!/bin/bash
# macOS developer script to seed the database

# Ensure we're in the backend directory
cd "$(dirname "$0")/.."

# Activate the virtual environment
source backend/.venv/bin/activate

# Run the seed script
cd backend
python3 scripts/seed_db.py