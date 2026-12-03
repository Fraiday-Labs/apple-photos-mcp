"""Download an asset's original from iCloud via PhotoKit (PyObjC). macOS only.

Used instead of OSXPhotos' export because OSXPhotos silently skips iCloud-only assets when
PhotoKit refuses them ("missing: 1, error: 0"). Here Apple's error is surfaced as an exception
so a run can never claim full coverage while photos are quietly missing.

Read-only: PhotoKit image requests never modify the library.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

DEFAULT_TIMEOUT_S = 120.0

UTI_EXTENSIONS = {
    "public.heic": "heic",
    "public.heif": "heif",
    "public.jpeg": "jpg",
    "public.png": "png",
    "com.adobe.raw-image": "dng",
}


class PhotoKitDownloadError(RuntimeError):
    def __init__(
        self, photo_id: str, message: str, domain: str | None = None, code: int | None = None
    ):
        super().__init__(f"{photo_id}: {message}")
        self.photo_id = photo_id
        self.domain = domain
        self.code = code


def authorization_status() -> int:
    """PHAuthorizationStatus for read/write access. 3 = authorized."""
    import Photos

    return int(Photos.PHPhotoLibrary.authorizationStatusForAccessLevel_(2))


def with_timeout[T](fn: Callable[[], T], timeout_s: float, photo_id: str) -> T:
    """Run fn in a worker thread and give up after timeout_s.

    PhotoKit's synchronous request can wait forever when iCloud pauses downloads (for example on
    a phone hotspot or with low disk space). The stuck worker is abandoned, never awaited.
    """
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="photokit")
    future = pool.submit(fn)
    try:
        return future.result(timeout=timeout_s)
    except FutureTimeout:
        raise PhotoKitDownloadError(
            photo_id,
            f"iCloud download didn't finish within {timeout_s:.0f}s (iCloud may be paused: "
            "hotspot/low data mode, low disk space, or no network). It will be retried next run.",
        ) from None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def download_original(photo_id: str, dest_dir: Path, timeout_s: float = DEFAULT_TIMEOUT_S) -> Path:
    """Fetch the current version of `photo_id` (downloading from iCloud if needed) into dest_dir,
    giving up after timeout_s."""
    return with_timeout(lambda: _download(photo_id, dest_dir), timeout_s, photo_id)


def _download(photo_id: str, dest_dir: Path) -> Path:
    import Photos

    if authorization_status() != 3:
        raise PhotoKitDownloadError(photo_id, "Photos access not authorized for this app")

    fetch = Photos.PHAsset.fetchAssetsWithLocalIdentifiers_options_([f"{photo_id}/L0/001"], None)
    asset = fetch.firstObject()
    if asset is None:
        raise PhotoKitDownloadError(photo_id, "asset not found by PhotoKit")

    opts = Photos.PHImageRequestOptions.alloc().init()
    opts.setNetworkAccessAllowed_(True)
    opts.setSynchronous_(True)
    opts.setDeliveryMode_(Photos.PHImageRequestOptionsDeliveryModeHighQualityFormat)
    opts.setVersion_(Photos.PHImageRequestOptionsVersionCurrent)

    out: dict = {}

    def handler(data, uti, orientation, info):
        out["data"], out["uti"], out["info"] = data, uti, info

    manager = Photos.PHImageManager.defaultManager()
    manager.requestImageDataAndOrientationForAsset_options_resultHandler_(asset, opts, handler)

    info = out.get("info") or {}
    error = info.get("PHImageErrorKey")
    if error is not None:
        raise PhotoKitDownloadError(
            photo_id,
            f"PhotoKit error {error.domain()} {error.code()}",
            domain=str(error.domain()),
            code=int(error.code()),
        )
    data = out.get("data")
    if data is None:
        raise PhotoKitDownloadError(photo_id, "no image data returned")

    ext = UTI_EXTENSIONS.get(str(out.get("uti")), "img")
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / f"{photo_id}.{ext}"
    path.write_bytes(bytes(data))
    return path
