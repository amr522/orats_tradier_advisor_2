from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.db.models import Scan
from app.utils.enums import ScanStatus, MarketSessionTag


def get_scan(db: Session, scan_id: int) -> Optional[Scan]:
    """Get a scan by ID"""
    return db.query(Scan).filter(Scan.id == scan_id).first()


def get_scan_by_id(db: Session, scan_id: int) -> Optional[Scan]:
    """Alias for getting a scan by ID (maintains compatibility with earlier imports)."""
    return get_scan(db, scan_id)


def get_scan_by_started_at(db: Session, started_at: datetime) -> Optional[Scan]:
    """Get a scan by started timestamp"""
    return db.query(Scan).filter(Scan.started_at == started_at).first()


def get_latest_scan(db: Session) -> Optional[Scan]:
    """Get the latest scan"""
    return db.query(Scan).order_by(Scan.started_at.desc()).first()


def get_scans(db: Session, skip: int = 0, limit: int = 100) -> List[Scan]:
    """Get scans with pagination"""
    return db.query(Scan).order_by(Scan.started_at.desc()).offset(skip).limit(limit).all()


def get_scans_by_status(db: Session, status: ScanStatus, skip: int = 0, limit: int = 100) -> List[Scan]:
    """Get scans by status"""
    return db.query(Scan).filter(Scan.status == status.value).order_by(Scan.started_at.desc()).offset(skip).limit(limit).all()


def create_scan(
    db: Session,
    started_at: datetime,
    completed_at: Optional[datetime] = None,
    status: ScanStatus = ScanStatus.SUCCESS,
    market_session_tag: MarketSessionTag = MarketSessionTag.REGULAR,
    notes: Optional[str] = None
) -> Scan:
    """Create a new scan"""
    db_scan = Scan(
        started_at=started_at,
        completed_at=completed_at,
        status=status.value,
        market_session_tag=market_session_tag.value,
        notes=notes
    )
    db.add(db_scan)
    db.commit()
    db.refresh(db_scan)
    return db_scan


def update_scan(
    db: Session,
    scan_id: int,
    completed_at: Optional[datetime] = None,
    status: Optional[ScanStatus] = None,
    market_session_tag: Optional[MarketSessionTag] = None,
    notes: Optional[str] = None
) -> Optional[Scan]:
    """Update a scan"""
    db_scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if db_scan:
        if completed_at is not None:
            db_scan.completed_at = completed_at
        if status is not None:
            db_scan.status = status.value
        if market_session_tag is not None:
            db_scan.market_session_tag = market_session_tag.value
        if notes is not None:
            db_scan.notes = notes

        db.commit()
        db.refresh(db_scan)
    return db_scan


def get_scans_since_datetime(db: Session, since_datetime: datetime) -> List[Scan]:
    """Get scans since a specific datetime"""
    return db.query(Scan).filter(Scan.started_at >= since_datetime).order_by(Scan.started_at.desc()).all()


def get_scans_for_date(db: Session, scan_date: datetime.date) -> List[Scan]:
    """Get scans for a specific date"""
    from sqlalchemy import func
    return db.query(Scan).filter(func.date(Scan.started_at) == scan_date).order_by(Scan.started_at.desc()).all()


def delete_scan(db: Session, scan_id: int) -> bool:
    """Delete a scan"""
    db_scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if db_scan:
        db.delete(db_scan)
        db.commit()
        return True
    return False


def get_successful_scans(db: Session, skip: int = 0, limit: int = 100) -> List[Scan]:
    """Get successful scans only"""
    return db.query(Scan).filter(Scan.status == ScanStatus.SUCCESS.value).order_by(Scan.started_at.desc()).offset(skip).limit(limit).all()


def get_successful_scans_for_date(db: Session, scan_date: datetime.date) -> List[Scan]:
    """Get all successful scans for a specific date"""
    from sqlalchemy import func
    return (
        db.query(Scan)
        .filter(
            Scan.status == ScanStatus.SUCCESS.value,
            func.date(Scan.started_at) == scan_date
        )
        .order_by(Scan.started_at.desc())
        .all()
    )


def get_most_recent_successful_scan(db: Session) -> Optional[Scan]:
    """Get the most recent successful scan"""
    return db.query(Scan).filter(Scan.status == ScanStatus.SUCCESS.value).order_by(Scan.started_at.desc()).first()
