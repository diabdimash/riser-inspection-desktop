"""Scan the project folder for new joint folders ready to process.

The Google Drive desktop app syncs the shared Drive folder to a local
path. This module scans that folder for joint subfolders containing
exactly 4 image files, and identifies which ones are new (not yet
processed according to the tracker).

Drive folder structure:
    project_root/
        _config.xlsx
        101/              ← joint folder (name = short joint number)
            P001.JPG      ← 4 photos, any filenames
            P002.JPG
            P003.JPG
            P004.JPG
        102/
            ...
        _output/          ← system writes here (ignored during scan)
        _reports/         ← reports go here (ignored during scan)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import os


# Folders to skip during scanning
_SKIP_FOLDERS = {"_output", "_reports", "_config", "__pycache__", ".git"}

# Recognized image extensions
_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}


@dataclass
class JointFolder:
    """A joint folder found during scanning."""
    short_number: str               # folder name = short joint number
    folder_path: Path               # full path to the folder
    photo_paths: List[Path] = field(default_factory=list)

    @property
    def photo_count(self) -> int:
        return len(self.photo_paths)

    @property
    def is_complete(self) -> bool:
        """A joint is complete when it has exactly 4 photos."""
        return self.photo_count == 4

    @property
    def status_label(self) -> str:
        if self.photo_count == 0:
            return "empty"
        if self.photo_count < 4:
            return f"incomplete ({self.photo_count}/4)"
        if self.photo_count == 4:
            return "ready"
        return f"extra photos ({self.photo_count})"


def list_joint_folder_names(project_root: Path) -> List[str]:
    """Cheap discovery: the names of immediate joint folders under the
    project root, from a SINGLE directory listing — no per-folder file
    walk, no photo counting.

    This is the part of scanning that's safe to do on Google Drive: one
    listing of the root (already materialised because the project was
    just loaded). The expensive, stall-prone part — opening each joint
    folder and counting its photos — is deliberately NOT done here; those
    counts come from the status cache (warmed by AppState.prime), so the
    review tab can show every folder on disk without walking each one on
    the UI thread.

    Returns ``[]`` for a missing root; never raises.
    """
    try:
        entries = list(os.scandir(Path(project_root)))
    except (FileNotFoundError, NotADirectoryError):
        return []
    names = []
    for e in entries:
        if e.name.startswith("_") or e.name.startswith("."):
            continue
        if e.name.lower() in _SKIP_FOLDERS:
            continue
        try:
            if e.is_dir():
                names.append(e.name)
        except OSError:
            continue
    return names


def scan_project_folder(project_root: Path) -> List[JointFolder]:
    """Scan the project root for joint folders.

    Returns all folders (complete and incomplete) sorted by folder name.
    Skips system folders (_output, _reports, etc.).
    """
    project_root = Path(project_root).resolve()
    if not project_root.is_dir():
        return []

    joints = []
    for item in sorted(project_root.iterdir()):
        if not item.is_dir():
            continue
        if item.name.startswith("_") or item.name.startswith("."):
            continue
        if item.name.lower() in _SKIP_FOLDERS:
            continue

        # Collect image files in this folder
        photos = sorted([
            f for f in item.iterdir()
            if f.is_file() and f.suffix.lower() in _IMAGE_EXTENSIONS
        ])

        joints.append(JointFolder(
            short_number=item.name,
            folder_path=item,
            photo_paths=photos,
        ))

    return joints


def find_ready_joints(project_root: Path,
                      processed: Optional[set] = None) -> List[JointFolder]:
    """Find joint folders with exactly 4 photos that haven't been processed yet.

    Arguments:
        project_root: path to the project folder
        processed: set of short joint numbers already processed (from tracker)

    Returns only complete (4-photo) unprocessed joints.
    """
    processed = processed or set()
    all_joints = scan_project_folder(project_root)
    return [
        j for j in all_joints
        if j.is_complete and j.short_number not in processed
    ]


def scan_summary(project_root: Path,
                 processed: Optional[set] = None) -> dict:
    """Get a summary of the project folder state.

    Returns:
        {
            "total_folders": int,
            "ready": int,           # 4 photos, not yet processed
            "incomplete": int,      # fewer than 4 photos
            "processed": int,       # already done
            "extra": int,           # more than 4 photos
            "joints": [JointFolder, ...],
        }
    """
    processed = processed or set()
    all_joints = scan_project_folder(project_root)

    ready = []
    incomplete = []
    already_done = []
    extra = []

    for j in all_joints:
        if j.short_number in processed:
            already_done.append(j)
        elif j.photo_count == 4:
            ready.append(j)
        elif j.photo_count < 4:
            incomplete.append(j)
        else:
            extra.append(j)

    return {
        "total_folders": len(all_joints),
        "ready": len(ready),
        "incomplete": len(incomplete),
        "processed": len(already_done),
        "extra": len(extra),
        "joints": all_joints,
        "ready_joints": ready,
        "incomplete_joints": incomplete,
    }