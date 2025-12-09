from typing import List, Optional
from datetime import datetime, date
from sqlalchemy.orm import Session
from app.db.models import SentimentSnapshot
from app.utils.enums import ToneTag


def get_sentiment_snapshot(db: Session, snapshot_id: int) -> Optional[SentimentSnapshot]:
    """Get a sentiment snapshot by ID"""
    return db.query(SentimentSnapshot).filter(SentimentSnapshot.id == snapshot_id).first()


def get_sentiment_snapshot_by_symbol_and_time(db: Session, symbol_id: int, as_of_time: datetime) -> Optional[SentimentSnapshot]:
    """Get a sentiment snapshot by symbol and time"""
    return db.query(SentimentSnapshot).filter(
        SentimentSnapshot.symbol_id == symbol_id,
        SentimentSnapshot.as_of_time == as_of_time
    ).first()


def get_latest_sentiment_for_symbol(db: Session, symbol_id: int) -> Optional[SentimentSnapshot]:
    """Get the latest sentiment snapshot for a specific symbol"""
    return db.query(SentimentSnapshot).filter(
        SentimentSnapshot.symbol_id == symbol_id
    ).order_by(SentimentSnapshot.as_of_time.desc()).first()


def get_sentiment_snapshots_for_symbol(db: Session, symbol_id: int, skip: int = 0, limit: int = 100) -> List[SentimentSnapshot]:
    """Get sentiment snapshots for a specific symbol with pagination"""
    return db.query(SentimentSnapshot).filter(
        SentimentSnapshot.symbol_id == symbol_id
    ).order_by(SentimentSnapshot.as_of_time.desc()).offset(skip).limit(limit).all()


def get_sentiment_snapshots(db: Session, skip: int = 0, limit: int = 100) -> List[SentimentSnapshot]:
    """Get sentiment snapshots with pagination"""
    return db.query(SentimentSnapshot).order_by(SentimentSnapshot.as_of_time.desc()).offset(skip).limit(limit).all()


def create_sentiment_snapshot(
    db: Session,
    symbol_id: int,
    as_of_time: datetime,
    sentiment_score: float,
    tone_tag: ToneTag,
    summary_bullets: Optional[List[str]] = None,
    risk_flags: Optional[List[str]] = None,
    source_model: Optional[str] = None,
    raw_request: Optional[dict] = None,
    raw_response: Optional[dict] = None
) -> SentimentSnapshot:
    """Create a new sentiment snapshot"""
    db_sentiment = SentimentSnapshot(
        symbol_id=symbol_id,
        as_of_time=as_of_time,
        sentiment_score=sentiment_score,
        tone_tag=tone_tag.value,
        summary_bullets=summary_bullets,
        risk_flags=risk_flags,
        source_model=source_model,
        raw_request=raw_request,
        raw_response=raw_response
    )
    db.add(db_sentiment)
    db.commit()
    db.refresh(db_sentiment)
    return db_sentiment


def update_sentiment_snapshot(
    db: Session,
    snapshot_id: int,
    sentiment_score: Optional[float] = None,
    tone_tag: Optional[ToneTag] = None,
    summary_bullets: Optional[List[str]] = None,
    risk_flags: Optional[List[str]] = None,
    raw_request: Optional[dict] = None,
    raw_response: Optional[dict] = None
) -> Optional[SentimentSnapshot]:
    """Update a sentiment snapshot"""
    db_sentiment = db.query(SentimentSnapshot).filter(SentimentSnapshot.id == snapshot_id).first()
    if db_sentiment:
        if sentiment_score is not None:
            db_sentiment.sentiment_score = sentiment_score
        if tone_tag is not None:
            db_sentiment.tone_tag = tone_tag.value
        if summary_bullets is not None:
            db_sentiment.summary_bullets = summary_bullets
        if risk_flags is not None:
            db_sentiment.risk_flags = risk_flags
        if raw_request is not None:
            db_sentiment.raw_request = raw_request
        if raw_response is not None:
            db_sentiment.raw_response = raw_response

        db.commit()
        db.refresh(db_sentiment)
    return db_sentiment


def get_sentiment_snapshots_since_date(db: Session, symbol_id: int, since_date: date) -> List[SentimentSnapshot]:
    """Get sentiment snapshots for a symbol since a specific date"""
    return db.query(SentimentSnapshot).filter(
        SentimentSnapshot.symbol_id == symbol_id,
        SentimentSnapshot.as_of_time >= since_date
    ).order_by(SentimentSnapshot.as_of_time.desc()).all()


def get_recent_sentiment_history(db: Session, symbol_id: int, limit: int = 5) -> List[SentimentSnapshot]:
    """Get recent sentiment history for a symbol"""
    return db.query(SentimentSnapshot).filter(
        SentimentSnapshot.symbol_id == symbol_id
    ).order_by(SentimentSnapshot.as_of_time.desc()).limit(limit).all()


def delete_sentiment_snapshot(db: Session, snapshot_id: int) -> bool:
    """Delete a sentiment snapshot"""
    db_sentiment = db.query(SentimentSnapshot).filter(SentimentSnapshot.id == snapshot_id).first()
    if db_sentiment:
        db.delete(db_sentiment)
        db.commit()
        return True
    return False


def get_sentiment_snapshots_for_symbols_on_date(db: Session, symbol_ids: List[int], as_of_date: date) -> List[SentimentSnapshot]:
    """Get sentiment snapshots for multiple symbols on a specific date"""
    from sqlalchemy import and_, func
    # Get the snapshots that are closest to the end of the given date for each symbol
    subquery = db.query(
        SentimentSnapshot.id,
        SentimentSnapshot.symbol_id,
        func.max(SentimentSnapshot.as_of_time).label('latest_time')
    ).filter(
        SentimentSnapshot.symbol_id.in_(symbol_ids),
        func.date(SentimentSnapshot.as_of_time) == as_of_date
    ).group_by(SentimentSnapshot.symbol_id).subquery()

    return db.query(SentimentSnapshot).join(
        subquery,
        and_(
            SentimentSnapshot.symbol_id == subquery.c.symbol_id,
            SentimentSnapshot.as_of_time == subquery.c.latest_time
        )
    ).all()