"""Regression: photos from a trip abroad land on the date they were taken locally."""

from datetime import date

from apple_photos_mcp.models import PhotoRecord
from apple_photos_mcp.photo_service import PhotoService
from apple_photos_mcp.providers import FakePhotoProvider
from apple_photos_mcp.settings import load_settings

DAY_ONE = "2026-10-25T{t}+01:00"  # Paris (CET, after Europe's DST change on Oct 25)


def photo(n: int, when: str) -> PhotoRecord:
    return PhotoRecord(
        photo_id=f"00000000-0000-4000-8000-{n:012d}",
        created_at=when,
        camera_model="iPhone 17 Pro",
    )


def service(tmp_path):
    photos = [
        photo(1, DAY_ONE.format(t="10:00:00")),  # church
        photo(2, DAY_ONE.format(t="21:00:00")),  # Eiffel Tower at night
        photo(3, "2026-10-26T06:30:00+01:00"),  # airport gate next morning
        photo(4, "2026-10-26T14:00:00-06:00"),  # back home in Denver
    ]
    return PhotoService(FakePhotoProvider(photos), load_settings(tmp_path / "config.yaml"))


def ids(result):
    return [p.photo_id[-1] for p in result.eligible]


def test_next_morning_abroad_is_not_pulled_into_the_previous_day(tmp_path):
    # The airport photo (6:30 AM Oct 26 in Paris) was 11:30 PM Oct 25 in Denver.
    s = service(tmp_path)
    assert ids(s.day(date(2026, 10, 25))) == ["1", "2"]
    assert ids(s.day(date(2026, 10, 26))) == ["3", "4"]


def test_search_uses_local_dates_too(tmp_path):
    s = service(tmp_path)
    found = s.search(date(2026, 10, 26), date(2026, 10, 26))
    assert [p.photo_id[-1] for p in found] == ["3", "4"]
