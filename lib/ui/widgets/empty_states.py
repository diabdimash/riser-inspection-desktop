"""Empty-state placeholders — what to show when there's nothing to show.

Each function returns an HTML block in the standard ``<div class="single-empty">``
shape: a large muted icon, a title, and a short subtitle. Consistent
shape across tabs so a new tab adopting an empty state automatically
gets the same visual rhythm.
"""

from ..theme.icons import (
    ICON_PHOTO_EMPTY, ICON_FINDINGS_EMPTY, ICON_FILE_EMPTY,
    ICON_CHECK_LARGE, ICON_ERROR,
)


def _wrap(icon: str, title: str, sub: str) -> str:
    return (
        '<div class="single-empty">'
        f'{icon}'
        f'<div class="single-empty-title">{title}</div>'
        f'<div class="single-empty-sub">{sub}</div>'
        '</div>'
    )


def no_photo_loaded(message: str | None = None) -> str:
    """No photo selected / loaded yet."""
    return _wrap(
        ICON_PHOTO_EMPTY,
        "No photo loaded",
        message or "Choose a photo on the left to begin.",
    )


def no_findings_yet(message: str | None = None) -> str:
    """Photo loaded, but extraction hasn't run."""
    return _wrap(
        ICON_FINDINGS_EMPTY,
        "Awaiting extraction",
        message or "Click Extract to read this photo's markings.",
    )


def no_findings_detected() -> str:
    """Extraction ran but found nothing — green check, friendly tone."""
    return _wrap(
        ICON_CHECK_LARGE,
        "No findings detected",
        "No visible component markings on this photo.",
    )


def no_files() -> str:
    """No files at all (e.g. empty project, no reports yet)."""
    return _wrap(
        ICON_FILE_EMPTY,
        "Nothing here yet",
        "Files will appear once they're generated.",
    )


def extraction_error(message: str) -> str:
    """Extraction failed — show the error message under a red icon."""
    sub = (message or "").strip()
    if len(sub) > 240:
        sub = sub[:237] + "…"
    return _wrap(
        ICON_ERROR,
        "Extraction failed",
        sub or "Unknown error.",
    )
