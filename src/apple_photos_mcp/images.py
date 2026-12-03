"""Normalize an exported photo into the copy that may leave the Mac.

Fix orientation, convert HEIC/PNG/etc. to JPEG, shrink to the long-edge limit, and drop all
embedded metadata (EXIF, GPS, XMP, ICC-embedded comments). Originals are never touched.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps
from pydantic import BaseModel

try:  # HEIC support. Installed with the `mac` extra.
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:  # pragma: no cover - depends on environment
    HEIC_SUPPORTED = False


class NormalizedImage(BaseModel):
    path: Path
    width: int
    height: int
    bytes: int
    source_width: int
    source_height: int


def normalize_image(
    src: Path, dest: Path, max_long_edge: int = 1568, jpeg_quality: int = 85
) -> NormalizedImage:
    if src.resolve() == dest.resolve():
        raise ValueError("dest must differ from src; originals are never overwritten")
    with Image.open(src) as im:
        im.load()
        src_w, src_h = im.size
        upright = ImageOps.exif_transpose(im)
        rgb = upright.convert("RGB")
        rgb.thumbnail((max_long_edge, max_long_edge), Image.Resampling.LANCZOS)
        # Rebuild from raw pixels so no metadata (EXIF, GPS, XMP) can ride along.
        clean = Image.new("RGB", rgb.size)
        clean.paste(rgb)
    dest.parent.mkdir(parents=True, exist_ok=True)
    clean.save(dest, "JPEG", quality=jpeg_quality, optimize=True)
    return NormalizedImage(
        path=dest,
        width=clean.width,
        height=clean.height,
        bytes=dest.stat().st_size,
        source_width=src_w,
        source_height=src_h,
    )
