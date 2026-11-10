"""Sheet generation service.

Takes a joint's photos+extractions and writes BOX / PIN / MAIN_TUBE
Excel files to the project's output directory. Side-effects: writes
files to disk, invalidates the status cache, writes a trace log.

Output layout (per ``lib.output_paths``):

  output_dir/<short>/
    spreadsheets/                  ← inspector folder
      <short>_BOX.xlsx
      <short>_PIN.xlsx
      <short>_MAIN_TUBE.xlsx
      TRACE_<short>.html
    technical/                     ← system files
      TRACE_<short>.md

The function is sync — call it from a thread executor if you don't
want to block the UI thread (typical pattern: ``run_in_executor(None,
generate_joint_sheets, state, short)``).
"""

import logging
from datetime import datetime

from ...joint import process_joint
from ...output_paths import (
    xlsx_write_dir,
    trace_md_write_path,
    trace_html_write_path,
)

from ..state import ensure_joint_loaded
from ..state.reconcile import type_issues

logger = logging.getLogger(__name__)


class SheetGenerationError(Exception):
    """The sheets could not be built, or not all of them. The message says why."""


def generate_joint_sheets(state, short: str) -> str:
    """Generate Excel sheets for joint ``short``. Returns a human-readable
    status message describing what was written and any per-sheet errors.

    Walks the joint's loaded photos, groups extractions by photo type
    (BOX / PIN / RH BOX / RH PIN), then builds one Fill per template
    using the appropriate ``sheet_configs`` entry. RH-side findings get
    merged into the main BOX/PIN fill before writing.

    On success (even partial — at least one file written counts) it
    invalidates the status cache so the new sheets show up immediately.
    Trace log writes are best-effort: failures are swallowed because the
    user-visible artefact is the xlsx, not the trace.
    """
    js = ensure_joint_loaded(state, short)
    if not js.photos:
        return "No extraction data."

    # Two photos read as the same type would mean one is silently dropped
    # and possibly the wrong side's findings fill a sheet: refuse instead.
    issues = type_issues(js.photos)
    if issues:
        raise SheetGenerationError(
            f"{short}: sheets not built. " + "; ".join(issues)
            + ". Correct the photo types first."
        )

    model = state.project.riser_model
    ex_map = {}
    for p in js.photos:
        ex = p.get("extraction")
        if ex and p["type"] != "ERROR":
            ex_map[p["type"]] = ex

    out_dir = xlsx_write_dir(state.project.output_dir, short)
    out_dir.mkdir(parents=True, exist_ok=True)

    # The fill + write core lives in lib/joint.py — UI-free and testable.
    # Everything below (trace, cache invalidation, status message) is the
    # UI's own business and stays here.
    sheets = process_joint(ex_map, model, out_dir, short)

    files = sheets.filenames()
    errors = sheets.errors
    sheets_written = [(w.sheet_type, w.path, w.cell_count) for w in sheets.written]
    fills = sheets.fills_by_type()
    fills_by_type = {
        "BOX": fills.get("BOX"),
        "PIN": fills.get("PIN"),
        "MAIN_TUBE": fills.get("MAIN_TUBE"),
    }

    # Trace log — best-effort, failures don't matter to the user.
    # Writes both markdown (technical/) and HTML (spreadsheets/) so
    # inspectors can open the HTML directly while developers/QA can
    # grep the markdown.
    try:
        from .trace import write_trace, JointResult, PhotoResult
        result = JointResult(short)
        serial, _ = state.project.lookup_serial_or_warn(short)
        result.serial_number = serial
        result.riser_model = model
        result.processed_at = datetime.now()
        exbt = {}
        for p in js.photos:
            pr = PhotoResult(p["filename"])
            pr.photo_type = p["type"]
            pr.extraction = p.get("extraction")
            # Carry photo-level metadata into the trace so warnings
            # show up in the Photos table. Without this, pr.warnings
            # is always empty and a failed-photo's error message
            # vanishes silently. Sources:
            #   - p["warnings"]: list set by photo loaders (if any)
            #   - p["error"]:    string set when type=="ERROR"
            #   - p["rotation_degrees"]: int set by auto-rotate
            pr.warnings = list(p.get("warnings") or [])
            err = p.get("error")
            if err:
                pr.warnings.append(f"Error: {err}")
            pr.rotation_degrees = p.get("rotation_degrees", 0) or 0
            result.photos.append(pr)
            # Only include real extractions in the findings tables;
            # ERROR photos still appear in the Photos table above
            # but have no findings to render.
            if pr.extraction:
                exbt[p["type"]] = (pr, pr.extraction)
        md_path = trace_md_write_path(state.project.output_dir, short)
        html_path = trace_html_write_path(state.project.output_dir, short)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        write_trace(
            result,
            md_output_path=md_path,
            html_output_path=html_path,
            extractions_by_type=exbt,
            box_fill=fills_by_type["BOX"],
            pin_fill=fills_by_type["PIN"],
            mt_fill=fills_by_type["MAIN_TUBE"],
            sheets_written=sheets_written,
        )
    except Exception:
        logger.exception("Trace log write failed (non-fatal)")

    # Write boundary: invalidate so the new sheets show up in the
    # dashboard/rail status (and the "Sheets" / "Ready to upload" pill)
    # without waiting for a manual refresh.
    from ... import cache_bus
    cache_bus.invalidate(short)
    msg = f"Generated: {', '.join(files)}"
    if errors:
        # A sheet that failed is a failure, even if the others were
        # written: the caller must not report it as done.
        raise SheetGenerationError(
            f"{short}: " + (msg + " but " if files else "") + "failed: " + "; ".join(errors)
        )
    return msg