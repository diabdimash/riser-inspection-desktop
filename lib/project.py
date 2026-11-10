"""Load project configuration and joint dictionary from _config.xlsx.

The config file has two sections:
    Header (rows 1-5): key-value pairs for project metadata
    Dictionary (row 7+): Short# → Serial Number mapping

Usage:
    project = load_project("/path/to/Google Drive/Rig_Alpha_2026/_config.xlsx")
    serial = project.lookup_serial("101")
    # → "RIS-2019-44603-HMF-A"
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict

import openpyxl


@dataclass
class ProjectConfig:
    """Loaded project configuration."""
    config_path: Path
    project_code: str = ""
    riser_model: str = "HMF"
    client: str = ""
    rig: str = ""
    inspectors: list = field(default_factory=list)
    merit_site_id: str = ""

    # Joint dictionary: short_number → serial_number
    joint_dict: Dict[str, str] = field(default_factory=dict)

    # Derived: the project root folder (parent of _config.xlsx)
    @property
    def project_root(self) -> Path:
        return self.config_path.parent

    @property
    def output_dir(self) -> Path:
        return self.project_root / "_output"

    @property
    def reports_dir(self) -> Path:
        return self.project_root / "_reports"

    def lookup_serial(self, short_number: str) -> Optional[str]:
        """Look up the full serial number for a short joint number.
        Returns None if not found.
        """
        return self.joint_dict.get(str(short_number).strip())

    def lookup_serial_or_warn(self, short_number: str) -> tuple:
        """Look up serial, return (serial, warning).
        If not found, returns (short_number, warning_message).
        """
        short = str(short_number).strip()
        serial = self.joint_dict.get(short)
        if serial:
            return serial, None
        return short, f"Joint '{short}' not found in dictionary"

    def validate(self) -> list:
        """Check config for issues. Returns list of warning strings."""
        warnings = []
        if not self.project_code:
            warnings.append("No project code set")
        if not self.riser_model:
            warnings.append("No riser model set")
        if not self.joint_dict:
            warnings.append("Joint dictionary is empty")
        if not self.inspectors:
            warnings.append("No inspectors listed")
        return warnings


# Header row labels (case-insensitive matching)
_HEADER_KEYS = {
    "project code": "project_code",
    "riser model": "riser_model",
    "client": "client",
    "rig": "rig",
    "inspectors": "inspectors",
    "inspector": "inspectors",
    "merit site id": "merit_site_id",
    "site id": "merit_site_id",
}


def load_project(config_path) -> ProjectConfig:
    """Load a ProjectConfig from a _config.xlsx file.

    Arguments:
        config_path: path to the _config.xlsx file

    Returns a ProjectConfig with project metadata and joint dictionary.
    Raises FileNotFoundError if the file doesn't exist.
    """
    config_path = Path(config_path).resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    wb = openpyxl.load_workbook(str(config_path), data_only=True)
    ws = wb.active

    project = ProjectConfig(config_path=config_path)

    # Read header section (scan first 12 rows for key-value pairs)
    for row in range(1, 13):
        label = ws.cell(row=row, column=1).value
        value = ws.cell(row=row, column=2).value
        if not label or not value:
            continue

        key = _HEADER_KEYS.get(str(label).strip().lower())
        if key == "inspectors":
            project.inspectors = [
                name.strip() for name in str(value).split(",")
                if name.strip()
            ]
        elif key:
            setattr(project, key, str(value).strip())

    # Find the dictionary header row (looks for "Short#" in column A)
    dict_start = None
    for row in range(1, ws.max_row + 1):
        cell_val = ws.cell(row=row, column=1).value
        if cell_val and str(cell_val).strip().lower() in ("short#", "short #", "short"):
            # Make sure column B also looks like a header
            col_b = ws.cell(row=row, column=2).value
            if col_b and "serial" in str(col_b).strip().lower():
                dict_start = row
                break

    if dict_start:
        row = dict_start + 1
        while row <= ws.max_row:
            short = ws.cell(row=row, column=1).value
            serial = ws.cell(row=row, column=2).value
            if short is None and serial is None:
                break
            if short is not None and serial is not None:
                project.joint_dict[str(short).strip()] = str(serial).strip()
            row += 1

    wb.close()
    return project