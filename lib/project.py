"""Reads _config.xlsx: project info at the top, then a Short# -> Serial Number table."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict

import openpyxl


@dataclass
class ProjectConfig:
    """A loaded _config.xlsx."""
    config_path: Path
    project_code: str = ""
    riser_model: str = "HMF"
    client: str = ""
    rig: str = ""
    inspectors: list = field(default_factory=list)
    merit_site_id: str = ""

    # short number -> serial number
    joint_dict: Dict[str, str] = field(default_factory=dict)

    # the folder _config.xlsx sits in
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
        """Full serial for a short joint number, or None."""
        return self.joint_dict.get(str(short_number).strip())

    def lookup_serial_or_warn(self, short_number: str) -> tuple:
        """(serial, None), or (short_number, warning) if it isn't in the dictionary."""
        short = str(short_number).strip()
        serial = self.joint_dict.get(short)
        if serial:
            return serial, None
        return short, f"Joint '{short}' not found in dictionary"

    def validate(self) -> list:
        """List of warnings about missing config."""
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


# header labels, matched case-insensitively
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
    """Load a _config.xlsx. Raises FileNotFoundError if it's missing."""
    config_path = Path(config_path).resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    wb = openpyxl.load_workbook(str(config_path), data_only=True)
    ws = wb.active

    project = ProjectConfig(config_path=config_path)

    # header: key/value pairs somewhere in the first 12 rows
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

    # dictionary starts after a "Short#" / "Serial..." header row
    dict_start = None
    for row in range(1, ws.max_row + 1):
        cell_val = ws.cell(row=row, column=1).value
        if cell_val and str(cell_val).strip().lower() in ("short#", "short #", "short"):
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