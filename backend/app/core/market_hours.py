import pytz
from datetime import datetime, time, date, timedelta
from typing import Union
import holidays


def get_market_time(timezone_str: str = "US/Eastern"):
    """
    Get the current market time in the specified timezone
    """
    tz = pytz.timezone(timezone_str)
    return datetime.now(tz)


def is_market_open(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if the US market is open at the given time
    Regular market hours: 9:30 AM - 4:00 PM ET
    Extended hours: Pre-market opens around 8:00 AM, After-hours until about 6:30 PM
    For this implementation, we'll consider regular market hours
    """
    if current_time is None:
        current_time = get_market_time(timezone_str)

    # Check if it's a weekday (Monday=0, Sunday=6)
    if current_time.weekday() >= 5:
        return False  # Weekend

    # Check if it's a market holiday
    market_holidays = holidays.US()
    if current_time.date() in market_holidays:
        return False  # Holiday

    # Convert current time to market timezone if needed
    if current_time.tzinfo is None:
        current_time = pytz.utc.localize(current_time).astimezone(pytz.timezone(timezone_str))
    else:
        current_time = current_time.astimezone(pytz.timezone(timezone_str))

    # Define market hours (9:30 AM - 4:00 PM ET)
    market_open = time(9, 30)
    market_close = time(16, 0)

    # Check if current time is within market hours
    current_date = current_time.date()
    current_time_only = current_time.time()

    if market_open <= current_time_only <= market_close:
        return True

    return False


def is_regular_market_hours(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if it's regular market hours (9:30 AM - 4:00 PM ET)
    This is the same as is_market_open for now, but could be extended to include pre/post market
    """
    return is_market_open(current_time, timezone_str)


def is_pre_market_hours(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if it's pre-market hours (typically 8:00 AM - 9:30 AM ET)
    """
    if current_time is None:
        current_time = get_market_time(timezone_str)

    # Check if it's a weekday and not a holiday (like is_market_open)
    if current_time.weekday() >= 5:
        return False  # Weekend

    # Check if it's a market holiday
    market_holidays = holidays.US()
    if current_time.date() in market_holidays:
        return False  # Holiday

    if current_time.tzinfo is None:
        current_time = pytz.utc.localize(current_time).astimezone(pytz.timezone(timezone_str))
    else:
        current_time = current_time.astimezone(pytz.timezone(timezone_str))

    # Define pre-market hours (8:00 AM - 9:30 AM ET)
    pre_market_open = time(8, 0)
    pre_market_close = time(9, 30)

    current_time_only = current_time.time()

    if pre_market_open <= current_time_only < pre_market_close:
        return True

    return False


def is_post_market_hours(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if it's post-market hours (typically 4:00 PM - 6:30 PM ET)
    """
    if current_time is None:
        current_time = get_market_time(timezone_str)

    # Check if it's a weekday and not a holiday (like is_market_open)
    if current_time.weekday() >= 5:
        return False  # Weekend

    # Check if it's a market holiday
    market_holidays = holidays.US()
    if current_time.date() in market_holidays:
        return False  # Holiday

    if current_time.tzinfo is None:
        current_time = pytz.utc.localize(current_time).astimezone(pytz.timezone(timezone_str))
    else:
        current_time = current_time.astimezone(pytz.timezone(timezone_str))

    # Define post-market hours (4:00 PM - 6:30 PM ET)
    post_market_open = time(16, 0)
    post_market_close = time(18, 30)

    current_time_only = current_time.time()

    if post_market_open <= current_time_only < post_market_close:
        return True

    return False


def get_next_market_open(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> datetime:
    """
    Get the next market opening time
    """
    if current_time is None:
        current_time = get_market_time(timezone_str)

    if current_time.tzinfo is None:
        current_time = pytz.utc.localize(current_time).astimezone(pytz.timezone(timezone_str))
    else:
        current_time = current_time.astimezone(pytz.timezone(timezone_str))

    market_holidays = holidays.US()
    next_open = current_time.replace(
        hour=9, minute=30, second=0, microsecond=0
    )

    # Keep incrementing days until we find a non-holiday weekday
    while True:
        if next_open.weekday() < 5 and next_open.date() not in market_holidays and next_open > current_time:
            return next_open

        # Move to the next calendar day and reset time to market open
        next_open = (next_open + timedelta(days=1)).replace(
            hour=9, minute=30, second=0, microsecond=0
        )


def is_extended_hours(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if it's extended hours (pre-market or post-market)
    """
    return is_pre_market_hours(current_time, timezone_str) or is_post_market_hours(current_time, timezone_str)


def is_weekend(current_time: Union[datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if it's weekend
    """
    if current_time is None:
        current_time = get_market_time(timezone_str)

    if current_time.tzinfo is None:
        current_time = pytz.utc.localize(current_time).astimezone(pytz.timezone(timezone_str))
    else:
        current_time = current_time.astimezone(pytz.timezone(timezone_str))

    return current_time.weekday() >= 5


def is_market_holiday(current_date: Union[date, datetime, None] = None, timezone_str: str = "US/Eastern") -> bool:
    """
    Check if the given date is a market holiday
    """
    if current_date is None:
        current_date = get_market_time(timezone_str).date()
    elif isinstance(current_date, datetime):
        current_date = current_date.date()

    market_holidays = holidays.US()
    return current_date in market_holidays
