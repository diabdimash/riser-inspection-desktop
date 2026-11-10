"""Finds joint folders in the synced Drive project folder.

    project_root/
        _config.xlsx
        101/          <- one folder per joint, named by short number
            P001.JPG  <- 4 photos, any names
            ...
        _output/      <- ours, skipped
        _reports/     <- skipped
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import os


_SKIP_FOLDERS = {"_output", "_reports", "_config", "__pycache__", ".git"}

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}


@dataclass
class JointFolder:
    """One joint folder on disk."""
    short_number: str               # the folder name
    folder_path: Path
    photo_paths: List[Path] = field(default_factory=list)

    @property
    def photo_count(self) -> int:
        return len(self.photo_paths)

    @property
    def is_complete(self) -> bool:
        """Exactly 4 photos."""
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
    """Joint folder names from one listing of the root, without opening any folder.

    Opening every joint folder on Drive can stall the UI thread, so photo counts
    come from the status cache instead. Returns [] if the root is missing.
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
    """Every joint folder, complete or not, sorted by name."""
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
    """Joints with all 4 photos whose short number isn't in `processed`."""
    processed = processed or set()
    all_joints = scan_project_folder(project_root)
    return [
        j for j in all_joints
        if j.is_complete and j.short_number not in processed
    ]


def scan_summary(project_root: Path,
                 processed: Optional[set] = None) -> dict:
    """Counts of ready / incomplete / processed / extra-photo joints, plus the lists."""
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