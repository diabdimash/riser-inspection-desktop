"""Photo-set reconciliation for incremental extraction.

A joint is inspected over time: the pin side (``PIN`` + ``RH PIN``) may
arrive days before the box side (``BOX`` + ``RH BOX``). Re-running vision
on the whole folder every time is wasteful, so before extracting we
reconcile the folder against what's already in ``EXTRACT_<short>.json``
and process only what actually needs it.

This module is intentionally pure and cheap: it does ``stat`` calls and
set arithmetic, never opens an image and never calls the model. The
heavy work (vision) stays in the extract handlers, which consult the
plan produced here to decide which files to send.

Per-photo classification (see :func:`reconcile_photos`):

* ``new``      — file in the folder, not in EXTRACT                → extract
* ``changed``  — filename known but size/mtime differ (replaced)   → extract
* ``retry``    — known but its last extraction failed/:data:`UNKNOWN`→ extract
* ``ok``       — known, fingerprint matches, extraction succeeded  → keep
* ``ok-legacy``— known, no stored fingerprint (pre-v5), extraction
                 succeeded — kept, but replacement can't be detected
                 until it's next extracted and re-stamped            → keep
* ``missing``  — in EXTRACT but the source file is gone             → keep+flag

Completeness is defined on photo *types*, not a count: a joint is
complete when all of :data:`EXPECTED_TYPES` are present exactly once.
"""

import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# The four photo types every joint needs, across both sides. Shared by
# every riser model. Pin side = PIN + RH PIN, box side = BOX + RH BOX.
EXPECTED_TYPES = ("BOX", "PIN", "RH BOX", "RH PIN")

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")

# Types that don't count as a successful extraction of a real side.
_BAD_TYPES = (None, "", "ERROR", "UNKNOWN")


def _is_extracted_ok(photo: dict) -> bool:
    """True if this saved photo holds a usable extraction (succeeded and
    resolved to a real photo type, not ERROR/UNKNOWN)."""
    return (
        photo.get("extraction") is not None
        and (photo.get("type") or "").upper() not in ("ERROR", "UNKNOWN", "")
    )


def _fingerprint(path: Path):
    """(size, mtime_seconds) for a file, or None if it can't be stat'd.
    mtime is floored to whole seconds to match the stored form."""
    try:
        st = path.stat()
        return (st.st_size, int(st.st_mtime))
    except OSError:
        return None


def reconcile_photos(joint_dir: Path, saved_photos: list) -> dict:
    """Classify the folder's photos against the saved extraction.

    ``saved_photos`` is the list returned by ``load_extraction`` (each a
    dict with ``filename``, ``type``, ``extraction``, ``size``,
    ``mtime``); pass ``[]`` when nothing has been extracted yet.

    Returns a dict::

        {
          "to_extract": [Path, ...],   # new / changed / retry — send to vision
          "keep":       [photo, ...],  # saved dicts to retain as-is
          "missing":    [photo, ...],  # saved dicts whose source file is gone
          "states":     {filename: state_str},
        }

    ``keep`` and ``missing`` are the original saved photo dicts (images
    included, so callers don't reload them). ``to_extract`` is file
    paths for the photos that actually need the model.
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
            # Pre-v5 entry with no fingerprint: trust a good extraction
            # (can't prove it changed), retry a failed one.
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

    # Saved photos whose source file is no longer in the folder. We keep
    # the extraction (still valid for sheets/report) but flag it.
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


# ── Completeness (defined on photo types, not a count) ──────────────

def present_types(photos: list) -> set:
    """Set of EXPECTED_TYPES that have a successful extraction in
    ``photos``. Ignores ERROR/UNKNOWN and unexpected types."""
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
    """True when all four expected types are present (one good
    extraction each)."""
    return not missing_types(photos)


# Variants that work directly on a set/list of already-known present
# types (e.g. the ``present_types`` the detail cache stores), so callers
# that already have the types don't need to re-derive them from photos.

def complete_from_types(types) -> bool:
    """True when ``types`` covers all of EXPECTED_TYPES."""
    return set(EXPECTED_TYPES) <= set(t.upper() for t in (types or []))


def missing_from_types(types) -> set:
    """EXPECTED_TYPES not present in ``types``."""
    return set(EXPECTED_TYPES) - set(t.upper() for t in (types or []))


# Side grouping — a joint has two physical sides, each made of two
# photo types. This is what the UI shows ("box side pending").
PIN_SIDE = ("PIN", "RH PIN")
BOX_SIDE = ("BOX", "RH BOX")


def side_progress(types):
    """Return ``(pin_done, box_done, complete)`` for a set/list of
    present types. A side is done only when BOTH its photo types are
    present (pin = PIN + RH PIN, box = BOX + RH BOX)."""
    s = {t.upper() for t in (types or [])}
    pin = all(t in s for t in PIN_SIDE)
    box = all(t in s for t in BOX_SIDE)
    return pin, box, (pin and box)


def pending_label(types) -> str:
    """Short human label for what a partially-extracted joint is waiting
    on, or ``""`` when it's complete or hasn't been started at all.
    Used for the rail/dashboard partial markers and their tooltips."""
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


# ── New-vs-already-reviewed (per-photo) ─────────────────────────────
#
# A photo is "new — needs review" when it was extracted AFTER the joint's
# sheets were last generated: it arrived since you finalized that side.
# Anchored on each photo's own ``extracted_at`` (written by us at
# extraction, immutable in the JSON — so a Drive re-sync can't make an
# old photo look new) versus the last sheet-generation time.
#
# Backward compatibility: a photo with no ``extracted_at`` (extracted
# under an older version, before this field existed) is NEVER flagged
# new — it's treated as already there/reviewed. So on an already-
# processed half joint, only the freshly-extracted second side lights up.

def parse_extracted_at(photo) -> "float | None":
    """Epoch seconds for a photo's ``extracted_at``, or None if absent or
    unparseable."""
    s = (photo or {}).get("extracted_at")
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).timestamp()
    except (ValueError, TypeError):
        return None


def is_new_photo(photo, last_generated_epoch) -> bool:
    """True if ``photo`` was extracted after the last sheet generation
    (so it arrived since the joint was finalized and needs review).

    Rules:
      * no ``last_generated_epoch`` (never generated) → nothing is "new"
        (there's no milestone to be since)
      * no ``extracted_at`` (legacy photo) → never new (already reviewed)
      * otherwise new iff extracted strictly after the last generation
    """
    if last_generated_epoch is None:
        return False
    ts = parse_extracted_at(photo)
    if ts is None:
        return False
    return ts > last_generated_epoch


def new_photo_count(photos, last_generated_epoch) -> int:
    """How many photos need review (new since last generation)."""
    return sum(1 for p in (photos or [])
               if is_new_photo(p, last_generated_epoch))


def type_issues(photos: list) -> list:
    """Human-readable warnings about the photo set that need a person's
    eyes: a type extracted more than once, or a type outside the
    expected four. Empty list means the set is clean.
    """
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