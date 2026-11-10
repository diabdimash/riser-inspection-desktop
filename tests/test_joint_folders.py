"""Creating joint folders from a project's _config.xlsx."""

import subprocess
import sys
from pathlib import Path

import openpyxl

from lib.joint_folders import create_joint_folders, plan_joint_folders
from lib.project import load_project

APP = Path(__file__).resolve().parent.parent


def _config(folder, shorts):
    """A minimal _config.xlsx: a header, then the Short# / Serial table."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"], ws["B1"] = "Project", "TEST-001"
    ws["A2"], ws["B2"] = "Riser model", "HMF"
    ws["A7"], ws["B7"] = "Short#", "Serial Number"
    for i, short in enumerate(shorts, start=8):
        ws.cell(row=i, column=1, value=short)
        ws.cell(row=i, column=2, value=f"SER-{short}")
    path = folder / "_config.xlsx"
    wb.save(path)
    return path


def test_missing_folders_are_planned_and_existing_ones_left_alone(tmp_path):
    (tmp_path / "101").mkdir()
    project = load_project(_config(tmp_path, ["101", "102", "PAR-117B"]))

    plan = plan_joint_folders(project)

    assert plan.to_create == ["102", "PAR-117B"]
    assert plan.existing == ["101"]
    assert not (tmp_path / "102").exists()  # planning creates nothing


def test_creating_makes_only_the_missing_folders(tmp_path):
    (tmp_path / "101").mkdir()
    (tmp_path / "101" / "photo.jpg").write_bytes(b"x")
    project = load_project(_config(tmp_path, ["101", "102"]))

    result = create_joint_folders(project)

    assert result.created == ["102"] and result.existing == ["101"]
    assert (tmp_path / "102").is_dir()
    assert (tmp_path / "101" / "photo.jpg").exists()  # untouched


def test_names_windows_refuses_are_reported_not_created(tmp_path):
    project = load_project(_config(tmp_path, ["101", "A/B", "CON"]))

    plan = plan_joint_folders(project)

    assert plan.to_create == ["101"]
    assert [name for name, _ in plan.invalid] == ["A/B", "CON"]


def test_the_script_previews_then_creates(tmp_path):
    config = _config(tmp_path, ["101", "102"])
    run = [sys.executable, str(APP / "make_joint_folders.py"), str(config)]

    preview = subprocess.run(run, capture_output=True, text=True, cwd=APP)
    assert preview.returncode == 0 and "to create:      2" in preview.stdout
    assert not (tmp_path / "101").exists()

    created = subprocess.run(run + ["--apply"], capture_output=True, text=True, cwd=APP)
    assert created.returncode == 0 and "Created 2 folder(s)." in created.stdout
    assert (tmp_path / "101").is_dir() and (tmp_path / "102").is_dir()
