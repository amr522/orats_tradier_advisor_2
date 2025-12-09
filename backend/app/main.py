import sys
from pathlib import Path
import os

# Add the project root to the path so environment variables are loaded from the right location
project_root = Path(__file__).parent.parent.parent  # app/ -> backend/ -> project root
sys.path.append(str(project_root))
os.chdir(project_root)

from fastapi import FastAPI
from app.api.v1.api import api_router
from app.core.config import settings, get_settings
from fastapi.middleware.cors import CORSMiddleware
from app.core.scheduler import get_current_scheduler


def create_app() -> FastAPI:
    app = FastAPI(
        title="ORATS-Tradier Advisor",
        description="AI-assisted options trading advisor",
        version="1.0.0"
    )

    # CORS
    origins = [origin.strip() for origin in settings.cors_allow_origins.split(",") if origin.strip()] if getattr(settings, "cors_allow_origins", "*") else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins if origins else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include the API routes
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/")
    def read_root():
        return {"message": "ORATS-Tradier Advisor API - Options Trading Advisor System"}

    @app.get("/health")
    def health_check():
        return {"status": "healthy", "service": "orats-tradier-advisor-api"}

    @app.on_event("startup")
    async def start_scheduler():
        scheduler = get_current_scheduler()
        scheduler.start_all_loops()

    @app.on_event("shutdown")
    async def stop_scheduler():
        scheduler = get_current_scheduler()
        scheduler.stop_all_loops()

    return app


# Create the main application instance
app = create_app()

# Initialize logging after settings are loaded
from app.core.logging_config import setup_logging
setup_logging()


# The API keys are not required for startup, but for actual trading - validation will happen at runtime
