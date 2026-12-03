"""Provider interface. The real OSXPhotos provider and the test fake both implement this."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..models import LibraryInfo, PhotoRecord


@runtime_checkable
class PhotoProvider(Protocol):
    def library_info(self) -> LibraryInfo: ...

    def list_albums(self) -> list[str]: ...

    def photos_between(self, start_utc: datetime, end_utc: datetime) -> list[PhotoRecord]:
        """All assets with start_utc <= created_at < end_utc. No filtering beyond the window."""
        ...

    def get_photo(self, photo_id: str) -> PhotoRecord | None: ...

    def export_original(self, photo_id: str, dest_dir: Path) -> Path:
        """Write a copy of the asset into dest_dir (downloading from iCloud if needed).

        Never modifies the library. Raises KeyError for an unknown photo_id.
        """
        ...
