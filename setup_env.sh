#!/usr/bin/env bash
# macOS setup script for ORATS-Tradier Advisor

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Setting up ORATS-Tradier Advisor${NC}"

# Check if in the correct directory
if [ ! -f "docker-compose.yml" ]; then
    echo -e "${RED}Error: docker-compose.yml not found. Please run this script from the project root.${NC}"
    exit 1
fi

# Go to backend directory
cd backend

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    python3 -m venv .venv
    if [ $? -ne 0 ]; then
        echo -e "${RED}Error: python3 is required but not found. Please install Python 3.11+${NC}"
        exit 1
    fi
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"
pip install --upgrade pip
pip install -r requirements.txt

if [ $? -eq 0 ]; then
    echo -e "${GREEN}Virtual environment and dependencies set up successfully!${NC}"
else
    echo -e "${RED}Error installing dependencies.${NC}"
    exit 1
fi

# Deactivate virtual environment
deactivate

echo -e "${GREEN}Setup completed!${NC}"
echo -e "To activate the environment: ${YELLOW}source backend/.venv/bin/activate${NC}"