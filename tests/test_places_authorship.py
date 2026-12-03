import pytest
from ids import P

from apple_photos_mcp.authorship import taken_by_me
from apple_photos_mcp.places import PlaceSource, SavedPlace, haversine_m, place_hint

HOME = SavedPlace(label="home", write_as="at home", lat=39.7392, lon=-104.9903, radius_m=150)
DEVICES = ["iPhone 16 Pro"]


def test_haversine_sanity():
    assert haversine_m(0, 0, 0, 1) == pytest.approx(111_195, rel=1e-3)


def test_saved_place_wins(provider):
    hint = place_hint(provider.get_photo(P(13)), [HOME])  # ~40 m from home
    assert hint.source is PlaceSource.SAVED
    assert hint.text == "at home"


def test_apple_area_of_interest_used(provider):
    hint = place_hint(provider.get_photo(P(12)), [HOME])
    assert hint.text == "Zion National Park"


def test_city_state_fallback_without_saved(provider):
    assert place_hint(provider.get_photo(P(1)), []).text == "Denver, Colorado"


def test_no_gps_no_place(provider):
    assert place_hint(provider.get_photo(P(2)), [HOME]).source is PlaceSource.NONE


def test_hint_never_contains_coordinates(provider):
    for pid in [P(1), P(12), P(13)]:
        text = place_hint(provider.get_photo(pid), [HOME]).text or ""
        assert not any(ch.isdigit() for ch in text)


@pytest.mark.parametrize(
    ("pid", "expected"),
    [(P(1), True), (P(9), False), (P(10), False), (P(11), False)],
)
def test_taken_by_me(provider, pid, expected):
    assert taken_by_me(provider.get_photo(pid), DEVICES) is expected


def test_saved_from_messages_same_model_is_not_author(provider):
    # Seen on the real library: a photo sent via Messages from another iPhone of the same
    # model, saved to the library. EXIF matches, but syndication marks it as not ours.
    photo = provider.get_photo(P(1)).model_copy(update={"saved_from_shared": True})
    assert taken_by_me(photo, DEVICES) is False


def test_unknown_people_dropped(provider):
    assert provider.get_photo(P(13)).persons == ["Riley"]
