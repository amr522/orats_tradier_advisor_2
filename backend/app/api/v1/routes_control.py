from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.session import get_db
from app.db.models import Scan
from app.db.crud.crud_scans import get_latest_scan

router = APIRouter()


# Pydantic models for API responses (matching the specification)
from pydantic import BaseModel


class ScanStatusResponse(BaseModel):
    id: int
    started_at: datetime
    completed_at: Optional[datetime]
    status: str


class ControlStatusResponse(BaseModel):
    scan_enabled: bool
    panic_mode: bool
    last_scan: Optional[ScanStatusResponse]
    last_sentiment_refresh: Optional[datetime]
    market_open: bool


class ToggleScanRequest(BaseModel):
    scan_enabled: bool


class TogglePanicRequest(BaseModel):
    panic_mode: bool


@router.get("/control/status", response_model=ControlStatusResponse)
async def get_control_status(
    db: Session = Depends(get_db)
):
    """
    Return status of scanning & sentiment loops and panic mode.
    """
    # For the actual implementation, these values would come from the app state
    # For now, using reasonable defaults

    # Get the latest scan
    last_scan_db = get_latest_scan(db)
    last_scan = None
    if last_scan_db:
        last_scan = ScanStatusResponse(
            id=last_scan_db.id,
            started_at=last_scan_db.started_at,
            completed_at=last_scan_db.completed_at,
            status=last_scan_db.status
        )

    # For demo purposes, setting some default values
    # In real implementation, these would be retrieved from application state
    status = ControlStatusResponse(
        scan_enabled=True,  # Default enabled
        panic_mode=False,   # Default not in panic mode
        last_scan=last_scan,
        last_sentiment_refresh=datetime.utcnow(),  # In a real implementation, this would come from state
        market_open=True     # In a real implementation, would check market hours
    )

    return status


@router.post("/control/scan-toggle", response_model=dict)
async def toggle_scan(
    request: ToggleScanRequest,
    db: Session = Depends(get_db)
):
    """
    Temporarily pause/resume the 15-minute scan loop.
    """
    # In a real implementation, this would update state in a service or configuration
    # For now, just returning the requested state
    return {"scan_enabled": request.scan_enabled}


@router.post("/control/panic", response_model=dict)
async def panic_mode(
    request: TogglePanicRequest,
    db: Session = Depends(get_db)
):
    """
    Kill-switch / panic mode.
    """
    # In a real implementation, this would activate/deactivate panic mode in the system
    # For now, just returning the requested state
    return {"panic_mode": request.panic_mode}
