"""Persistence — write joint state to disk and read it back.

We persist extractions as ``EXTRACT_<short>.json`` in the joint's
output directory. The serialised form holds every photo's filename,
type, error string (if any), and a flat snapshot of its
:class:`Extraction` (joint number, photo type, RFID flag, warnings,
findings). PIL images are NOT serialised — on load we re-open the
original photo file from disk.

Schema versions
~~~~~~~~~~~~~~~
Each finding is saved as a structured dict (Tier 2). Old v1 files
held only ``component``, ``condition`` and ``raw_text`` per finding;
the structured ``clauses`` array (zones / location / IW-OW / per-
clause condition / note) had to be recovered by re-parsing
``raw_text`` on load. That re-parse path discarded the vision
model's interpretation when raw_text was hard for the parser
(e.g. "#2" written verbatim while ``component`` was "H2").

Schema v2 saves the full ``clauses`` array plus the ``is_riser_guard``
flag, so :func:`load_extraction` rebuilds Findings without re-parsing.
The vision model's interpretation now survives a save/reload cycle —
both for UI display and for sheet generation.

Schema v3 (current) adds a top-level ``riser_model`` field recording
which model spec the extraction was made against ("HMF" or "FTH").
This matters for backwards compatibility when a project's model
changes between extractions: a v1 fall-back re-parse must use the
SAVED model's spec so model-specific vocabulary like FT-H's DPG
location qualifier is recognised even if the project metadata has
since switched to a different model.

Old v1 files (no ``clauses`` key per finding) still load via the
legacy fall-back: re-parse raw_text. Files lacking ``riser_model``
or with ``schema_version < 3`` default to "HMF" — the historical
model when no other models existed. The first save after a load
upgrades the file to v3 transparently.

This split lets the rest of the app work with rich Python objects
(PIL images, Extraction dataclasses) at runtime while disk persistence
stays a small pure-Python operation independent of the UI.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image

from ...domain import Extraction, Finding, DamageClause
from ...notation import parse_finding

from .app_state import AppState

logger = logging.getLogger(__name__)


# Schema versions:
#   v1 — implicit; component+condition+raw_text per finding
#   v2 — adds structured ``clauses`` array per finding, ``is_riser_guard``
#   v3 — adds top-level ``riser_model`` ("HMF" or "FTH")
#   v4 — adds per-photo ``signature`` field (inspector initials, e.g. "DA").
#        Older files load with signature=None; the first save after a
#        load upgrades the file to v4 transparently.
#   v5 — adds per-photo source fingerprint ``size`` + ``mtime`` (seconds,
#        int). Lets an incremental re-extract tell an already-processed
#        photo (skip) from one replaced in place (re-extract). Older
#        files load with size=mtime=None; until a photo is next
#        extracted, replacement can't be auto-detected for it.
#   v6 — adds per-photo ``extracted_at`` (ISO timestamp of when THAT
#        photo's extraction was produced). Lets the review UI flag photos
#        that arrived after the last sheet generation ("new — review
#        these") vs ones already reviewed. Older files load with
#        extracted_at=None, which is treated as "already reviewed" (it
#        predates this feature), so only freshly-extracted photos are
#        ever flagged new.
EXTRACT_JSON_SCHEMA_VERSION = 6


def _serialize_clause(c: DamageClause) -> dict:
    """Turn a DamageClause into a plain dict for JSON.

    Optional fields are dropped when empty/None to keep the JSON
    compact and human-readable. The full set of fields the loader
    can read is: damage, condition, location, iw_ow, zones, note.
    """
    out = {"damage": c.damage, "condition": c.condition}
    if c.location is not None:
        out["location"] = c.location
    if c.iw_ow is not None:
        out["iw_ow"] = c.iw_ow
    if c.zones:
        out["zones"] = list(c.zones)
    if c.note:
        out["note"] = c.note
    return out


def _serialize_finding(f: Finding) -> dict:
    """Turn a Finding into a plain dict for JSON.

    Includes the structured clauses (Tier 2) plus any dynamic
    attributes (_is_riser_guard) that aren't part of the dataclass
    but need to round-trip.
    """
    out = {
        "component": f.component,
        "condition": f.condition,
        "raw_text": f.raw_text,
        "clauses": [_serialize_clause(c) for c in (f.clauses or [])],
    }
    if f.warnings:
        out["warnings"] = list(f.warnings)
    if getattr(f, "_is_riser_guard", False):
        out["is_riser_guard"] = True
    if getattr(f, "_not_installed", False):
        out["not_installed"] = True
    if getattr(f, "_empty_mt_marker", False):
        out["empty_mt_marker"] = True
    return out


def _deserialize_clause(cd: dict) -> DamageClause:
    """Rebuild a DamageClause from a dict written by _serialize_clause.

    Tolerant of missing optional fields (zones, location, iw_ow,
    note may all be absent in compact JSON).
    """
    return DamageClause(
        damage=cd.get("damage", "") or "",
        location=cd.get("location"),
        iw_ow=cd.get("iw_ow"),
        zones=list(cd.get("zones", []) or []),
        condition=cd.get("condition"),
        note=cd.get("note", "") or "",
    )


def _deserialize_finding(fd: dict, spec=None) -> Finding:
    """Rebuild a Finding from a dict written by _serialize_finding.

    Used on the schema-v2 load path where saved findings have a
    full ``clauses`` array. Restores the dynamic attributes
    (_is_riser_guard, _not_installed, _empty_mt_marker).

    These flags are a pure function of the raw marking, so we also
    RE-DERIVE them from ``raw_text`` — this heals findings saved by an
    older build that didn't persist them (e.g. an "NA / not installed"
    finding that would otherwise reload as a plain "Condition ?" line).
    Saved flags are honored too; we only ever set a flag True, never
    clear one, so edits are never overridden.
    """
    f = Finding(
        component=fd.get("component", "") or "",
        condition=fd.get("condition"),
        clauses=[_deserialize_clause(c) for c in (fd.get("clauses") or [])],
        raw_text=fd.get("raw_text", "") or "",
        warnings=list(fd.get("warnings", []) or []),
    )
    # Re-derive flags from the raw marking (authoritative for the
    # marking's nature; recovers flags missing from older saves).
    raw = f.raw_text or ""
    if raw:
        try:
            pf = parse_finding(raw, spec=spec)
            pf = pf[0] if isinstance(pf, tuple) else pf
            if getattr(pf, "_not_installed", False):
                f._not_installed = True
            if getattr(pf, "_empty_mt_marker", False):
                f._empty_mt_marker = True
            if getattr(pf, "_is_riser_guard", False):
                f._is_riser_guard = True
        except Exception:
            pass
    # Honor explicitly-saved flags (forward compat with new saves).
    if fd.get("is_riser_guard"):
        f._is_riser_guard = True
    if fd.get("not_installed"):
        f._not_installed = True
    if fd.get("empty_mt_marker"):
        f._empty_mt_marker = True
    return f


def _normalize_model_for_save(name) -> str:
    """Canonicalize a model identifier for saving in JSON.

    Strips whitespace/dashes, uppercases. "FT-H" / "fth" / " ft-h " all
    become "FTH". Unknown or missing input falls back to "HMF" (the
    historical default — every extraction before FT-H was HMF).
    """
    if not name:
        return "HMF"
    key = "".join(str(name).split()).replace("-", "").upper()
    if key in ("HMF", "FTH"):
        return key
    # An unknown value gets recorded verbatim so QA can see what was
    # passed — but the model spec layer will reject it on load.
    return str(name)


# Box and Pin are each inspected by a single person, so a signature on
# any photo of a side applies to that whole side.
_BOX_SIDE_TYPES = {"BOX", "RH BOX"}
_PIN_SIDE_TYPES = {"PIN", "RH PIN"}


def propagate_side_signatures(photos: list) -> list:
    """Share one inspector's signature across each side's photos.

    One side (Box or Pin) is always inspected by one person, so an
    inspector need not re-write their signature on every photo of that
    side. For each side -- Box (BOX / RH BOX) and Pin (PIN / RH PIN) --
    if any photo carries a signature it is copied onto that side's
    photos that have none, and the now-resolved "no signature" warning
    is dropped from them. Photos that already carry a signature are
    never overwritten, and signatures never cross between sides.
    """
    for side in (_BOX_SIDE_TYPES, _PIN_SIDE_TYPES):
        side_photos = [p for p in photos
                       if (p.get("type") or "").upper() in side]
        sig = None
        for p in side_photos:
            ex = p.get("extraction")
            s = getattr(ex, "signature", None) if ex else None
            if s:
                sig = s
                break
        if not sig:
            continue
        for p in side_photos:
            ex = p.get("extraction")
            if ex is None or getattr(ex, "signature", None):
                continue
            ex.signature = sig
            if ex.warnings:
                ex.warnings = [w for w in ex.warnings
                               if "no inspector signature"
                               not in str(w).lower()]
    return photos


def save_extraction(project, short: str, photos: list):
    """Serialise ``photos`` to ``EXTRACT_<short>.json`` in the joint's
    technical/ subfolder.

    Schema v3: each finding includes the full structured ``clauses``
    array, and the file records ``riser_model`` (the project's model
    at save time). :func:`load_extraction` uses ``riser_model`` to
    pick the correct spec for any v1-fallback re-parses, so
    model-specific vocabulary like FT-H's DPG survives a reload.

    Path: ``output_dir/<short>/technical/EXTRACT_<short>.json``.
    The technical/ subdirectory is created if missing.

    Each photo's PIL image is dropped (we re-open from disk on load).
    """
    from ...output_paths import extract_json_write_path
    target = extract_json_write_path(project.output_dir, short)
    target.parent.mkdir(parents=True, exist_ok=True)

    # One inspector per side: fill any missing per-photo signature
    # from that side's other photo before persisting.
    propagate_side_signatures(photos)

    # The project always has a riser_model in v3+, but be defensive —
    # legacy projects without that attribute default to HMF (the only
    # model that existed before FT-H landed).
    riser_model = _normalize_model_for_save(
        getattr(project, "riser_model", None)
    )

    data = {
        "joint": short,
        "extracted_at": datetime.now().isoformat(),
        "schema_version": EXTRACT_JSON_SCHEMA_VERSION,
        "riser_model": riser_model,
        "photos": [],
    }
    src_root = getattr(project, "project_root", None)
    for p in photos:
        # Preview-only photos (newly-arrived source files shown in review
        # but not yet extracted) must never be written to EXTRACT — doing
        # so would make them look already-extracted and break new-photo
        # detection. They carry no extraction and are flagged ``pending``.
        if p.get("pending"):
            continue
        ex = p.get("extraction")
        pd = {
            "filename": p["filename"],
            "type": p["type"],
            "error": p.get("error"),
        }
        # Schema v5: source-file fingerprint so an incremental re-extract
        # can distinguish an already-processed photo (skip) from one that
        # was replaced in place (size/mtime differ → re-extract). mtime is
        # floored to whole seconds to avoid float jitter across a JSON
        # round-trip. A missing source (deleted after extraction) stores
        # nulls and is treated as "source missing" downstream.
        size = mtime = None
        if src_root is not None:
            try:
                stt = (Path(src_root) / short / p["filename"]).stat()
                size = stt.st_size
                mtime = int(stt.st_mtime)
            except OSError:
                pass
        pd["size"] = size
        pd["mtime"] = mtime
        # v6: preserve THIS photo's extraction timestamp exactly as it
        # is on the photo dict. Freshly-extracted photos carry a fresh
        # value; kept photos (incremental merge) carry whatever they had
        # (including None for legacy). We never generate it here, so a
        # re-save (e.g. a findings edit) can't make an old photo look new.
        pd["extracted_at"] = p.get("extracted_at")
        if ex:
            pd["extraction"] = {
                "joint_number": ex.joint_number,
                "photo_type": ex.photo_type,
                "rfid_present": ex.rfid_present,
                # Schema v4: inspector signature (initials like "DA").
                # None means no signature was extracted or set; older
                # v1/v2/v3 files load with signature=None automatically.
                "signature": getattr(ex, "signature", None),
                "warnings": ex.warnings or [],
                "findings": [_serialize_finding(f) for f in (ex.findings or [])],
            }
        data["photos"].append(pd)
    target.write_text(
        json.dumps(data, indent=2), encoding="utf-8"
    )
    logger.info("Saved extraction for joint %s", short)


def load_extraction(project, short: str) -> Optional[list]:
    """Read ``EXTRACT_<short>.json`` and rebuild a photos list.

    PIL images are re-opened from the source folder. Findings are
    rebuilt from the saved structured form (schema v2+) when
    ``clauses`` is present; for v1 files (legacy, no clauses) we
    fall back to ``parse_finding(raw_text)`` using the SAVED model's
    spec — not the project's current spec — so model-specific
    vocabulary (e.g. FT-H's DPG) parses correctly even if the
    project's model was changed after the extraction was saved.

    Returns ``None`` if the file doesn't exist, can't be parsed, or
    contains no photos so callers can distinguish "load failed" from
    "no extraction yet" with a single ``is None`` check.
    """
    from ...models import get_spec
    from ...output_paths import extract_json_read_path

    path = extract_json_read_path(project.output_dir, short)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    # Identify the model the extraction was MADE against (saved in v3+;
    # absent in v1 and v2 files, which all predate FT-H so HMF is the
    # historically correct default).
    saved_model = data.get("riser_model")
    if not saved_model:
        saved_model = "HMF"
    saved_model = _normalize_model_for_save(saved_model)

    project_model = _normalize_model_for_save(
        getattr(project, "riser_model", None)
    )

    # Try to resolve a spec for the saved model. If unknown (e.g.
    # someone hand-edited the JSON with a typo, or a future model that
    # this code doesn't know about), fall back to the project's spec
    # and emit a warning in the extraction so QA can investigate.
    # get_spec may either raise OR return None for unknown models,
    # depending on its implementation — handle both.
    spec_warning = None
    spec = None
    try:
        spec = get_spec(saved_model)
    except Exception:
        spec = None
    if spec is None:
        try:
            spec = get_spec(project_model)
        except Exception:
            spec = None
        spec_warning = (
            f"EXTRACT_{short}.json declares riser_model={saved_model!r} "
            f"which is not a known model; using the project's "
            f"{project_model!r} spec for re-parses."
        )

    # If the saved model and project model disagree, surface that as a
    # warning so the user knows the loaded data was extracted under
    # different rules. We still load it — refusing would be worse than
    # showing it with a clear flag. Re-extraction is the user's choice.
    model_mismatch_warning = None
    if (saved_model != project_model
            and saved_model in ("HMF", "FTH")
            and project_model in ("HMF", "FTH")):
        model_mismatch_warning = (
            f"This extraction was made with the {saved_model} model, "
            f"but the project is now configured for {project_model}. "
            f"The data is shown as it was extracted; re-extract this "
            f"joint if you want it interpreted under {project_model} rules."
        )

    joint_dir = project.project_root / short
    have_dir = joint_dir.is_dir()

    def open_photo(pd):
        img_path = joint_dir / pd["filename"] if have_dir else None
        if img_path and img_path.exists():
            try:
                img = Image.open(str(img_path))
                img.load()
                return img.copy()
            except Exception:
                pass
        return None

    # Several at a time: on Google Drive each photo is a download.
    from ...slow_io import parallel_map
    saved = data.get("photos", [])
    images = parallel_map(open_photo, saved)
    photos = []
    for pd, img in zip(saved, images):
        ex_data = pd.get("extraction")
        extraction = None
        if ex_data:
            findings = []
            for fd in ex_data.get("findings", []):
                try:
                    if "clauses" in fd:
                        # v2+ — structured form, no re-parse needed
                        findings.append(_deserialize_finding(fd, spec=spec))
                    else:
                        # v1 — fall back to re-parsing raw_text with
                        # the SAVED model's spec (preserves FT-H DPG
                        # etc. that would otherwise drop under HMF).
                        findings.append(parse_finding(
                            fd.get(
                                "raw_text",
                                f"{fd.get('component', '?')}-"
                                f"{fd.get('condition', 2)}#"
                            ),
                            spec=spec,
                        ))
                except Exception:
                    pass

            # Layer the model-related warnings onto the extraction.
            ex_warnings = list(ex_data.get("warnings", []))
            if spec_warning and spec_warning not in ex_warnings:
                ex_warnings.append(spec_warning)
            if model_mismatch_warning and model_mismatch_warning not in ex_warnings:
                ex_warnings.append(model_mismatch_warning)

            extraction = Extraction(
                joint_number=ex_data.get("joint_number"),
                photo_type=ex_data.get("photo_type"),
                rfid_present=ex_data.get("rfid_present"),
                # Schema v4 field. Older files (v1/v2/v3) lack this key
                # and load with signature=None — that's the right default
                # for pre-signature data.
                signature=ex_data.get("signature"),
                findings=findings,
                warnings=ex_warnings,
            )
        photos.append({
            "filename": pd["filename"], "image": img,
            "type": pd.get("type", "UNKNOWN"),
            "extraction": extraction, "error": pd.get("error"),
            # Schema v5 fingerprint (None for older files until re-saved).
            "size": pd.get("size"), "mtime": pd.get("mtime"),
            # Schema v6 extraction timestamp (None for older files —
            # treated as "already reviewed", never flagged new).
            "extracted_at": pd.get("extracted_at"),
        })
    # Heal files saved before side-signature sharing: an unsigned
    # photo inherits its side-mate's signature on load.
    if photos:
        propagate_side_signatures(photos)
    return photos if photos else None


def ensure_joint_loaded(state: AppState, short: str):
    """Lazy load — read ``EXTRACT_<short>.json`` if not already in memory.

    No-op if ``js.photos`` is already populated (which is the case
    after fresh extraction, or after a previous ensure_joint_loaded
    call). Returns the :class:`JointState` so callers can chain.
    """
    js = state.get_joint(short)
    if not js.photos and state.project:
        saved = load_extraction(state.project, short)
        if saved:
            js.photos = saved
    return js