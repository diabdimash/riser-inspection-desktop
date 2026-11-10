"""State derivations for the Reports tab.

Each function takes an :class:`AppState` and returns plain ``list[dict]``
rows ready to render. No I/O beyond reading project files (extraction
JSON, joint dirs); no NiceGUI imports; no HTML.

Used by:

* The Reports tab views to populate the alerts panel, joints rollup,
  and activity feed.
* :func:`services.reports.write_excel_report` to fill the Excel sheets.

Keeping these pure functions in services lets us test them without
spinning up the UI, and lets the export and the live view share a
single source of truth on what counts as an alert / what joints are
considered "extracted" / etc.

File naming convention used by these collectors:

* ``EXTRACT_<short>.json``  — extraction state per joint
* ``MERIT_<short>.json``    — Merit upload marker (timestamp, inspection_id)
* ``<TYPE>_<short>.xlsx``   — generated sheets (TYPE in {BOX, PIN, MAIN_TUBE})

Path resolution goes through :mod:`lib.output_paths` so both the new
layout (technical/ + spreadsheets/ subfolders) and the legacy flat
layout are recognized.
"""

import json
import logging
from datetime import datetime

from ..state import AppState
from ...output_paths import (
    extract_json_read_path,
    merit_json_read_path,
    xlsx_files as _xlsx_files,
)

logger = logging.getLogger(__name__)


def collect_all_findings(state: AppState) -> list:
    """Cond 4 and higher findings, grouped by joint.

    Used for the 'Findings by Joint' section of the Excel report.
    Filters out cond 0/1/2/3 — only cond 4 (re-inspect) and cond 5
    (replace) make it into the report.

    Sort order is (joint asc, condition desc, component asc) so the
    worst finding sits at the top of each joint's section. Dedup by
    (joint, component, condition, photo) drops exact duplicates while
    preserving distinct photo sources for the same component/cond.
    """
    if not state.project:
        return []
    from ...notation import resolve_component, describe_finding, parse_finding
    from ...models import get_spec

    # Use the project's model so FT-H-specific vocabulary (DPG, etc.)
    # renders correctly in the report.
    spec = get_spec(state.project.riser_model)

    rows = []
    out = state.project.output_dir
    if not out.exists():
        return rows

    for d in sorted(out.iterdir()):
        if not d.is_dir():
            continue
        ex = extract_json_read_path(out, d.name)
        if not ex.exists():
            continue
        try:
            data = json.loads(ex.read_text(encoding="utf-8"))
        except Exception:
            continue

        for p in data.get("photos", []):
            photo_filename = p.get("filename") or ""
            findings = (p.get("extraction") or {}).get("findings", []) or []
            for f in findings:
                try:
                    cond = int(f.get("condition") or 0)
                except Exception:
                    cond = 0
                if cond < 4:
                    continue  # report only cond 4 and higher
                comp_name = spec.components.get(
                    resolve_component(f.get("component", ""), spec),
                    f.get("component") or "?"
                )
                raw = f.get("raw_text") or f.get("component", "")
                note = ""
                try:
                    parsed = parse_finding(raw, spec=spec) if raw else None
                    if parsed:
                        note = describe_finding(parsed, spec=spec)
                except Exception:
                    pass
                if not note:
                    note = f"Condition {cond} on {comp_name}"
                rows.append({
                    "joint": d.name,
                    "component": comp_name,
                    "condition": cond,
                    "note": note,
                    "photo": photo_filename,
                })

    # Dedup by (joint, component, condition, photo) — preserves distinct
    # photo sources for the same component/cond combination
    seen = set()
    uniq = []
    for r in rows:
        key = (r["joint"], r["component"], r["condition"], r["photo"])
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    uniq.sort(key=lambda r: (r["joint"], -r["condition"], r["component"]))
    return uniq


def collect_alerts(state: AppState) -> list:
    """Scan all extractions for cond 4 / 5 findings.

    Each alert dict carries the originating photo's filename so the
    Reports tab can offer a 'View photo' button. The photo path is
    relative to project_root/<short>/.
    """
    if not state.project:
        return []
    from ...notation import resolve_component, describe_finding, parse_finding
    from ...models import get_spec

    spec = get_spec(state.project.riser_model)

    alerts = []
    out = state.project.output_dir
    if not out.exists():
        return alerts

    for d in sorted(out.iterdir()):
        if not d.is_dir():
            continue
        ex = extract_json_read_path(out, d.name)
        if not ex.exists():
            continue
        try:
            data = json.loads(ex.read_text(encoding="utf-8"))
        except Exception:
            continue

        for p in data.get("photos", []):
            photo_filename = p.get("filename") or ""
            findings = (p.get("extraction") or {}).get("findings", []) or []
            for f in findings:
                try:
                    cond = int(f.get("condition") or 0)
                except Exception:
                    cond = 0
                if cond >= 4:
                    raw = f.get("raw_text") or f.get("component", "")
                    comp_name = spec.components.get(
                        resolve_component(f.get("component", ""), spec),
                        f.get("component") or "?"
                    )
                    note = ""
                    try:
                        parsed = parse_finding(raw, spec=spec) if raw else None
                        if parsed:
                            note = describe_finding(parsed, spec=spec)
                    except Exception:
                        pass
                    if not note:
                        note = f"Condition {cond} on {comp_name}"
                    alerts.append({
                        "joint": d.name,
                        "component": comp_name,
                        "condition": cond,
                        "note": note[:160],
                        "photo": photo_filename,
                    })

    # de-dup by (joint, component, condition, photo)
    seen = set()
    uniq = []
    for a in alerts:
        key = (a["joint"], a["component"], a["condition"], a["photo"])
        if key not in seen:
            seen.add(key)
            uniq.append(a)
    uniq.sort(key=lambda a: (-a["condition"], a["joint"]))
    return uniq


def collect_joints(state: AppState) -> list:
    """Per-joint summary for the Excel report's Joints sheet.

    Returns one dict per joint with:
      ``joint, serial, status, sheets, worst, inspectors`` — as before;
      ``pin_by``  — distinct signatures on pin-side photos (PIN/RH PIN);
      ``box_by``  — distinct signatures on box-side photos (BOX/RH BOX);
      ``present_types`` — extracted photo types present (for side state);
      ``photos_received`` — source images that have arrived for the joint
                            (independent of whether they're extracted).

    ``worst`` is the highest finding condition across the joint (0 if
    none). Signature lists are in first-seen order; empty when no photo
    carries a signature.
    """
    if not state.project:
        return []
    proj = state.project
    out = proj.output_dir
    pin_set = {"PIN", "RH PIN"}
    box_set = {"BOX", "RH BOX"}
    rows = []
    for short in sorted(proj.joint_dict.keys()):
        d = out / short
        sheets = 0
        worst = 0
        signatures = []   # distinct overall, first-seen order
        pin_by = []       # distinct signatures on pin-side photos
        box_by = []       # distinct signatures on box-side photos
        types = []        # extracted photo types present
        if d.is_dir():
            sheets = len(_xlsx_files(out, short))
            ex = extract_json_read_path(out, short)
            if ex.exists():
                try:
                    data = json.loads(ex.read_text(encoding="utf-8"))
                    for p in data.get("photos", []):
                        ex_data = p.get("extraction") or {}
                        ptype = (p.get("type") or "").upper()
                        if ptype:
                            types.append(ptype)
                        for f in ex_data.get("findings", []):
                            try:
                                worst = max(worst,
                                            int(f.get("condition") or 0))
                            except Exception:
                                pass
                        sig = ex_data.get("signature")
                        if sig:
                            if sig not in signatures:
                                signatures.append(sig)
                            if ptype in pin_set and sig not in pin_by:
                                pin_by.append(sig)
                            elif ptype in box_set and sig not in box_by:
                                box_by.append(sig)
                except Exception:
                    pass
        # Photos received = source images present for the joint, whether
        # or not they've been extracted yet. Read from the cached detail
        # record (warmed by prime) rather than scandir-ing Drive again
        # per joint — keeps report generation off the slow path.
        photos_received = state.detail_of(short).get("photo_count", 0)
        serial, _ = proj.lookup_serial_or_warn(short)
        rows.append({
            "joint": short,
            "serial": serial or "",
            "status": state.status_of(short),
            "sheets": sheets,
            "worst": worst,
            "inspectors": signatures,
            "pin_by": pin_by,
            "box_by": box_by,
            "present_types": types,
            "photos_received": photos_received,
        })
    return rows


def collect_activity(state: AppState) -> list:
    """Filesystem-derived activity log, newest first.

    Returns ``[{ts, joint, msg}]`` rows reconstructed from file mtimes:
    Merit upload markers, generated xlsx files, extraction JSONs.
    """
    if not state.project:
        return []
    out = state.project.output_dir
    events = []
    if out.exists():
        for d in out.iterdir():
            if not d.is_dir():
                continue
            short = d.name
            mfile = merit_json_read_path(out, short)
            if mfile.exists():
                events.append({
                    "ts": datetime.fromtimestamp(mfile.stat().st_mtime)
                          .strftime("%Y-%m-%d %H:%M"),
                    "joint": short,
                    "msg": "Uploaded to Merit",
                })
            xlsxs = _xlsx_files(out, short)
            if xlsxs:
                t = max(f.stat().st_mtime for f in xlsxs)
                events.append({
                    "ts": datetime.fromtimestamp(t).strftime(
                        "%Y-%m-%d %H:%M"),
                    "joint": short,
                    "msg": f"Generated {len(xlsxs)} sheet(s)",
                })
            ex = extract_json_read_path(out, short)
            if ex.exists():
                events.append({
                    "ts": datetime.fromtimestamp(
                        ex.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                    "joint": short,
                    "msg": "Extracted",
                })
    events.sort(key=lambda x: x["ts"], reverse=True)
    return events