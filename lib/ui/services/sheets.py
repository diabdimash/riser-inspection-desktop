"""Write a joint's BOX, PIN and MAIN_TUBE sheets plus the trace log.

Sheets and TRACE html go in spreadsheets/, the TRACE md in technical/.
It's blocking, so call it off the UI thread.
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
    """Some or all sheets weren't built; the message says why."""


def generate_joint_sheets(state, short: str) -> str:
    """Build the sheets for one joint and return a message saying what was written.

    Raises SheetGenerationError if any sheet failed. A failing trace log is
    only logged, the sheets are what matter.
    """
    js = ensure_joint_loaded(state, short)
    if not js.photos:
        return "No extraction data."

    # Two photos with the same type means one gets dropped, maybe onto the wrong sheet. Refuse.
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

    # Trace log, best effort. HTML for inspectors, markdown for us.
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
            # copy warnings and errors over so they show in the trace's Photos table
            pr.warnings = list(p.get("warnings") or [])
            err = p.get("error")
            if err:
                pr.warnings.append(f"Error: {err}")
            pr.rotation_degrees = p.get("rotation_degrees", 0) or 0
            result.photos.append(pr)
            # ERROR photos have no findings to list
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

    # so the new sheets show up in the status right away
    from ... import cache_bus
    cache_bus.invalidate(short)
    msg = f"Generated: {', '.join(files)}"
    if errors:
        # one failed sheet is a failure, even if the others got written
        raise SheetGenerationError(
            f"{short}: " + (msg + " but " if files else "") + "failed: " + "; ".join(errors)
        )
    return msg