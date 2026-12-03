"""Local-day math. A photo's day is its date on the clock where it was taken, so trips
abroad split the way Photos.app shows them."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def day_window(day: date, tz: str) -> tuple[datetime, datetime]:
    """Return (start_utc, end_utc) for `day` in timezone `tz`. End is exclusive."""
    zone = ZoneInfo(tz)
    start = datetime.combine(day, time(0), zone)
    end = datetime.combine(day + timedelta(days=1), time(0), zone)
    return start.astimezone(UTC), end.astimezone(UTC)


def in_window(moment: datetime, window: tuple[datetime, datetime]) -> bool:
    if moment.tzinfo is None:
        raise ValueError("moment must be timezone-aware")
    start, end = window
    return start <= moment.astimezone(UTC) < end


def local_day_for(moment: datetime) -> date:
    """The calendar date on the clock where the photo was taken (Photos stores each photo's
    own UTC offset), matching the date Photos.app shows."""
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("moment must be timezone-aware")
    return moment.date()


# Local clocks run from UTC-12 to UTC+14, so one local calendar day spans at most this range.
_EARLIEST_OFFSET = timedelta(hours=14)
_LATEST_OFFSET = timedelta(hours=12)


def local_days_query_window(first: date, last: date) -> tuple[datetime, datetime]:
    """A UTC range wide enough to contain every photo whose *local* date is first..last.
    Callers filter the results with local_day_for()."""
    start = datetime.combine(first, time(0), UTC) - _EARLIEST_OFFSET
    end = datetime.combine(last + timedelta(days=1), time(0), UTC) + _LATEST_OFFSET
    return start, end
