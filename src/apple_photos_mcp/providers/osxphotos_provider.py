"""Real Apple Photos provider: OSXPhotos for metadata, PhotoKit (PyObjC) for originals. macOS only.

Loading the Photos database takes 1 to 3 minutes on a large library, so the database is loaded
once per process (optionally in a background thread) and reused.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..models import FacePosition, LibraryInfo, PhotoRecord, PlaceInfo
from .photokit_download import download_original


class OsxPhotosProvider:
    def __init__(
        self,
        library_path: str | None = None,
        preload: bool = False,
        download_timeout_s: float = 120.0,
    ):
        self._library_path = library_path
        self._download_timeout_s = download_timeout_s
        self._db: Any = None
        self._lock = threading.Lock()
        self._loaded = threading.Event()
        self._load_error: BaseException | None = None
        if preload:
            threading.Thread(target=self._load, name="photosdb-load", daemon=True).start()

    # -- database -------------------------------------------------------------------------

    def _load(self) -> None:
        with self._lock:
            if self._db is not None:
                return
            try:
                import osxphotos

                self._db = osxphotos.PhotosDB(dbfile=self._library_path)
            except BaseException as e:  # surface on next use
                self._load_error = e
            finally:
                self._loaded.set()

    @property
    def is_loaded(self) -> bool:
        return self._db is not None

    def db(self, timeout: float | None = None) -> Any:
        if self._db is None:
            if not self._loaded.is_set() and not self._lock.locked():
                self._load()
            if not self._loaded.wait(timeout):
                raise TimeoutError("Photos library is still loading; try again in a minute")
        if self._load_error is not None:
            raise RuntimeError(f"Could not open Photos library: {self._load_error}")
        return self._db

    # -- PhotoProvider ----------------------------------------------------------------------

    def library_info(self) -> LibraryInfo:
        db = self.db()
        main = [r for r in (to_record(p) for p in db.photos() if p.date) if in_main_library(r)]
        return LibraryInfo(
            library_path=db.library_path,
            photo_count=sum(not r.is_movie for r in main),
            video_count=sum(r.is_movie for r in main),
            album_count=len(db.album_info),
        )

    def list_albums(self) -> list[str]:
        return sorted({a.title for a in self.db().album_info if a.title})

    def photos_between(self, start_utc: datetime, end_utc: datetime) -> list[PhotoRecord]:
        # OSXPhotos treats naive dates as local time; widen by a day and filter exactly in UTC.
        local_start = (start_utc - timedelta(days=1)).astimezone().replace(tzinfo=None)
        local_end = (end_utc + timedelta(days=1)).astimezone().replace(tzinfo=None)
        found = self.db().photos(from_date=local_start, to_date=local_end, intrash=False)
        records = [
            to_record(p)
            for p in found
            if p.date is not None and start_utc <= p.date.astimezone(UTC) < end_utc
        ]
        records.sort(key=lambda r: (r.created_at, r.photo_id))
        return records

    def get_photo(self, photo_id: str) -> PhotoRecord | None:
        p = self.db().get_photo(photo_id)
        return to_record(p) if p is not None and p.date is not None else None

    def export_original(self, photo_id: str, dest_dir: Path) -> Path:
        if self.db().get_photo(photo_id) is None:
            raise KeyError(photo_id)
        return download_original(photo_id, dest_dir, self._download_timeout_s)


def in_main_library(r: PhotoRecord) -> bool:
    """Matches Photos.app's own totals: excludes hidden, trashed, shared-album, unsaved SWY."""
    return not (r.is_hidden or r.is_in_trash or r.in_shared_album or r.is_shared_with_you)


# -- mapping ----------------------------------------------------------------------------------


def _first(values: Any) -> str | None:
    if not values:
        return None
    if isinstance(values, str):
        return values
    return next((v for v in values if v), None)


def _place(p: Any) -> PlaceInfo | None:
    place = getattr(p, "place", None)
    names = getattr(place, "names", None) if place else None
    if names is None:
        return None
    # Never copy street_address, sub_throughfare or postal_code.
    info = PlaceInfo(
        area_of_interest=_first(getattr(names, "area_of_interest", None)),
        neighborhood=_first(getattr(names, "additional_city_info", None)),
        city=_first(getattr(names, "city", None)),
        state=_first(getattr(names, "state_province", None)),
        country=_first(getattr(names, "country", None)),
    )
    return info if any(info.model_dump().values()) else None


def _faces(p: Any) -> list[FacePosition]:
    """Named faces with positions in the upright image (0,0 = top-left).

    Photos stores each face's center normalized to the upright (displayed) image with the origin
    at the bottom-left, so x is used as-is and y is flipped. OSXPhotos' `FaceInfo.center` applies
    an extra orientation transform that misplaces faces on sideways-stored iPhone photos
    (orientation 6), so the raw `center_x` / `center_y` are used instead. Verified on a real
    library photo against hand-checked face positions.
    """
    out: list[FacePosition] = []
    for f in getattr(p, "face_info", None) or []:
        name = getattr(f, "name", None)
        if not name or name == "_UNKNOWN_":
            continue
        cx, cy = getattr(f, "center_x", None), getattr(f, "center_y", None)
        if cx is None or cy is None:
            continue
        out.append(
            FacePosition(
                name=name,
                x=min(max(float(cx), 0.0), 1.0),
                y=min(max(1.0 - float(cy), 0.0), 1.0),
                size=float(getattr(f, "size", 0.0) or 0.0),
                is_pet=bool(getattr(f, "is_pet", False)),
            )
        )
    return sorted(out, key=lambda f: f.x)


APPLE_CONTEXT_FIELDS = (
    "holidays", "events", "event_types", "activities", "venues", "venue_types", "landmarks",
    "trip", "season",
)  # fmt: skip


def _apple_context(p: Any) -> dict[str, list[str]]:
    info = getattr(p, "search_info", None)
    if info is None:
        return {}
    out = {}
    for name in APPLE_CONTEXT_FIELDS:
        try:
            value = getattr(info, name)
        except Exception:
            continue
        values = [value] if isinstance(value, str) else list(value or [])
        values = [str(v) for v in values if v]
        if values:
            out[name] = values
    return out


def to_record(p: Any) -> PhotoRecord:
    loc = p.location or (None, None)
    lat, lon = (loc[0], loc[1]) if loc and loc[0] is not None else (None, None)
    exif = p.exif_info
    syndicated = bool(getattr(p, "syndicated", False))
    saved = bool(getattr(p, "saved_to_library", False))
    return PhotoRecord(
        photo_id=p.uuid,
        filename=p.original_filename,
        created_at=p.date,
        modified_at=getattr(p, "date_modified", None),
        width=p.width or None,
        height=p.height or None,
        latitude=lat,
        longitude=lon,
        place=_place(p),
        persons=list(p.persons or []),
        faces=_faces(p),
        face_count=len(getattr(p, "face_info", None) or []),
        burst_key=getattr(p, "burst_key", None) or None,
        apple_context=_apple_context(p),
        albums=list(p.albums or []),
        keywords=list(p.keywords or []),
        labels=list(p.labels or []),
        camera_make=getattr(exif, "camera_make", None) if exif else None,
        camera_model=getattr(exif, "camera_model", None) if exif else None,
        is_hidden=bool(p.hidden),
        is_in_trash=bool(p.intrash),
        is_movie=bool(p.ismovie),
        is_screenshot=bool(p.screenshot),
        is_screen_recording=bool(getattr(p, "screen_recording", False)),
        is_live_photo=bool(p.live_photo),
        is_favorite=bool(p.favorite),
        in_shared_album=bool(p.shared),
        is_shared_with_you=syndicated and not saved,
        saved_from_shared=syndicated and saved,
        # Contributor of Shared Library assets isn't exposed reliably; this library has none.
        shared_library_by_other=False,
        is_available_locally=not bool(p.ismissing),
    )
