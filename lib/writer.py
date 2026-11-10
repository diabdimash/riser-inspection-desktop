"""Writes a FillResult into a copy of the sheet template, and reads it back.

Clean the templates first (break external links, drop stale named ranges), see README.
"""

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from .config import TEMPLATES_DIR, OUTPUT_DIR
from .domain import FillResult


def write_filled_sheet(
    config: dict,
    fill: FillResult,
    joint_number: Optional[str] = None,
    output_dir: Optional[Path] = None,
    filename: Optional[str] = None,
) -> Path:
    """Copy the template, write the cells, save. Returns the saved path.

    Without `filename` we make a timestamped name; without `output_dir` it goes to OUTPUT_DIR.
    """
    template_path = (TEMPLATES_DIR / config["template_file"]).resolve()
    if not template_path.exists():
        raise FileNotFoundError(
            f"Template not found: {template_path}. "
            f"Place the .xlsx file in the templates/ folder."
        )

    out_dir = Path(output_dir).resolve() if output_dir is not None else OUTPUT_DIR.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if filename:
        output_name = filename
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        joint = joint_number or "unknown"
        output_name = (
            f"{config['model']}_{config.get('side', 'X')}_{joint}_{timestamp}.xlsx"
        )
    output_path = out_dir / output_name

    # keep_links=False drops external links openpyxl can't round-trip (no-op on a cleaned template)
    wb = openpyxl.load_workbook(str(template_path), keep_links=False)
    ws = wb[config["sheet_name"]]

    write_errors = []
    for coord, value in fill.cell_values.items():
        if isinstance(value, str) and ILLEGAL_CHARACTERS_RE.search(value):
            # xlsx can't store control characters, strip them instead of losing the sheet
            value = ILLEGAL_CHARACTERS_RE.sub("", value)
            fill.warnings.append(f"{coord}: removed characters Excel cannot store")
        try:
            ws[coord] = value
        except Exception as e:
            write_errors.append(f"{coord}: {e}")

    # Save to a temp file and swap it in, so a failed save can't leave a blank sheet behind.
    fd, tmp_name = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
    os.close(fd)
    try:
        wb.save(tmp_name)
        wb.close()
        os.replace(tmp_name, output_path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise

    if write_errors:
        fill.warnings.extend(
            f"Could not write to {err}" for err in write_errors
        )

    return output_path


# --- Readback ---
# Merit upload reads the generated xlsx back, so edits made in Excel go up too.


def read_filled_sheet(xlsx_path: Path, config: dict) -> Optional[FillResult]:
    """Read every cell the config knows about back into a FillResult. None if no file or config."""
    if not xlsx_path.exists() or config is None:
        return None

    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    ws = wb[config["sheet_name"]]
    cell_values = {}

    for comp_code, comp_data in config.get("components", {}).items():
        if not isinstance(comp_data, dict):
            continue
        for key, val in comp_data.items():
            if key in ("name",):
                continue
            if isinstance(val, str) and _looks_like_cell(val):
                v = ws[val].value
                if v is not None:
                    cell_values[val] = v
            elif isinstance(val, dict):
                for zone, cell in val.items():
                    if isinstance(cell, str) and _looks_like_cell(cell):
                        v = ws[cell].value
                        if v is not None:
                            cell_values[cell] = v

    # meta fields (serial, RFID)
    meta = config.get("meta", {})
    for key, cell in meta.items():
        if isinstance(cell, str) and _looks_like_cell(cell):
            v = ws[cell].value
            if v is not None:
                cell_values[cell] = v

    wb.close()
    return FillResult(cell_values=cell_values)


def _looks_like_cell(s: str) -> bool:
    """Rough check for a cell ref like 'D22'."""
    if not s or len(s) < 2 or len(s) > 5:
        return False
    return s[0].isalpha() and s[-1].isdigit()