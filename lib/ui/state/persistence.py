"""Save extractions to EXTRACT_<short>.json and load them back.

Images aren't saved; we re-open the source photos on load. Old v1 files
have no clauses, so their findings get re-parsed from raw_text using the
model saved in the file (HMF if missing), not the project's current one.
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


# v1: component, condition, raw_text per finding
# v2: + clauses, is_riser_guard
# v3: + riser_model ("HMF" or "FTH")
# v4: + per-photo signature (inspector initials)
# v5: + per-photo size and mtime, to spot photos replaced in place
# v6: + per-photo extracted_at, to flag new photos (None counts as already reviewed)
# Older files still load; missing fields come back as None.
EXTRACT_JSON_SCHEMA_VERSION = 6


def _serialize_clause(c: DamageClause) -> dict:
    """DamageClause to a dict, skipping empty optional fields."""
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
    """Finding to a dict, including clauses and the extra _ flags."""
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
    """Dict back to a DamageClause; optional fields may be missing."""
    return DamageClause(
        damage=cd.get("damage", "") or "",
        location=cd.get("location"),
        iw_ow=cd.get("iw_ow"),
        zones=list(cd.get("zones", []) or []),
        condition=cd.get("condition"),
        note=cd.get("note", "") or "",
    )


def _deserialize_finding(fd: dict, spec=None) -> Finding:
    """Dict back to a Finding (v2+ files).

    The _ flags are also re-derived from raw_text, since older saves didn't
    store them. We only ever turn a flag on, never off.
    """
    f = Finding(
        component=fd.get("component", "") or "",
        condition=fd.get("condition"),
        clauses=[_deserialize_clause(c) for c in (fd.get("clauses") or [])],
        raw_text=fd.get("raw_text", "") or "",
        warnings=list(fd.get("warnings", []) or []),
    )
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
    if fd.get("is_riser_guard"):
        f._is_riser_guard = True
    if fd.get("not_installed"):
        f._not_installed = True
    if fd.get("empty_mt_marker"):
        f._empty_mt_marker = True
    return f


def _normalize_model_for_save(name) -> str:
    """Normalize a model name: "ft-h" becomes "FTH", empty becomes "HMF"."""
    if not name:
        return "HMF"
    key = "".join(str(name).split()).replace("-", "").upper()
    if key in ("HMF", "FTH"):
        return key
    # keep unknown names as-is so we can see what came in
    return str(name)


# One person inspects each side, so one signature covers the side.
_BOX_SIDE_TYPES = {"BOX", "RH BOX"}
_PIN_SIDE_TYPES = {"PIN", "RH PIN"}


def propagate_side_signatures(photos: list) -> list:
    """Copy a side's signature onto that side's unsigned photos.

    Also drops their "no signature" warning. Never overwrites a signature
    and never copies between Box and Pin.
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
    """Write photos to output_dir/<short>/technical/EXTRACT_<short>.json.

    Images aren't saved. The project's riser_model goes in the file.
    """
    from ...output_paths import extract_json_write_path
    target = extract_json_write_path(project.output_dir, short)
    target.parent.mkdir(parents=True, exist_ok=True)

    propagate_side_signatures(photos)

    # old projects may have no riser_model; that means HMF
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
        # Skip pending (not yet extracted) photos, or they'd look extracted
        # and new-photo detection breaks.
        if p.get("pending"):
            continue
        ex = p.get("extraction")
        pd = {
            "filename": p["filename"],
            "type": p["type"],
            "error": p.get("error"),
        }
        # Size and mtime let a re-extract spot a photo replaced in place.
        # mtime is whole seconds so it survives JSON exactly; None if the file is gone.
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
        # Copy extracted_at as-is, never set it here, or a plain re-save
        # (like a findings edit) would make old photos look new.
        pd["extracted_at"] = p.get("extracted_at")
        if ex:
            pd["extraction"] = {
                "joint_number": ex.joint_number,
                "photo_type": ex.photo_type,
                "rfid_present": ex.rfid_present,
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
    """Read EXTRACT_<short>.json back into a photos list, re-opening the images.

    v1 findings are re-parsed with the model saved in the file, so things
    like FT-H's DPG still parse after the project's model changes.
    Returns None if the file is missing, unreadable or has no photos.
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

    # model the extraction was made with; files before v3 are all HMF
    saved_model = data.get("riser_model")
    if not saved_model:
        saved_model = "HMF"
    saved_model = _normalize_model_for_save(saved_model)

    project_model = _normalize_model_for_save(
        getattr(project, "riser_model", None)
    )

    # Unknown saved model: use the project's spec and add a warning.
    # get_spec can raise or return None for unknown names, so handle both.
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

    # Saved and project model differ: still load it, but warn.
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
                        findings.append(_deserialize_finding(fd, spec=spec))
                    else:
                        # v1: re-parse raw_text with the saved model's spec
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

            ex_warnings = list(ex_data.get("warnings", []))
            if spec_warning and spec_warning not in ex_warnings:
                ex_warnings.append(spec_warning)
            if model_mismatch_warning and model_mismatch_warning not in ex_warnings:
                ex_warnings.append(model_mismatch_warning)

            extraction = Extraction(
                joint_number=ex_data.get("joint_number"),
                photo_type=ex_data.get("photo_type"),
                rfid_present=ex_data.get("rfid_present"),
                signature=ex_data.get("signature"),
                findings=findings,
                warnings=ex_warnings,
            )
        photos.append({
            "filename": pd["filename"], "image": img,
            "type": pd.get("type", "UNKNOWN"),
            "extraction": extraction, "error": pd.get("error"),
            "size": pd.get("size"), "mtime": pd.get("mtime"),
            "extracted_at": pd.get("extracted_at"),
        })
    # fixes up files saved before signatures were shared per side
    if photos:
        propagate_side_signatures(photos)
    return photos if photos else None


def ensure_joint_loaded(state: AppState, short: str):
    """Load the saved extraction if the joint has no photos in memory yet; returns the JointState."""
    js = state.get_joint(short)
    if not js.photos and state.project:
        saved = load_extraction(state.project, short)
        if saved:
            js.photos = saved
    return js