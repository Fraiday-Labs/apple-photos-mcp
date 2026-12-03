"""Normalized data model shared by every provider, service and tool."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class PlaceInfo(BaseModel):
    """Place names as Apple Photos reports them. Never contains a street address."""

    area_of_interest: str | None = None  # e.g. "Zion National Park"
    neighborhood: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None


class FacePosition(BaseModel):
    """Where a named face is, as a fraction of the upright image (0,0 = top-left)."""

    name: str
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    size: float = 0.0  # face diameter as a fraction of the image's longer side
    is_pet: bool = False

    @property
    def horizontal(self) -> str:
        bands = ["far left", "left", "center", "right", "far right"]
        return bands[min(int(self.x * 5), 4)]

    @property
    def vertical(self) -> str:
        return ["top", "middle", "bottom"][min(int(self.y * 3), 2)]


class PhotoRecord(BaseModel):
    """One library asset. Identity is `photo_id` (library-scoped UUID), never the filename."""

    photo_id: str
    filename: str | None = None
    created_at: datetime
    modified_at: datetime | None = None  # last edit in Photos; part of the analysis cache key
    width: int | None = None
    height: int | None = None

    latitude: float | None = None
    longitude: float | None = None
    place: PlaceInfo | None = None

    persons: list[str] = Field(default_factory=list)  # named Apple People tags only
    faces: list[FacePosition] = Field(default_factory=list)  # named faces with positions
    albums: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)  # Apple on-device ML labels
    face_count: int = 0  # all faces Photos detected, named or not
    burst_key: str | None = None  # same value for every shot of one burst
    # Apple's own on-device context (Photos search index): holidays, events, activities,
    # venues, landmarks, trip. Hints only; never more trusted than the photo itself.
    apple_context: dict[str, list[str]] = Field(default_factory=dict)

    camera_make: str | None = None
    camera_model: str | None = None

    is_hidden: bool = False
    is_in_trash: bool = False
    is_movie: bool = False
    is_screenshot: bool = False
    is_screen_recording: bool = False
    is_live_photo: bool = False
    is_favorite: bool = False

    in_shared_album: bool = False
    is_shared_with_you: bool = False  # syndicated and NOT saved to the library
    saved_from_shared: bool = False  # syndicated (Messages etc.) and saved into the library
    shared_library_by_other: bool = False

    is_available_locally: bool = True

    @field_validator("created_at")
    @classmethod
    def _must_be_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None or v.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return v

    @field_validator("persons")
    @classmethod
    def _drop_unknown_people(cls, v: list[str]) -> list[str]:
        # OSXPhotos reports unnamed faces as "_UNKNOWN_". Never pass those on.
        return [p for p in v if p and p != "_UNKNOWN_"]

    @property
    def photos_analysis_done(self) -> bool:
        """Photos gives every analyzed photo some labels; none means it hasn't gotten to it."""
        return bool(self.labels) or self.face_count > 0 or bool(self.persons)

    @property
    def has_gps(self) -> bool:
        return self.latitude is not None and self.longitude is not None


class ExclusionReason(StrEnum):
    HIDDEN = "hidden"
    TRASH = "trash"
    SHARED_ALBUM = "shared_album"
    SHARED_WITH_YOU = "shared_with_you"
    VIDEO = "video"
    SCREENSHOT = "screenshot"
    SCREEN_RECORDING = "screen_recording"
    DOCUMENT_LABEL = "document_label"
    NOT_IN_SOURCE_ALBUM = "not_in_source_album"


class Excluded(BaseModel):
    photo_id: str
    reason: ExclusionReason


class LibraryInfo(BaseModel):
    library_path: str | None
    photo_count: int  # main library only, like Photos.app: no hidden, shared-album, unsaved
    video_count: int  # Shared with You, or trashed assets
    album_count: int
