"""to_record() mapping against a stand-in for osxphotos.PhotoInfo (no Photos library needed)."""

from datetime import datetime
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

from apple_photos_mcp.providers.osxphotos_provider import to_record

DEN = ZoneInfo("America/Denver")


def photo(**kw):
    names = NS(
        area_of_interest=[],
        additional_city_info=["Old Town"],
        city=["Springfield"],
        state_province=["Oregon"],
        country=["United States"],
        street_address=["123 Main St"],
        postal_code=["97477"],
    )
    base = dict(
        uuid="AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE",
        original_filename="IMG_1.HEIC",
        date=datetime(2026, 10, 31, 19, 36, tzinfo=DEN),
        width=3024,
        height=4032,
        location=(44.05, -123.02),
        place=NS(names=names),
        persons=["Sam", "_UNKNOWN_"],
        albums=[],
        keywords=[],
        labels=["People"],
        exif_info=NS(camera_make="Apple", camera_model="iPhone 17 Pro"),
        hidden=False,
        intrash=False,
        ismovie=False,
        screenshot=False,
        screen_recording=False,
        live_photo=True,
        favorite=False,
        shared=False,
        syndicated=False,
        saved_to_library=False,
        ismissing=True,
    )
    base.update(kw)
    return NS(**base)


def test_basic_mapping():
    r = to_record(photo())
    assert r.camera_model == "iPhone 17 Pro"
    assert r.persons == ["Sam"]
    assert r.is_available_locally is False
    assert (r.latitude, r.longitude) == (44.05, -123.02)


def test_place_never_copies_street_or_postal_code():
    dumped = to_record(photo()).place.model_dump()
    assert dumped["city"] == "Springfield" and dumped["neighborhood"] == "Old Town"
    text = str(dumped)
    assert "Main St" not in text and "97477" not in text


def test_no_location_variants():
    assert to_record(photo(location=None)).has_gps is False
    assert to_record(photo(location=(None, None))).has_gps is False


def test_syndication_mapping():
    unsaved = to_record(photo(syndicated=True, saved_to_library=False))
    saved = to_record(photo(syndicated=True, saved_to_library=True))
    assert unsaved.is_shared_with_you and not unsaved.saved_from_shared
    assert saved.saved_from_shared and not saved.is_shared_with_you


def test_missing_exif():
    assert to_record(photo(exif_info=None)).camera_model is None


def face(name, cx, cy, size=0.05, is_pet=False):
    return NS(name=name, center_x=cx, center_y=cy, size=size, is_pet=is_pet)


def test_faces_real_library_case_orientation_6():
    """Raw values from a real sideways-stored iPhone photo (orientation 6, 3024x4032), checked
    by hand: the two tagged kids' faces are at about (0.39, 0.32) and (0.83, 0.50)."""
    p = photo(
        orientation=6,
        width=3024,
        height=4032,
        face_info=[
            face("Kid B", 0.842, 0.501),
            face("_UNKNOWN_", 0.1, 0.1),
            face("Kid A", 0.389, 0.672),
        ],
    )
    a, b = to_record(p).faces
    assert a.name == "Kid A" and abs(a.x - 0.39) < 0.02 and abs(a.y - 0.33) < 0.02
    assert b.name == "Kid B" and abs(b.x - 0.84) < 0.02 and abs(b.y - 0.50) < 0.02
    assert (a.horizontal, a.vertical) == ("left", "top")
    assert (b.horizontal, b.vertical) == ("far right", "middle")


def test_faces_ignore_orientation():
    for orientation in (1, 3, 6, 8):
        f = to_record(photo(orientation=orientation, face_info=[face("Sam", 0.2, 0.9)])).faces[0]
        assert (round(f.x, 2), round(f.y, 2)) == (0.2, 0.1)


def test_no_faces_when_missing():
    assert to_record(photo()).faces == []
