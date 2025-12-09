from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.db.models import Log


def get_log(db: Session, log_id: int) -> Optional[Log]:
    """Get a log entry by ID"""
    return db.query(Log).filter(Log.id == log_id).first()


def get_logs(db: Session, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get log entries with pagination"""
    return db.query(Log).order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_logs_by_level(db: Session, level: str, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get log entries by level with pagination"""
    return db.query(Log).filter(Log.level == level).order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_logs_by_source(db: Session, source: str, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get log entries by source with pagination"""
    return db.query(Log).filter(Log.source == source).order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_recent_logs(db: Session, hours_back: int = 24) -> List[Log]:
    """Get log entries from the last N hours"""
    from datetime import timedelta
    cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)
    return db.query(Log).filter(Log.created_at >= cutoff_time).order_by(Log.created_at.desc()).all()


def create_log(db: Session, level: str, source: str, message: str, details: Optional[dict] = None) -> Log:
    """Create a new log entry"""
    db_log = Log(
        level=level,
        source=source,
        message=message,
        details=details
    )
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return db_log


def get_error_logs(db: Session, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get error log entries with pagination"""
    return db.query(Log).filter(Log.level == "ERROR").order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_warning_logs(db: Session, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get warning log entries with pagination"""
    return db.query(Log).filter(Log.level == "WARNING").order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_info_logs(db: Session, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get info log entries with pagination"""
    return db.query(Log).filter(Log.level == "INFO").order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_logs_by_source_and_level(db: Session, source: str, level: str, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get log entries by source and level with pagination"""
    return db.query(Log).filter(
        Log.source == source,
        Log.level == level
    ).order_by(Log.created_at.desc()).offset(skip).limit(limit).all()


def get_logs_since_datetime(db: Session, since_datetime: datetime) -> List[Log]:
    """Get log entries since a specific datetime"""
    return db.query(Log).filter(Log.created_at >= since_datetime).order_by(Log.created_at.desc()).all()


def delete_log(db: Session, log_id: int) -> bool:
    """Delete a log entry"""
    db_log = db.query(Log).filter(Log.id == log_id).first()
    if db_log:
        db.delete(db_log)
        db.commit()
        return True
    return False


def delete_logs_older_than_days(db: Session, days: int) -> int:
    """Delete log entries older than N days and return the count of deleted entries"""
    from datetime import timedelta
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    result = db.query(Log).filter(Log.created_at < cutoff_date).delete()
    db.commit()
    return result


def count_logs_by_level(db: Session) -> dict:
    """Count log entries by level"""
    from sqlalchemy import func
    result = db.query(Log.level, func.count(Log.id)).group_by(Log.level).all()
    return {level: count for level, count in result}


def get_logs_containing_text(db: Session, text: str, skip: int = 0, limit: int = 100) -> List[Log]:
    """Get log entries containing specific text in the message"""
    return db.query(Log).filter(Log.message.contains(text)).order_by(Log.created_at.desc()).offset(skip).limit(limit).all()