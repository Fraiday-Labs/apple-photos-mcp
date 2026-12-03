from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from apple_photos_mcp.windows import (
    day_window,
    in_window,
    local_day_for,
    local_days_query_window,
)

TZ = "America/Denver"
DEN = ZoneInfo(TZ)


def test_normal_day_is_24h_midnight_to_midnight():
    start, end = day_window(date(2026, 11, 28), TZ)
    assert start == datetime(2026, 11, 28, 7, 0, tzinfo=UTC)  # MST = UTC-7
    assert (end - start).total_seconds() == 24 * 3600


def test_spring_forward_day_is_23h():
    start, end = day_window(date(2026, 3, 8), TZ)
    assert (end - start).total_seconds() == 23 * 3600


def test_fall_back_day_is_25h():
    start, end = day_window(date(2026, 11, 1), TZ)
    assert (end - start).total_seconds() == 25 * 3600


def test_consecutive_windows_have_no_gap_or_overlap():
    d = date(2026, 1, 1)
    for i in range(366):
        cur = date.fromordinal(d.toordinal() + i)
        nxt = date.fromordinal(cur.toordinal() + 1)
        assert day_window(cur, TZ)[1] == day_window(nxt, TZ)[0]


@pytest.mark.parametrize(
    ("local", "expected"),
    [
        (datetime(2026, 11, 28, 0, 0, 0), True),
        (datetime(2026, 11, 28, 0, 0, 30), True),  # 12:00:30 AM is not dropped
        (datetime(2026, 11, 28, 23, 59, 40), True),  # 11:59:40 PM is not dropped
        (datetime(2026, 11, 29, 0, 0, 0), False),  # end is exclusive
        (datetime(2026, 11, 27, 23, 59, 59), False),
    ],
)
def test_edges(local, expected):
    window = day_window(date(2026, 11, 28), TZ)
    assert in_window(local.replace(tzinfo=DEN), window) is expected


def test_local_day_is_the_date_where_the_photo_was_taken():
    paris = timezone(timedelta(hours=1))
    # 6:30 AM Oct 26 in Paris is still 11:30 PM Oct 25 in Denver: it belongs to Oct 26.
    assert local_day_for(datetime(2026, 10, 26, 6, 30, tzinfo=paris)) == date(2026, 10, 26)
    # 8 PM Nov 28 in Denver is already Nov 29 in UTC: it belongs to Nov 28.
    assert local_day_for(datetime(2026, 11, 28, 20, 0, tzinfo=DEN)) == date(2026, 11, 28)


def test_query_window_covers_every_timezone():
    start, end = local_days_query_window(date(2026, 10, 25), date(2026, 10, 25))
    kiritimati = timezone(timedelta(hours=14))
    baker = timezone(timedelta(hours=-12))
    assert start <= datetime(2026, 10, 25, 0, 0, tzinfo=kiritimati)
    assert datetime(2026, 10, 25, 23, 59, tzinfo=baker) < end


def test_naive_datetimes_rejected():
    with pytest.raises(ValueError):
        in_window(datetime(2026, 11, 28, 12), day_window(date(2026, 11, 28), TZ))
