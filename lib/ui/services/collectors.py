"""Lists of rows for the Reports tab and the Excel report, built from project files.

No UI code here, so the tab and the export always count things the same way.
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
    """Condition 4 and 5 findings for the report's Findings by Joint section.

    Sorted by joint, then worst first. Exact duplicates are dropped.
    """
    if not state.project:
        return []
    from ...notation import resolve_component, describe_finding, parse_finding
    from ...models import get_spec

    # project's model, so FT-H terms like DPG come out right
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

    # dedup, but keep the same finding from different photos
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
    """Condition 4 and 5 findings across all joints, worst first.

    Each one has the photo filename (in project_root/<short>/) for the View photo button.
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
    """One summary row per joint for the report's Joints sheet.

    worst is the highest condition (0 if none). pin_by and box_by are the
    signatures seen on each side. photos_received counts source photos,
    extracted or not.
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
        signatures = []
        pin_by = []
        box_by = []
        types = []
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
        # from the cache, so we don't list every folder on Drive again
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
    """Activity rows [{ts, joint, msg}] from file times, newest first."""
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