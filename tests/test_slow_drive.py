"""Folders that answer slowly or never (Google Drive streaming): loading a
project, scanning its joints and browsing must give up in time, not hang."""

import asyncio
import threading
import time
from types import SimpleNamespace

import pytest

from lib.slow_io import DriveTimeout, call_with_timeout, run_with_timeout
from lib.ui import _find_config, _list_subfolders
from lib.ui.state import app_state
from lib.ui.state.app_state import AppState

NEVER = threading.Event()  # never set: a read Drive never answers


def test_a_read_that_never_answers_times_out():
    started = time.monotonic()
    with pytest.raises(DriveTimeout):
        call_with_timeout(NEVER.wait, timeout=0.2, what="G:\\stuck")
    assert time.monotonic() - started < 2


def test_an_awaited_read_that_never_answers_times_out():
    with pytest.raises(DriveTimeout, match="stuck"):
        asyncio.run(run_with_timeout(NEVER.wait, timeout=0.2, what="stuck"))


def test_results_and_errors_come_back_as_usual():
    assert call_with_timeout(lambda: 42, timeout=1) == 42
    assert asyncio.run(run_with_timeout(lambda: 7, timeout=1)) == 7
    with pytest.raises(ValueError):
        asyncio.run(run_with_timeout(_find_config, "Z:\\no\\such\\folder", timeout=5))


def _state(tmp_path, monkeypatch, scan, joints=("101", "102", "103")):
    monkeypatch.setattr(app_state, "scan_joint_detail", scan)
    monkeypatch.setattr(AppState, "_PRIME_STALL_SECS", 0.5)
    monkeypatch.setattr(AppState, "_PRIME_DEADLINE_SECS", 3)
    monkeypatch.setattr(AppState, "_ROOT_LIST_SECS", 0.5)
    state = AppState()
    state.project = SimpleNamespace(
        output_dir=tmp_path / "_output",
        project_root=tmp_path,
        joint_dict={j: f"SER-{j}" for j in joints},
    )
    return state


def _detail():
    return dict(AppState._EMPTY_DETAIL, photo_count=4)


def test_a_joint_folder_that_never_answers_does_not_hold_up_the_load(tmp_path, monkeypatch):
    def scan(out, root, short):
        if short == "102":
            NEVER.wait()
        return _detail()

    state = _state(tmp_path, monkeypatch, scan)
    started = time.monotonic()
    state.prime()

    assert time.monotonic() - started < 3
    assert state._unscanned == ["102"]
    assert state.detail_of("101")["photo_count"] == 4


def test_drive_answering_too_slowly_stops_at_the_deadline(tmp_path, monkeypatch):
    def scan(out, root, short):
        time.sleep(0.4)  # each joint answers, just slowly: ~8 s for all of them
        return _detail()

    many = [str(n) for n in range(640)]
    state = _state(tmp_path, monkeypatch, scan, joints=many)
    started = time.monotonic()
    state.prime()

    assert time.monotonic() - started < 5  # the 3 s deadline, not ~8 s
    assert state._unscanned  # not all 640 scanned, and the rest are listed


def test_a_project_folder_that_never_lists_falls_back_to_the_config(tmp_path, monkeypatch):
    monkeypatch.setattr("lib.scanner.list_joint_folder_names", lambda root: NEVER.wait())
    state = _state(tmp_path, monkeypatch, lambda out, root, short: _detail())

    state.prime()

    assert state._known_shorts == ["101", "102", "103"]
    assert state._unscanned == []


def test_browse_marks_projects_without_opening_every_folder(tmp_path):
    (tmp_path / "Rig A").mkdir()
    (tmp_path / "Rig A" / "_config.xlsx").write_bytes(b"x")
    (tmp_path / "Other").mkdir()
    (tmp_path / "notes.txt").write_text("x")

    listed = _list_subfolders(tmp_path)

    assert [(p.name, is_project) for p, is_project in listed] == [("Other", False), ("Rig A", True)]


def test_parallel_map_keeps_the_order_and_runs_together():
    from lib.slow_io import parallel_map

    def slow_double(n):
        time.sleep(0.3)
        return n * 2

    started = time.monotonic()
    assert parallel_map(slow_double, [1, 2, 3, 4]) == [2, 4, 6, 8]
    assert time.monotonic() - started < 1  # together, not 4 x 0.3 s


def test_parallel_map_passes_on_an_error():
    from lib.slow_io import parallel_map

    def boom(n):
        if n == 2:
            raise ValueError("bad photo")
        return n

    with pytest.raises(ValueError, match="bad photo"):
        parallel_map(boom, [1, 2, 3])


def test_a_joints_photos_load_in_file_order(tmp_path, monkeypatch):
    from PIL import Image

    from lib import image_prep
    from lib.ui.services.extraction import lazy_load_joint_photos

    monkeypatch.setattr(image_prep, "auto_rotate_image", lambda img: img)
    for name in ("c.jpg", "a.jpg", "b.png"):
        Image.new("RGB", (8, 8)).save(tmp_path / name)
    (tmp_path / "broken.jpg").write_bytes(b"not a photo")

    photos = lazy_load_joint_photos(tmp_path)

    assert [p["filename"] for p in photos] == ["a.jpg", "b.png", "broken.jpg", "c.jpg"]
    assert [p["type"] for p in photos] == ["UNKNOWN", "UNKNOWN", "ERROR", "UNKNOWN"]
