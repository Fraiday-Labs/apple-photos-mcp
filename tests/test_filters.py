from datetime import date

import pytest
from ids import P

from apple_photos_mcp.filters import UnknownAlbumError, resolve_album, split_eligible
from apple_photos_mcp.models import ExclusionReason
from apple_photos_mcp.windows import day_window


def _day(provider):
    return provider.photos_between(*day_window(date(2026, 11, 28), "America/Denver"))


def test_window_pulls_only_that_day(provider):
    ids = {p.photo_id for p in _day(provider)}
    assert P(2) in ids  # 11:59:30 PM
    assert P(3) not in ids  # 12:00:10 AM next day
    assert P(4) not in ids  # previous day


def test_exclusions(provider):
    eligible, excluded = split_eligible(_day(provider))
    reasons = {e.photo_id: e.reason for e in excluded}
    assert reasons == {
        P(10): ExclusionReason.SHARED_ALBUM,
        P(5): ExclusionReason.SCREENSHOT,
        P(6): ExclusionReason.DOCUMENT_LABEL,
        P(7): ExclusionReason.HIDDEN,
        P(8): ExclusionReason.VIDEO,
    }
    # "Text" label alone does not exclude (p12 has it)
    assert P(12) in {p.photo_id for p in eligible}


def test_eligible_sorted_by_time(provider):
    eligible, _ = split_eligible(_day(provider))
    times = [p.created_at for p in eligible]
    assert times == sorted(times)


def test_source_album_limits_photos(provider):
    album = resolve_album("Lake Trip", provider.list_albums())
    eligible, excluded = split_eligible(_day(provider), source_album=album)
    assert [p.photo_id for p in eligible] == [P(12)]
    assert any(e.reason == ExclusionReason.NOT_IN_SOURCE_ALBUM for e in excluded)


def test_unknown_album_fails_loudly(provider):
    with pytest.raises(UnknownAlbumError, match="Did you mean 'Lake Trip'"):
        resolve_album("lake trip", provider.list_albums())


def test_no_album_means_whole_library(provider):
    assert resolve_album(None, provider.list_albums()) is None


def test_shared_can_be_included(provider):
    eligible, _ = split_eligible(_day(provider), include_shared=True)
    assert P(10) in {p.photo_id for p in eligible}


def test_trash_excluded():
    from apple_photos_mcp.models import PhotoRecord

    p = PhotoRecord(photo_id="t", created_at="2026-11-28T12:00:00-07:00", is_in_trash=True)
    _, excluded = split_eligible([p])
    assert excluded[0].reason == ExclusionReason.TRASH


def test_document_label_with_people_is_kept():
    # Real case: a 10:33 PM living-room photo with people also carried Apple's "Document" label.
    from apple_photos_mcp.models import PhotoRecord

    p = PhotoRecord(
        photo_id="x",
        created_at="2026-10-31T22:33:00-06:00",
        labels=["Clothing", "Document", "Fireplace", "Living Room", "People"],
    )
    eligible, excluded = split_eligible([p])
    assert eligible and not excluded
