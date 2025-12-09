from typing import List, Optional
from datetime import date
from sqlalchemy.orm import Session
from app.db.models import MacroSnapshot


def get_macro_snapshot(db: Session, snapshot_id: int) -> Optional[MacroSnapshot]:
    """Get a macro snapshot by ID"""
    return db.query(MacroSnapshot).filter(MacroSnapshot.id == snapshot_id).first()


def get_macro_snapshot_by_date(db: Session, as_of_date: date) -> Optional[MacroSnapshot]:
    """Get a macro snapshot by date"""
    return db.query(MacroSnapshot).filter(MacroSnapshot.as_of_date == as_of_date).first()


def get_latest_macro_snapshot(db: Session) -> Optional[MacroSnapshot]:
    """Get the latest macro snapshot"""
    return db.query(MacroSnapshot).order_by(MacroSnapshot.as_of_date.desc()).first()


def get_macro_snapshots(db: Session, skip: int = 0, limit: int = 100) -> List[MacroSnapshot]:
    """Get macro snapshots with pagination"""
    return db.query(MacroSnapshot).order_by(MacroSnapshot.as_of_date.desc()).offset(skip).limit(limit).all()


def create_macro_snapshot(
    db: Session,
    as_of_date: date,
    risk_on_off_score: float,
    rates_trend_tag: str,
    curve_tag: str,
    raw_payload: Optional[dict] = None
) -> MacroSnapshot:
    """Create a new macro snapshot"""
    db_macro = MacroSnapshot(
        as_of_date=as_of_date,
        risk_on_off_score=risk_on_off_score,
        rates_trend_tag=rates_trend_tag,
        curve_tag=curve_tag,
        raw_payload=raw_payload
    )
    db.add(db_macro)
    db.commit()
    db.refresh(db_macro)
    return db_macro


def update_macro_snapshot(
    db: Session,
    snapshot_id: int,
    risk_on_off_score: Optional[float] = None,
    rates_trend_tag: Optional[str] = None,
    curve_tag: Optional[str] = None,
    raw_payload: Optional[dict] = None
) -> Optional[MacroSnapshot]:
    """Update a macro snapshot"""
    db_macro = db.query(MacroSnapshot).filter(MacroSnapshot.id == snapshot_id).first()
    if db_macro:
        if risk_on_off_score is not None:
            db_macro.risk_on_off_score = risk_on_off_score
        if rates_trend_tag is not None:
            db_macro.rates_trend_tag = rates_trend_tag
        if curve_tag is not None:
            db_macro.curve_tag = curve_tag
        if raw_payload is not None:
            db_macro.raw_payload = raw_payload

        db.commit()
        db.refresh(db_macro)
    return db_macro


def get_macro_snapshots_since_date(db: Session, since_date: date) -> List[MacroSnapshot]:
    """Get macro snapshots since a specific date"""
    return db.query(MacroSnapshot).filter(MacroSnapshot.as_of_date >= since_date).order_by(MacroSnapshot.as_of_date.desc()).all()


def delete_macro_snapshot(db: Session, snapshot_id: int) -> bool:
    """Delete a macro snapshot"""
    db_macro = db.query(MacroSnapshot).filter(MacroSnapshot.id == snapshot_id).first()
    if db_macro:
        db.delete(db_macro)
        db.commit()
        return True
    return False