from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.session import get_db
from app.db.models import Scan
from app.db.crud.crud_scans import get_latest_scan
from app.core.scheduler import toggle_scanning, activate_panic_mode, deactivate_panic_mode
from app.core.market_hours import is_market_open
from app.core.health_checks import run_external_health_checks


router = APIRouter()


@router.get("/status")
async def get_control_status(
    db: Session = Depends(get_db)
):
    """
    Return status of scanning & sentiment loops and panic mode.
    """
    from app.core.scheduler import get_current_scheduler
    
    scheduler = get_current_scheduler()
    status = scheduler.get_schedule_status()
    
    # Get the latest scan from DB
    latest_scan = get_latest_scan(db)
    last_scan_info = None
    if latest_scan:
        last_scan_info = {
            "id": latest_scan.id,
            "started_at": latest_scan.started_at.isoformat() if latest_scan.started_at else None,
            "completed_at": latest_scan.completed_at.isoformat() if latest_scan.completed_at else None,
            "status": latest_scan.status,
            "market_session_tag": latest_scan.market_session_tag,
            "notes": latest_scan.notes
        }
    
    return {
        "scan_enabled": status.get("scan_enabled", True),
        "panic_mode": status.get("panic_mode", False),
        "last_scan": last_scan_info,
        "last_sentiment_refresh": status.get("last_sentiment_refresh", datetime.utcnow().isoformat()),
        "market_open": is_market_open()
    }


@router.post("/scan-toggle")
async def toggle_scan_endpoint(
    scan_enabled: bool,
    db: Session = Depends(get_db)
):
    """
    Temporarily pause/resume the 15-minute scan loop.
    """
    from app.core.scheduler import get_current_scheduler
    
    scheduler = get_current_scheduler()
    if scan_enabled:
        scheduler.enable_scanning()
    else:
        scheduler.disable_scanning()
    
    return {"scan_enabled": scan_enabled}


@router.post("/panic")
async def panic_mode_endpoint(
    panic_mode: bool,
    db: Session = Depends(get_db)
):
    """
    Activate/deactivate panic mode (kill-switch).
    """
    from app.core.scheduler import get_current_scheduler
    
    scheduler = get_current_scheduler()
    if panic_mode:
        scheduler.activate_panic_mode()
    else:
        scheduler.deactivate_panic_mode()

    return {"panic_mode": panic_mode}


@router.get("/health")
async def get_external_health():
    """
    Lightweight health checks for external providers.
    """
    return await run_external_health_checks()
