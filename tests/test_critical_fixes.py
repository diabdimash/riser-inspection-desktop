"""Checks for the fixes to the most serious bugs: sheets never left blank,
"not installed" never written as fit, LP markings without a condition,
templates found from any folder, and sheet failures reported as failures.
"""

from types import SimpleNamespace

import openpyxl
import pytest

from lib.domain import DamageClause, Extraction, Finding
from lib.joint import process_joint
from lib.notation import parse_finding
from lib.riser_model import get_riser_model
from lib.writer import read_filled_sheet

MODEL = "HMF"
SHORT = "J17"


def _extraction(photo_type, findings):
    return Extraction(joint_number=SHORT, rfid_present=True, photo_type=photo_type, findings=findings)


def _kill_line(condition=3, note=""):
    return Finding(
        component="K",
        condition=condition,
        clauses=[DamageClause(damage="Pit", zones=["A"], condition=condition, note=note)],
        raw_text=f"K-{condition}#",
    )


def _box_config():
    return get_riser_model(MODEL).config("Box")


# ---------------------------------------------------------------------------
# A failed write never leaves a blank sheet behind
# ---------------------------------------------------------------------------


def test_a_control_character_no_longer_blanks_the_sheet(tmp_path):
    result = process_joint(
        {"BOX": _extraction("BOX", [_kill_line(note="bad\x0bchar")])}, MODEL, tmp_path, SHORT
    )

    assert result.errors == []
    written = read_filled_sheet(tmp_path / f"BOX_{SHORT}.xlsx", _box_config())
    assert len(written.cell_values) > 0
    assert any("cannot store" in w for w in result.written[0].fill.warnings)


def test_a_failed_save_keeps_the_sheet_generated_before(tmp_path, monkeypatch):
    process_joint({"BOX": _extraction("BOX", [_kill_line(3)])}, MODEL, tmp_path, SHORT)
    sheet = tmp_path / f"BOX_{SHORT}.xlsx"
    before = sheet.read_bytes()

    def broken_save(self, filename):
        raise OSError("disk full")

    monkeypatch.setattr(openpyxl.Workbook, "save", broken_save)
    result = process_joint({"BOX": _extraction("BOX", [_kill_line(4)])}, MODEL, tmp_path, SHORT)

    assert result.errors  # reported, not hidden
    assert sheet.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == [sheet.name]  # no temp file left


# ---------------------------------------------------------------------------
# "Not installed" is not condition 2
# ---------------------------------------------------------------------------


def test_a_component_not_installed_is_not_written_as_fit(tmp_path):
    finding = parse_finding("B-NA")
    finding = finding[0] if isinstance(finding, tuple) else finding

    result = process_joint({"BOX": _extraction("BOX", [finding])}, MODEL, tmp_path, SHORT)

    cells = result.fills_by_type()["BOX"].cell_values
    booster = _box_config()["components"]["B"]
    assert cells.get(booster["overall"]) is None
    assert "not installed" in str(cells.get(booster["notes"])).lower()


# ---------------------------------------------------------------------------
# An LP marking without a condition no longer stops the sheet
# ---------------------------------------------------------------------------


def test_an_lp_marking_without_a_condition_still_builds_the_sheet(tmp_path):
    lp = Finding(
        component="LP",
        condition=None,
        clauses=[DamageClause(damage="Pit", zones=["A"], condition=None)],
        raw_text="LP- Pit A",
    )

    result = process_joint({"BOX": _extraction("BOX", [_kill_line(3), lp])}, MODEL, tmp_path, SHORT)

    assert result.errors == []
    assert (tmp_path / f"BOX_{SHORT}.xlsx").exists()


# ---------------------------------------------------------------------------
# Templates are found whichever folder the app is started from
# ---------------------------------------------------------------------------


def test_templates_are_found_from_another_folder(tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    result = process_joint({"BOX": _extraction("BOX", [_kill_line(3)])}, MODEL, tmp_path / "out", SHORT)

    assert result.errors == []


# ---------------------------------------------------------------------------
# Generating sheets: mixed-up photo types and failed sheets are failures
# ---------------------------------------------------------------------------


def _state(tmp_path, photos):
    from lib.ui.services import sheets

    project = SimpleNamespace(
        riser_model=MODEL,
        output_dir=tmp_path,
        lookup_serial_or_warn=lambda short: (short, None),
    )
    joint = SimpleNamespace(photos=photos)
    return sheets, SimpleNamespace(project=project), joint


def _photo(photo_type, extraction):
    return {"type": photo_type, "filename": f"{photo_type}.jpg", "extraction": extraction}


def test_two_photos_read_as_the_same_type_are_refused(tmp_path, monkeypatch):
    box = _extraction("BOX", [_kill_line(3)])
    sheets, state, joint = _state(tmp_path, [_photo("BOX", box), _photo("BOX", box)])
    monkeypatch.setattr(sheets, "ensure_joint_loaded", lambda state, short: joint)

    with pytest.raises(sheets.SheetGenerationError, match="2 photos detected as BOX"):
        sheets.generate_joint_sheets(state, SHORT)
    assert not (tmp_path / SHORT).exists()


def test_a_sheet_that_fails_is_reported_as_a_failure(tmp_path, monkeypatch):
    box = _extraction("BOX", [_kill_line(3)])
    sheets, state, joint = _state(tmp_path, [_photo("BOX", box)])
    monkeypatch.setattr(sheets, "ensure_joint_loaded", lambda state, short: joint)

    def broken_save(self, filename):
        raise OSError("disk full")

    monkeypatch.setattr(openpyxl.Workbook, "save", broken_save)

    with pytest.raises(sheets.SheetGenerationError, match="failed"):
        sheets.generate_joint_sheets(state, SHORT)
