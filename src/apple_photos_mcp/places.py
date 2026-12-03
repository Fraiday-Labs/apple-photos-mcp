"""Decide where a photo was taken, photo by photo.

  1. GPS present: one of your saved places ("at home") wins, then Apple's place name.
  2. No usable GPS: place is None and place_source is "none"; describe only what's visible.

Output never contains coordinates or street addresses.
"""

from __future__ import annotations

import math
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from .models import PhotoRecord

EARTH_RADIUS_M = 6_371_000.0


class SavedPlace(BaseModel):
    label: str
    write_as: str
    lat: float
    lon: float
    radius_m: float = Field(default=150, gt=0)


class PlaceSource(StrEnum):
    SAVED = "saved"
    APPLE = "apple"
    NONE = "none"


class PlaceHint(BaseModel):
    source: PlaceSource
    text: str | None  # e.g. "at home", "Zion National Park", "Springfield, Oregon"
    saved_label: str | None = None

    @property
    def needs_visual(self) -> bool:
        """True when the image itself is the only location evidence."""
        return self.source is PlaceSource.NONE


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def load_saved_places(path: Path) -> list[SavedPlace]:
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text()) or {}
    return [SavedPlace(**p) for p in data.get("places", [])]


def place_hint(photo: PhotoRecord, saved: list[SavedPlace]) -> PlaceHint:
    """Saved places win, then Apple's place names, then nothing (the image alone decides)."""
    if photo.has_gps:
        matches = [
            (haversine_m(photo.latitude, photo.longitude, s.lat, s.lon), s)  # type: ignore[arg-type]
            for s in saved
        ]
        inside = [(d, s) for d, s in matches if d <= s.radius_m]
        if inside:
            _, best = min(inside, key=lambda m: m[0])
            return PlaceHint(source=PlaceSource.SAVED, text=best.write_as, saved_label=best.label)

    place = photo.place
    if place:
        if place.area_of_interest:
            return PlaceHint(source=PlaceSource.APPLE, text=place.area_of_interest)
        if place.city:
            text = f"{place.city}, {place.state}" if place.state else place.city
            return PlaceHint(source=PlaceSource.APPLE, text=text)

    return PlaceHint(source=PlaceSource.NONE, text=None)
