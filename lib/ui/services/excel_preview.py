"""Read condition and notes back from the generated sheets as plain rows.

For the full grid view see widgets.xlsx_grid.
"""

import logging
from pathlib import Path
from typing import List

from ...riser_model import get_riser_model

logger = logging.getLogger(__name__)


def get_excel_preview(out_dir: Path, short: str, model: str) -> List[dict]:
    """Return [{sheet, component, condition, notes}] from the BOX/PIN/MAIN_TUBE sheets.

    Notes are cut to 80 chars. Returns [] if there's nothing to read; never raises.
    """
    if not out_dir.exists():
        return []

    # bad model name: no preview, don't raise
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
