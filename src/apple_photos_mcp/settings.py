"""Settings: one optional YAML file. Everything has a sensible default.

Location: $APPLE_PHOTOS_MCP_CONFIG, else ~/.config/apple-photos-mcp/config.yaml. A missing
file means all defaults. Saved places (places.yaml) live next to it and never leave the Mac.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_CONFIG = Path.home() / ".config" / "apple-photos-mcp" / "config.yaml"


def system_timezone() -> str:
    """IANA name of the Mac's timezone (from /etc/localtime), falling back to UTC."""
    if tz := os.environ.get("TZ"):
        return tz
    try:
        target = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in target:
            return target.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return "UTC"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str = Field(default_factory=system_timezone)
    library_path: str | None = None  # None = the system Photos library
    source_album: str | None = None  # limit everything to one album (exact name)
    include_shared: bool = False  # shared albums and Shared with You are off by default
    my_devices: list[str] = Field(default_factory=list)  # EXIF models, e.g. ["iPhone 16 Pro"]
    download_timeout_s: float = 120.0  # per photo, for iCloud downloads
    document_labels: list[str] = Field(
        default_factory=lambda: ["Document", "Receipt", "Handwriting"]
    )
    keep_labels: list[str] = Field(
        default_factory=lambda: ["People", "Person", "Child", "Baby", "Adult", "Crowd"]
    )
    max_long_edge: int = 1568
    jpeg_quality: int = 85
    places_file: str = "places.yaml"

    config_dir: Path = DEFAULT_CONFIG.parent

    @property
    def places_path(self) -> Path:
        p = Path(self.places_file).expanduser()
        return p if p.is_absolute() else self.config_dir / p


def load_settings(path: Path | str | None = None) -> Settings:
    cfg = Path(path or os.environ.get("APPLE_PHOTOS_MCP_CONFIG") or DEFAULT_CONFIG).expanduser()
    data = yaml.safe_load(cfg.read_text()) if cfg.exists() else {}
    return Settings(**(data or {}), config_dir=cfg.parent)
