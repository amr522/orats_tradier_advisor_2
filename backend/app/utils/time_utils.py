from datetime import datetime, timedelta, date, time
from typing import Union, Optional
import pytz
from app.core.market_hours import is_market_open


def get_market_time(timezone_str: str = "US/Eastern") -> datetime:
    """
    Get the current market time in the specified timezone
    """
    tz = pytz.timezone(timezone_str)
    return datetime.now(tz)


def utc_to_eastern(utc_dt: datetime) -> datetime:
    """
    Convert UTC datetime to US Eastern time
    """
    utc_tz = pytz.UTC
    eastern_tz = pytz.timezone('US/Eastern')

    if utc_dt.tzinfo is None:
        utc_dt = utc_tz.localize(utc_dt)

    return utc_dt.astimezone(eastern_tz)


def eastern_to_utc(eastern_dt: datetime) -> datetime:
    """
    Convert US Eastern datetime to UTC
    """
    eastern_tz = pytz.timezone('US/Eastern')
    utc_tz = pytz.UTC

    if eastern_dt.tzinfo is None:
        eastern_dt = eastern_tz.localize(eastern_dt)

    return eastern_dt.astimezone(utc_tz)


def is_market_open_at_time(dt: Union[datetime, str], timezone_str: str = "US/Eastern") -> bool:
    """
    Check if the market is open at a specific time
    """
    if isinstance(dt, str):
        # Parse the string datetime assuming it's in ISO format
        dt = datetime.fromisoformat(dt.replace('Z', '+00:00'))

    return is_market_open(dt, timezone_str)


def get_trading_days(start_date: date, end_date: date) -> list[date]:
    """
    Get all trading days between start and end date (inclusive)
    """
    import holidays
    trading_days = []

    us_holidays = holidays.US()
    current_date = start_date

    while current_date <= end_date:
        # Check if it's a weekday and not a holiday
        if current_date.weekday() < 5 and current_date not in us_holidays:
            trading_days.append(current_date)
        current_date += timedelta(days=1)

    return trading_days


def get_business_days_count(start_date: date, end_date: date) -> int:
    """
    Count the number of business days (trading days) between two dates
    """
    trading_days = get_trading_days(start_date, end_date)
    return len(trading_days)


def add_trading_days(start_date: date, days: int) -> date:
    """
    Add a certain number of trading days to a start date
    """
    if days <= 0:
        return start_date

    import holidays
    us_holidays = holidays.US()
    current_date = start_date
    added_days = 0

    while added_days < days:
        current_date += timedelta(days=1)
        # Check if it's a trading day (weekday and not holiday)
        if current_date.weekday() < 5 and current_date not in us_holidays:
            added_days += 1

    return current_date


def get_market_open_time(date_obj: date, timezone_str: str = "US/Eastern") -> datetime:
    """
    Get the market open time for a specific date
    """
    tz = pytz.timezone(timezone_str)
    return tz.localize(datetime.combine(date_obj, datetime.min.time().replace(hour=9, minute=30)))


def get_market_close_time(date_obj: date, timezone_str: str = "US/Eastern") -> datetime:
    """
    Get the market close time for a specific date
    """
    tz = pytz.timezone(timezone_str)
    return tz.localize(datetime.combine(date_obj, datetime.min.time().replace(hour=16, minute=0)))


def seconds_until_market_open(current_time: Optional[datetime] = None) -> int:
    """
    Calculate the number of seconds until the next market open
    """
    if current_time is None:
        current_time = datetime.now(pytz.timezone("US/Eastern"))
    elif current_time.tzinfo is None:
        current_time = pytz.timezone("US/Eastern").localize(current_time)

    from app.core.market_hours import get_next_market_open
    next_open = get_next_market_open(current_time, "US/Eastern")
    diff = next_open - current_time
    return int(diff.total_seconds())


def is_same_trading_day(dt1: datetime, dt2: datetime, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if two datetimes fall on the same trading day
    """
    tz = pytz.timezone(timezone_str)

    if dt1.tzinfo is None:
        dt1 = tz.localize(dt1)
    else:
        dt1 = dt1.astimezone(tz)

    if dt2.tzinfo is None:
        dt2 = tz.localize(dt2)
    else:
        dt2 = dt2.astimezone(tz)

    # For market purposes, consider everything after 4 PM as the next day
    # (since most people care about data from the official market close)
    if dt1.time() >= time(16, 0):
        dt1 = dt1 + timedelta(days=1)
    if dt2.time() >= time(16, 0):
        dt2 = dt2 + timedelta(days=1)

    return dt1.date() == dt2.date()


def round_to_nearest_minute(dt: datetime, minute_increment: int = 1) -> datetime:
    """
    Round a datetime to the nearest minute increment
    """
    if minute_increment <= 0:
        raise ValueError("minute_increment must be positive")

    # Convert to total minutes since midnight and round
    total_minutes = dt.hour * 60 + dt.minute
    rounded_minutes = minute_increment * round(total_minutes / minute_increment)

    # Calculate new hour and minute
    new_hour = rounded_minutes // 60
    new_minute = rounded_minutes % 60

    # Handle overflow to next day
    if new_hour >= 24:
        dt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        new_hour = 0
    else:
        dt = dt.replace(hour=new_hour, minute=new_minute, second=0, microsecond=0)

    return dt


def get_current_trading_day(timezone_str: str = "US/Eastern") -> date:
    """
    Get the current trading day (date), considering that times after market close
    belong to the next trading day
    """
    current_time = datetime.now(pytz.timezone(timezone_str))

    # If it's after market close, consider it the next trading day
    if current_time.time() >= time(16, 0):
        current_time += timedelta(days=1)

    return current_time.date()