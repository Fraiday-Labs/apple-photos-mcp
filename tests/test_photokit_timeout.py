import time

import pytest

from apple_photos_mcp.providers.photokit_download import PhotoKitDownloadError, with_timeout


def test_returns_value_when_fast():
    assert with_timeout(lambda: 42, 1.0, "x") == 42


def test_stalled_download_fails_fast_instead_of_hanging():
    t0 = time.monotonic()
    with pytest.raises(PhotoKitDownloadError, match="retried next run"):
        with_timeout(lambda: time.sleep(5), 0.2, "x")
    assert time.monotonic() - t0 < 2  # didn't wait for the stuck worker


def test_errors_inside_pass_through():
    def boom():
        raise PhotoKitDownloadError("x", "asset not found")

    with pytest.raises(PhotoKitDownloadError, match="asset not found"):
        with_timeout(boom, 1.0, "x")
