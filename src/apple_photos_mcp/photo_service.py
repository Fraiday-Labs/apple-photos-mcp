"""Shared photo service: the one place that applies privacy rules.

The MCP server goes through this. Every retrieval path re-checks
eligibility, so an excluded photo (screenshot, document, hidden, shared) can't be fetched by ID.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel

from .authorship import taken_by_me
from .filters import exclusion_reason, resolve_album, split_eligible
from .images import NormalizedImage, normalize_image
from .models import Excluded, PhotoRecord
from .places import SavedPlace, load_saved_places, place_hint
from .providers.base import PhotoProvider
from .settings import Settings
from .windows import local_day_for, local_days_query_window

UUID_RE = re.compile(
    r"^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
)
MAX_RANGE_DAYS = 31


class InvalidPhotoId(ValueError):
    pass


class PhotoNotAvailable(LookupError):
    """Unknown ID, or a photo the privacy rules exclude. Deliberately the same error for both."""


class PhotoSummary(BaseModel):
    """Privacy-safe view of a photo: no coordinates, no filenames from the device."""

    photo_id: str
    taken_at: datetime
    local_day: date
    place: str | None
    place_source: str  # "saved" | "apple" (from GPS) or "none" (infer from the image)
    people: list[str]
    albums: list[str]
    taken_by_me: bool
    favorite: bool
    available_locally: bool


class DayResult(BaseModel):
    day: date
    window_start_utc: datetime
    window_end_utc: datetime
    eligible: list[PhotoRecord]
    excluded: list[Excluded]


class PhotoService:
    def __init__(self, provider: PhotoProvider, settings: Settings):
        self.provider = provider
        self.settings = settings
        self._saved_places: list[SavedPlace] | None = None

    # -- helpers ----------------------------------------------------------------------------

    @property
    def tz(self) -> str:
        return self.settings.timezone

    @property
    def saved_places(self) -> list[SavedPlace]:
        if self._saved_places is None:
            path = self.settings.places_path
            self._saved_places = load_saved_places(path)
        return self._saved_places

    def _album(self, album: str | None) -> str | None:
        requested = album if album is not None else self.settings.source_album
        return resolve_album(requested, self.provider.list_albums()) if requested else None

    def _split(self, photos: list[PhotoRecord], album: str | None):
        return split_eligible(
            photos,
            document_labels=self.settings.document_labels,
            source_album=album,
            include_shared=self.settings.include_shared,
            keep_labels=self.settings.keep_labels,
        )

    def summarize(self, photo: PhotoRecord) -> PhotoSummary:
        hint = place_hint(photo, self.saved_places)
        return PhotoSummary(
            photo_id=photo.photo_id,
            taken_at=photo.created_at,
            local_day=local_day_for(photo.created_at),
            place=hint.text,
            place_source=hint.source.value,
            people=photo.persons,
            albums=photo.albums,
            taken_by_me=taken_by_me(photo, self.settings.my_devices),
            favorite=photo.is_favorite,
            available_locally=photo.is_available_locally,
        )

    # -- queries ----------------------------------------------------------------------------

    def day(self, day: date, album: str | None = None) -> DayResult:
        start, end = local_days_query_window(day, day)
        photos = [
            p
            for p in self.provider.photos_between(start, end)
            if local_day_for(p.created_at) == day
        ]
        eligible, excluded = self._split(photos, self._album(album))
        return DayResult(
            day=day,
            window_start_utc=start,
            window_end_utc=end,
            eligible=eligible,
            excluded=excluded,
        )

    def search(
        self,
        start: date,
        end: date,
        album: str | None = None,
        person: str | None = None,
    ) -> list[PhotoRecord]:
        """Eligible photos from start through end (inclusive local days), oldest first."""
        if end < start:
            raise ValueError("end date is before start date")
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise ValueError(f"date range is limited to {MAX_RANGE_DAYS} days")
        window_start, window_end = local_days_query_window(start, end)
        photos = [
            p
            for p in self.provider.photos_between(window_start, window_end)
            if start <= local_day_for(p.created_at) <= end
        ]
        eligible, _ = self._split(photos, self._album(album))
        if person:
            eligible = [p for p in eligible if person in p.persons]
        return eligible

    def get_eligible(self, photo_id: str) -> PhotoRecord:
        if not UUID_RE.match(photo_id or ""):
            raise InvalidPhotoId("photo_id must be a Photos UUID")
        photo = self.provider.get_photo(photo_id)
        if photo is None:
            raise PhotoNotAvailable(photo_id)
        reason = exclusion_reason(
            photo,
            document_labels=self.settings.document_labels,
            include_shared=self.settings.include_shared,
            keep_labels=self.settings.keep_labels,
        )
        if reason is not None:
            raise PhotoNotAvailable(photo_id)
        return photo

    # -- images -----------------------------------------------------------------------------

    @contextmanager
    def prepared_image(self, photo_id: str) -> Iterator[NormalizedImage]:
        """Download + normalize into a private temp dir; everything is deleted on exit."""
        photo = self.get_eligible(photo_id)
        tmp = Path(tempfile.mkdtemp(prefix="apple-photos-mcp-"))
        try:
            raw = self.provider.export_original(photo.photo_id, tmp / "raw")
            yield normalize_image(
                raw,
                tmp / f"{photo.photo_id}.jpg",
                max_long_edge=self.settings.max_long_edge,
                jpeg_quality=self.settings.jpeg_quality,
            )
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def days_in(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
