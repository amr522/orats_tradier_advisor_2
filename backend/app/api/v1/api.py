from fastapi import APIRouter
from app.api.v1.endpoints import (
    advisor,
    positions,
    settings,
    logs,
    control,
    exports
)


# Create the main API router
api_router = APIRouter()

# Include all the endpoint routers
api_router.include_router(advisor.router, prefix="/advisor", tags=["advisor"])
api_router.include_router(positions.router, prefix="/positions", tags=["positions"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(control.router, prefix="/control", tags=["control"])
api_router.include_router(exports.router, prefix="/exports", tags=["exports"])
