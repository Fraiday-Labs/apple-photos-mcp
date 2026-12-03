from pathlib import Path

import pytest
from ids import P
from pydantic import ValidationError

from apple_photos_mcp.models import PhotoRecord
from apple_photos_mcp.settings import load_settings

REPO = Path(__file__).resolve().parents[1]


def test_missing_config_means_defaults(tmp_path):
    s = load_settings(tmp_path / "nope.yaml")
    assert s.source_album is None and s.include_shared is False and s.max_long_edge == 1568
    assert s.places_path == tmp_path / "places.yaml"


def test_config_overrides(tmp_path):
    (tmp_path / "config.yaml").write_text("timezone: Europe/Paris\nmy_devices: [iPhone 16]\n")
    s = load_settings(tmp_path / "config.yaml")
    assert s.timezone == "Europe/Paris" and s.my_devices == ["iPhone 16"]


def test_typos_in_config_fail_loudly(tmp_path):
    (tmp_path / "config.yaml").write_text("my_device: [iPhone 16]\n")
    with pytest.raises(ValidationError):
        load_settings(tmp_path / "config.yaml")


def test_example_config_is_valid():
    load_settings(REPO / "config.example.yaml")


def test_naive_timestamp_rejected():
    with pytest.raises(ValidationError):
        PhotoRecord(photo_id=P(1), created_at="2026-11-28T10:00:00")


def test_fake_export_writes_jpeg(provider, tmp_path):
    out = provider.export_original(P(1), tmp_path)
    assert out.exists() and out.suffix == ".jpg"
