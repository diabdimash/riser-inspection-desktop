"""Excel preview — read back the per-component condition + notes from
generated sheets and return them as plain dict rows.

Used by views that want a quick summary of what's in the generated
xlsx files without doing a full grid render. The grid render lives in
``widgets.xlsx_grid`` — that's the visual one. This is the data one.
"""

import logging
from pathlib import Path
from typing import List

from ...riser_model import get_riser_model

logger = logging.getLogger(__name__)


def get_excel_preview(out_dir: Path, short: str, model: str) -> List[dict]:
    """Read generated Excel sheets in ``out_dir`` for joint ``short``
    and return preview rows: ``[{sheet, component, condition, notes}, …]``.

    Looks at three filenames per joint: ``BOX_<short>.xlsx``,
    ``PIN_<short>.xlsx``, ``MAIN_TUBE_<short>.xlsx``. For each existing
    file it walks the components defined in the riser model's
    ``sheet_configs`` and reads the ``overall`` (or ``condition``) and
    ``notes`` cells.

    Notes get truncated to 80 chars to stay tidy in summary tables.
    Returns ``[]`` when ``out_dir`` doesn't exist or no sheets are
    present — never raises.
    """
    if not out_dir.exists():
        return []

    # Resolved once for all three sheets. An unknown or half-registered
    # model yields no preview rather than raising — this function is
    # documented as never raising.
    try:
        riser_model = get_riser_model(model)
    except Exception:
        logger.warning("Excel preview skipped: unusable riser model %r", model)
        return []

    import openpyxl
    rows = []
    for stype in ("BOX", "PIN", "MAIN_TUBE"):
        xlsx = out_dir / f"{stype}_{short}.xlsx"
        if not xlsx.exists():
            continue
        cfg_key = {"BOX": "Box", "PIN": "Pin", "MAIN_TUBE": "MainTube"}[stype]
        cfg = riser_model.config(cfg_key)
        try:
            wb = openpyxl.load_workbook(str(xlsx), data_only=True)
            ws = wb[cfg["sheet_name"]]
            for cc, cd in cfg.get("components", {}).items():
                if not isinstance(cd, dict):
                    continue
                name = cd.get("name", cc)
                cell_c = cd.get("overall") or cd.get("condition")
                cell_n = cd.get("notes")
                cond = ws[cell_c].value if cell_c else ""
                notes = ws[cell_n].value if cell_n else ""
                notes_s = str(notes)[:80] if notes else ""
                rows.append({
                    "sheet": stype,
                    "component": name,
                    "condition": str(cond or ""),
                    "notes": notes_s,
                })
            wb.close()
        except Exception as e:
            logger.warning("Excel preview error for %s: %s", stype, e)
    return rows
