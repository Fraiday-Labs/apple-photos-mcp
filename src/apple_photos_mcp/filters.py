"""Eligibility filters. Run on the Mac before any image leaves it."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .models import Excluded, ExclusionReason, PhotoRecord

DEFAULT_DOCUMENT_LABELS = frozenset({"document", "receipt", "handwriting"})
# Apple labels everything it spots in a frame. A living-room shot with a card on the table gets
# "Document" too. If any of these are present, the photo is kept and Claude's classifier decides.
DEFAULT_KEEP_LABELS = frozenset({"people", "person", "child", "baby", "adult", "crowd"})


class UnknownAlbumError(ValueError):
    """Raised when a requested source album does not exist. Fails loudly by design."""


def resolve_album(requested: str | None, known_albums: Iterable[str]) -> str | None:
    """Validate a source album name with an exact match. None means the whole library."""
    if requested is None:
        return None
    known = list(known_albums)
    if requested not in known:
        close = [a for a in known if a.lower() == requested.lower()]
        hint = f" Did you mean {close[0]!r}?" if close else ""
        raise UnknownAlbumError(f"Album {requested!r} not found in library.{hint}")
    return requested


def exclusion_reason(
    photo: PhotoRecord,
    document_labels: Iterable[str] = DEFAULT_DOCUMENT_LABELS,
    source_album: str | None = None,
    include_shared: bool = False,
    keep_labels: Iterable[str] = DEFAULT_KEEP_LABELS,
) -> ExclusionReason | None:
    if photo.is_in_trash:
        return ExclusionReason.TRASH
    if photo.is_hidden:
        return ExclusionReason.HIDDEN
    if not include_shared and photo.in_shared_album:
        return ExclusionReason.SHARED_ALBUM
    if not include_shared and photo.is_shared_with_you:
        return ExclusionReason.SHARED_WITH_YOU
    if photo.is_movie:
        return ExclusionReason.VIDEO
    if photo.is_screen_recording:
        return ExclusionReason.SCREEN_RECORDING
    if photo.is_screenshot:
        return ExclusionReason.SCREENSHOT
    labels = {label.lower() for label in photo.labels}
    if labels & {d.lower() for d in document_labels} and not labels & {
        k.lower() for k in keep_labels
    }:
        return ExclusionReason.DOCUMENT_LABEL
    if source_album is not None and source_album not in photo.albums:
        return ExclusionReason.NOT_IN_SOURCE_ALBUM
    return None


def split_eligible(
    photos: Sequence[PhotoRecord],
    document_labels: Iterable[str] = DEFAULT_DOCUMENT_LABELS,
    source_album: str | None = None,
    include_shared: bool = False,
    keep_labels: Iterable[str] = DEFAULT_KEEP_LABELS,
) -> tuple[list[PhotoRecord], list[Excluded]]:
    """Return (eligible sorted by (created_at, photo_id), excluded with reasons)."""
    labels = frozenset(document_labels)
    keep = frozenset(keep_labels)
    eligible: list[PhotoRecord] = []
    excluded: list[Excluded] = []
    for photo in photos:
        reason = exclusion_reason(photo, labels, source_album, include_shared, keep)
        if reason is None:
            eligible.append(photo)
        else:
            excluded.append(Excluded(photo_id=photo.photo_id, reason=reason))
    eligible.sort(key=lambda p: (p.created_at, p.photo_id))
    return eligible, excluded
