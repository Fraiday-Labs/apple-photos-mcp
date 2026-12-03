"""In-memory provider backed by a JSON fixture. Generates placeholder JPEGs on export.

Used for tests and for building on machines without an Apple Photos library.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, ImageDraw

from ..models import LibraryInfo, PhotoRecord


def in_main_library(p: PhotoRecord) -> bool:
    return not (p.is_hidden or p.is_in_trash or p.in_shared_album or p.is_shared_with_you)


class FakePhotoProvider:
    def __init__(self, photos: list[PhotoRecord], albums: list[str] | None = None):
        self._photos = {p.photo_id: p for p in photos}
        if albums is None:
            albums = sorted({a for p in photos for a in p.albums})
        self._albums = albums

    @classmethod
    def from_json(cls, path: Path) -> FakePhotoProvider:
        data = json.loads(path.read_text())
        photos = [PhotoRecord(**p) for p in data["photos"]]
        return cls(photos, data.get("albums"))

    def library_info(self) -> LibraryInfo:
        main = [p for p in self._photos.values() if in_main_library(p)]
        return LibraryInfo(
            library_path=None,
            photo_count=sum(not p.is_movie for p in main),
            video_count=sum(p.is_movie for p in main),
            album_count=len(self._albums),
        )

    def list_albums(self) -> list[str]:
        return list(self._albums)

    def photos_between(self, start_utc: datetime, end_utc: datetime) -> list[PhotoRecord]:
        return sorted(
            (
                p
                for p in self._photos.values()
                if start_utc <= p.created_at.astimezone(UTC) < end_utc
            ),
            key=lambda p: (p.created_at, p.photo_id),
        )

    def get_photo(self, photo_id: str) -> PhotoRecord | None:
        return self._photos.get(photo_id)

    def export_original(self, photo_id: str, dest_dir: Path) -> Path:
        photo = self._photos.get(photo_id)
        if photo is None:
            raise KeyError(photo_id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        w, h = photo.width or 1200, photo.height or 900
        img = Image.new("RGB", (w, h), _color_for(photo_id))
        ImageDraw.Draw(img).text((20, 20), photo_id, fill=(255, 255, 255))
        out = dest_dir / f"{photo_id}.jpg"
        img.save(out, "JPEG", quality=90)
        return out


def _color_for(photo_id: str) -> tuple[int, int, int]:
    h = int(hashlib.sha256(photo_id.encode()).hexdigest(), 16)
    return (h % 200, (h // 200) % 200, (h // 40_000) % 200)
