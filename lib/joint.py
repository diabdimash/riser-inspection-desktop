"""Turns one joint's extractions into its BOX / PIN / MAIN_TUBE sheets. No UI here.

Each sheet is written on its own, so a broken BOX template doesn't stop PIN or
MAIN_TUBE. Failures go into `JointSheets.errors` instead of raising.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .domain import Extraction, FillResult
from .fill import build_fill, build_rh_side_fill, build_maintube_fill
from .riser_model import get_riser_model, IncompleteRiserModel, UnknownRiserModel
from .writer import write_filled_sheet


@dataclass
class WrittenSheet:
    """A sheet that got written."""

    sheet_type: str
    """"BOX", "PIN", or "MAIN_TUBE"."""

    path: Path
    """Where the file landed."""

    fill: FillResult
    """The cell-coordinate map that was written. Kept so the caller's
    trace log can render what went into the sheet."""

    @property
    def cell_count(self) -> int:
        return len(self.fill.cell_values)

    @property
    def filename(self) -> str:
        return self.path.name


@dataclass
class JointSheets:
    """What got written for a joint, and what failed."""

    written: list = field(default_factory=list)
    """WrittenSheet entries, in BOX / PIN / MAIN_TUBE order."""

    errors: list = field(default_factory=list)
    """Per-sheet failures like "BOX: <message>". Errors plus some written sheets = partial success."""

    def fills_by_type(self) -> dict:
        """{"BOX": FillResult, ...} for the sheets that were written."""
        return {w.sheet_type: w.fill for w in self.written}

    def filenames(self) -> list:
        """Written file names, in order."""
        return [w.filename for w in self.written]


def process_joint(
    extractions_by_type: dict,
    model: str,
    out_dir: Path,
    short: str,
) -> JointSheets:
    """Build and write a joint's sheets into out_dir. Doesn't raise on a bad sheet.

    extractions_by_type is like {"BOX": ex, "RH BOX": ex, "PIN": ex, "RH PIN": ex}.
    RH BOX merges into BOX, RH PIN into PIN, and MAIN_TUBE is made if either RH exists.
    """
    result = JointSheets()

    # No sheet can be built without the model, so report it like any other error.
    try:
        riser_model = get_riser_model(model)
    except (UnknownRiserModel, IncompleteRiserModel) as e:
        result.errors.append(f"Riser model: {e}")
        return result

    box_cfg = riser_model.config("Box")
    pin_cfg = riser_model.config("Pin")
    mt_cfg = riser_model.config("MainTube")

    # BOX and PIN: build the side fill, lay that side's RH findings over it, write.
    for sheet_type, cfg, rh_type in (
        ("BOX", box_cfg, "RH BOX"),
        ("PIN", pin_cfg, "RH PIN"),
    ):
        if sheet_type not in extractions_by_type or not cfg:
            continue
        try:
            fill = build_fill(extractions_by_type[sheet_type], cfg)
            if rh_type in extractions_by_type:
                rh = build_rh_side_fill(extractions_by_type[rh_type], cfg)
                fill.cell_values.update(rh.cell_values)
            filename = f"{sheet_type}_{short}.xlsx"
            path = write_filled_sheet(
                cfg, fill, short, output_dir=out_dir, filename=filename
            )
            result.written.append(WrittenSheet(sheet_type, path, fill))
        except Exception as e:
            result.errors.append(f"{sheet_type}: {e}")

    if mt_cfg and (
        extractions_by_type.get("RH BOX") or extractions_by_type.get("RH PIN")
    ):
        try:
            fill = build_maintube_fill(
                extractions_by_type.get("RH BOX"),
                extractions_by_type.get("RH PIN"),
                mt_cfg,
            )
            filename = f"MAIN_TUBE_{short}.xlsx"
            path = write_filled_sheet(
                mt_cfg, fill, short, output_dir=out_dir, filename=filename
            )
            result.written.append(WrittenSheet("MAIN_TUBE", path, fill))
        except Exception as e:
            result.errors.append(f"MAIN_TUBE: {e}")

    return result
