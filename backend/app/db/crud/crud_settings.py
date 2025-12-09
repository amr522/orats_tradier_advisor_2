from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import Setting


def get_setting(db: Session, key: str) -> Optional[Setting]:
    """Get a setting by key"""
    return db.query(Setting).filter(Setting.key == key).first()


def get_setting_value(db: Session, key: str, default: Optional[str] = None) -> Optional[str]:
    """Get the value of a setting by key"""
    setting = db.query(Setting).filter(Setting.key == key).first()
    return setting.value if setting else default


def get_all_settings(db: Session) -> Dict[str, str]:
    """Get all settings as a dictionary"""
    settings = db.query(Setting).all()
    return {setting.key: setting.value for setting in settings}


def create_or_update_setting(db: Session, key: str, value: str, description: Optional[str] = None) -> Setting:
    """Create or update a setting"""
    setting = db.query(Setting).filter(Setting.key == key).first()
    if setting:
        setting.value = value
        setting.description = description
    else:
        setting = Setting(key=key, value=value, description=description)
        db.add(setting)

    db.commit()
    db.refresh(setting)
    return setting


def update_setting(db: Session, key: str, value: str) -> Optional[Setting]:
    """Update a setting value"""
    setting = db.query(Setting).filter(Setting.key == key).first()
    if setting:
        setting.value = value
        db.commit()
        db.refresh(setting)
    return setting


def delete_setting(db: Session, key: str) -> bool:
    """Delete a setting"""
    setting = db.query(Setting).filter(Setting.key == key).first()
    if setting:
        db.delete(setting)
        db.commit()
        return True
    return False


# Convenience functions for specific settings
def get_min_conviction(db: Session) -> float:
    """Get the minimum conviction threshold"""
    value = get_setting_value(db, "min_conviction", "70")
    return float(value) if value else 70.0


def get_max_new_trades_per_day(db: Session) -> int:
    """Get the maximum new trades per day"""
    value = get_setting_value(db, "max_new_trades_per_day", "3")
    return int(value) if value else 3


def get_max_positions_per_symbol(db: Session) -> int:
    """Get the maximum open positions per symbol"""
    value = get_setting_value(db, "max_positions_per_symbol", "2")
    return int(value) if value else 2


def get_max_leveraged_spread_positions(db: Session) -> int:
    """Get the maximum leveraged spread positions"""
    value = get_setting_value(db, "max_leveraged_spread_positions", "2")
    return int(value) if value else 2


def get_dte_long_min(db: Session) -> int:
    """Get the minimum DTE for long options"""
    value = get_setting_value(db, "dte_long_min", "30")
    return int(value) if value else 30


def get_dte_long_max(db: Session) -> int:
    """Get the maximum DTE for long options"""
    value = get_setting_value(db, "dte_long_max", "60")
    return int(value) if value else 60


def get_dte_spread_min(db: Session) -> int:
    """Get the minimum DTE for spreads"""
    value = get_setting_value(db, "dte_spread_min", "30")
    return int(value) if value else 30


def get_dte_spread_max(db: Session) -> int:
    """Get the maximum DTE for spreads"""
    value = get_setting_value(db, "dte_spread_max", "100")
    return int(value) if value else 100


def get_scan_interval_minutes(db: Session) -> int:
    """Get the scan interval in minutes"""
    value = get_setting_value(db, "scan_interval_minutes", "15")
    return int(value) if value else 15


def get_sentiment_refresh_minutes(db: Session) -> int:
    """Get the sentiment refresh interval in minutes"""
    value = get_setting_value(db, "sentiment_refresh_minutes", "60")
    return int(value) if value else 60