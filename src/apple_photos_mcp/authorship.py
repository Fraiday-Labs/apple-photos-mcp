"""Was this photo taken on one of your own devices (vs. sent to you or shared)?"""

from __future__ import annotations

from collections.abc import Iterable

from .models import PhotoRecord


def taken_by_me(photo: PhotoRecord, my_devices: Iterable[str]) -> bool:
    """True only if camera EXIF matches one of your devices and nothing marks it shared.

    Known limit: EXIF holds the model, not the specific phone. A same-model AirDrop passes.
    """
    if (
        photo.in_shared_album
        or photo.is_shared_with_you
        or photo.saved_from_shared
        or photo.shared_library_by_other
    ):
        return False
    if not photo.camera_model:
        return False  # stripped EXIF: saved from Messages, the web, etc.
    model = photo.camera_model.strip().lower()
    return any(model == d.strip().lower() for d in my_devices)
