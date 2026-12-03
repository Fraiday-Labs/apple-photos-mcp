from pathlib import Path

import pytest

from apple_photos_mcp.providers import FakePhotoProvider

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def provider() -> FakePhotoProvider:
    return FakePhotoProvider.from_json(FIXTURES / "fake_library.json")
