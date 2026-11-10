"""Work out which photos in a joint folder still need extracting.

The pin side often arrives days before the box side, so we only send new,
replaced or failed photos to the vision model. Just stat calls, no image reads.
A joint is complete when all four EXPECTED_TYPES are present.
"""

import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# The four photo types every joint needs, for every riser model.
EXPECTED_TYPES = ("BOX", "PIN", "RH BOX", "RH PIN")

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")

# Types that don't count as a successful extraction of a real side.
_BAD_TYPES = (None, "", "ERROR", "UNKNOWN")


def _is_extracted_ok(photo: dict) -> bool:
    """True if the photo has an extraction with a real type (not ERROR/UNKNOWN)."""
    return (
        photo.get("extraction") is not None
        and (photo.get("type") or "").upper() not in ("ERROR", "UNKNOWN", "")
    )


def _fingerprint(path: Path):
    """(size, whole-second mtime) like we store it, or None if stat fails."""
    try:
        st = path.stat()
        return (st.st_size, int(st.st_mtime))
    except OSError:
        return None


def reconcile_photos(joint_dir: Path, saved_photos: list) -> dict:
    """Compare the folder with the saved photos (from load_extraction, or []).

    Returns {to_extract: [Path], keep: [photo], missing: [photo], states}.
    States are new, changed, retry, ok, ok-legacy (no stored size/mtime)
    and missing. keep and missing are the saved dicts, images included.
    """
    saved_by_name = {p["filename"]: p for p in (saved_photos or [])}

    try:
        folder_files = sorted(
            f for f in joint_dir.iterdir()
            if f.is_file() and f.suffix.lower() in _IMAGE_EXTS
        )
    except (FileNotFoundError, NotADirectoryError):
        folder_files = []
    folder_names = {f.name for f in folder_files}

    to_extract: list = []
    keep: list = []
    states: dict = {}

    for f in folder_files:
        sp = saved_by_name.get(f.name)
        if sp is None:
            to_extract.append(f)
            states[f.name] = "new"
            continue

        stored_fp = (sp.get("size"), sp.get("mtime"))
        ok = _is_extracted_ok(sp)

        if stored_fp[0] is None or stored_fp[1] is None:
            # No size/mtime saved (old file): keep it if it worked, retry if not.
            if ok:
                keep.append(sp)
                states[f.name] = "ok-legacy"
            else:
                to_extract.append(f)
                states[f.name] = "retry"
            continue

        if _fingerprint(f) != stored_fp:
            to_extract.append(f)
            states[f.name] = "changed"
        elif not ok:
            to_extract.append(f)
            states[f.name] = "retry"
        else:
            keep.append(sp)
            states[f.name] = "ok"

    # Source file gone: keep the extraction (sheets still need it) but flag it.
    missing = []
    for name, sp in saved_by_name.items():
        if name not in folder_names:
            missing.append(sp)
            states[name] = "missing"

    return {
        "to_extract": to_extract,
        "keep": keep,
        "missing": missing,
        "states": states,
    }


# --- Completeness ---

def present_types(photos: list) -> set:
    """Expected types that have a good extraction in photos."""
    expected = set(EXPECTED_TYPES)
    out = set()
    for p in (photos or []):
        if not _is_extracted_ok(p):
            continue
        t = (p.get("type") or "").upper()
        if t in expected:
            out.add(t)
    return out


def missing_types(photos: list) -> set:
    """EXPECTED_TYPES not yet successfully extracted."""
    return set(EXPECTED_TYPES) - present_types(photos)


def is_complete(photos: list) -> bool:
    """True when all four expected types are present."""
    return not missing_types(photos)


# Same checks, for when you already have the list of types (like the cache does).

def complete_from_types(types) -> bool:
    """True when types covers all of EXPECTED_TYPES."""
    return set(EXPECTED_TYPES) <= set(t.upper() for t in (types or []))


def missing_from_types(types) -> set:
    """EXPECTED_TYPES not in types."""
    return set(EXPECTED_TYPES) - set(t.upper() for t in (types or []))


# Each side of a joint is two photo types.
PIN_SIDE = ("PIN", "RH PIN")
BOX_SIDE = ("BOX", "RH BOX")


def side_progress(types):
    """(pin_done, box_done, complete); a side is done when both its types are there."""
    s = {t.upper() for t in (types or [])}
    pin = all(t in s for t in PIN_SIDE)
    box = all(t in s for t in BOX_SIDE)
    return pin, box, (pin and box)


def pending_label(types) -> str:
    """What a half-done joint is waiting on, or "" if complete or not started."""
    s = {t.upper() for t in (types or [])}
    if not s:
        return ""
    pin, box, complete = side_progress(types)
    if complete:
        return ""
    if pin and not box:
        return "Box side pending"
    if box and not pin:
        return "Pin side pending"
    return "Both sides incomplete"


# --- New photos ---
# A photo is new if it was extracted after the sheets were last generated.
# We use our own extracted_at, not file times, so a Drive re-sync can't make
# old photos look new. No extracted_at (older files) means not new.

def parse_extracted_at(photo) -> "float | None":
    """extracted_at as epoch seconds, or None."""
    s = (photo or {}).get("extracted_at")
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).timestamp()
    except (ValueError, TypeError):
        return None


def is_new_photo(photo, last_generated_epoch) -> bool:
    """True if extracted after the last generation; never new if either time is missing."""
    if last_generated_epoch is None:
        return False
    ts = parse_extracted_at(photo)
    if ts is None:
        return False
    return ts > last_generated_epoch


def new_photo_count(photos, last_generated_epoch) -> int:
    """Number of new photos since the last generation."""
    return sum(1 for p in (photos or [])
               if is_new_photo(p, last_generated_epoch))


def type_issues(photos: list) -> list:
    """Warnings for duplicate or unexpected photo types; [] if fine."""
    issues = []
    expected = set(EXPECTED_TYPES)
    seen = {}
    for p in (photos or []):
        if not _is_extracted_ok(p):
            continue
        t = (p.get("type") or "").upper()
        seen[t] = seen.get(t, 0) + 1
    for t, n in seen.items():
        if t not in expected:
            issues.append(f"Unexpected photo type {t!r}")
        elif n > 1:
            issues.append(f"{n} photos detected as {t} — expected one")
    return issues