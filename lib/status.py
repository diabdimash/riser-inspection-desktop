"""Joint status tracking via file system markers.

No database needed. Status is determined by what files exist:

    Drive folder with 4 photos    → inspector did their job
    Excel files in _output/101/   → system processed it
    MERIT_101.json in _output/101/  → uploaded to Merit

Functions:
    get_joint_status(short_number, project) → status string
    get_all_statuses(project) → dict of {short: status}
    write_merit_marker(output_dir, short, inspection_id, riser_id)
    read_merit_marker(output_dir, short) → dict or None
    needs_processing(project) → list of JointFolders
    needs_upload(project) → list of short numbers
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List

from .scanner import scan_project_folder, JointFolder

logger = logging.getLogger(__name__)

# Status constants
NOT_STARTED = "not_started"
INCOMPLETE = "incomplete"
NEEDS_PROCESSING = "needs_processing"
NEEDS_REVIEW = "needs_review"
NEEDS_UPLOAD = "needs_upload"
DONE = "done"
ERROR = "error"

MERIT_MARKER = "MERIT_{short}.json"


def get_joint_status(
    short_number: str,
    project_root: Path,
    output_root: Path,
) -> str:
    """Determine the status of a single joint.

    Checks Drive folder → local Excel output → Merit marker.
    """
    # Check Drive folder
    joint_drive = project_root / short_number
    if not joint_drive.is_dir():
        return NOT_STARTED

    photos = [
        f for f in joint_drive.iterdir()
        if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")
    ]
    if len(photos) < 4:
        return INCOMPLETE

    # Check local output
    joint_out = output_root / short_number
    if not joint_out.is_dir():
        return NEEDS_PROCESSING

    from .output_paths import has_xlsx, has_merit
    if not has_xlsx(output_root, short_number):
        return NEEDS_PROCESSING

    # Check Merit marker (new layout's technical/ first, legacy fallback)
    if has_merit(output_root, short_number):
        return DONE

    return NEEDS_UPLOAD


def get_all_statuses(
    project_root: Path,
    output_root: Path,
    joint_dict: Dict[str, str],
) -> Dict[str, str]:
    """Get status for every joint in the dictionary.

    Returns {short_number: status_string}.
    """
    statuses = {}
    for short in joint_dict:
        statuses[short] = get_joint_status(short, project_root, output_root)

    # Also check for Drive folders NOT in the dictionary
    if project_root.is_dir():
        for folder in project_root.iterdir():
            if (folder.is_dir()
                    and not folder.name.startswith("_")
                    and not folder.name.startswith(".")
                    and folder.name not in statuses):
                statuses[folder.name] = get_joint_status(
                    folder.name, project_root, output_root
                ) + " (not in dictionary)"

    return statuses


def needs_processing(
    project_root: Path,
    output_root: Path,
) -> List[JointFolder]:
    """Find joint folders ready for processing (4 photos, no Excel output yet)."""
    from .output_paths import has_xlsx as _has_xlsx
    all_joints = scan_project_folder(project_root)
    result = []
    for j in all_joints:
        if not j.is_complete:
            continue
        if _has_xlsx(output_root, j.short_number):
            continue  # already processed
        result.append(j)
    return result


def needs_upload(output_root: Path) -> List[str]:
    """Find joints that have Excel output but no Merit marker."""
    from .output_paths import has_xlsx as _has_xlsx, has_merit as _has_merit
    result = []
    if not output_root.is_dir():
        return result
    for folder in sorted(output_root.iterdir()):
        if not folder.is_dir() or folder.name.startswith("_"):
            continue
        short = folder.name
        if _has_xlsx(output_root, short) and not _has_merit(output_root, short):
            result.append(short)
    return result


# =====================================================================
# Merit marker file
# =====================================================================

def write_merit_marker(
    output_root: Path,
    short_number: str,
    inspection_id: str,
    riser_id: str,
):
    """Write the MERIT marker after successful upload.

    Path: ``output_root/<short>/technical/MERIT_<short>.json``.
    The technical/ subdirectory is created if missing.

    This file is the proof that the joint was uploaded. Delete it
    to allow re-upload.
    """
    from .output_paths import merit_json_write_path
    marker_path = merit_json_write_path(output_root, short_number)
    marker_path.parent.mkdir(parents=True, exist_ok=True)

    marker = {
        "inspection_id": inspection_id,
        "riser_id": riser_id,
        "uploaded_at": datetime.now().isoformat(),
        "short_number": short_number,
    }

    marker_path.write_text(json.dumps(marker, indent=2), encoding="utf-8")
    logger.info("Merit marker written: %s", marker_path)
    # Write boundary: invalidate so the joint flips to "uploaded" in the
    # dashboard/rail without a manual refresh.
    from . import cache_bus
    cache_bus.invalidate(short_number)


def _pending_path(output_root: Path, short_number: str) -> Path:
    from .output_paths import merit_json_write_path
    marker = merit_json_write_path(output_root, short_number)
    return marker.with_name(f"MERIT_{short_number}.pending.json")


def write_pending_upload(output_root: Path, short_number: str, inspection_id: str, riser_id: str):
    """Record that an inspection was created in Merit for this joint but
    not saved yet. Written right after Merit creates it, removed once the
    save succeeds. While it exists the joint is not uploaded again
    automatically: a second upload would leave another inspection in Merit.

    Path: ``output_root/<short>/technical/MERIT_<short>.pending.json``.
    Delete it (after checking the inspection in Merit) to allow a new upload.
    """
    path = _pending_path(output_root, short_number)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "inspection_id": inspection_id,
                "riser_id": riser_id,
                "started_at": datetime.now().isoformat(),
                "short_number": short_number,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def read_pending_upload(output_root: Path, short_number: str) -> Optional[Dict]:
    """The unfinished upload recorded for this joint, if any."""
    path = _pending_path(output_root, short_number)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"inspection_id": "", "path": str(path)}


def clear_pending_upload(output_root: Path, short_number: str) -> None:
    path = _pending_path(output_root, short_number)
    if path.exists():
        path.unlink()


def read_merit_marker(
    output_root: Path,
    short_number: str,
) -> Optional[Dict]:
    """Read the Merit marker for a joint. Returns None if not uploaded.

    Checks the new technical/ subfolder location first, falls back to
    the legacy joint-root location.
    """
    from .output_paths import merit_json_read_path
    marker_path = merit_json_read_path(output_root, short_number)
    if not marker_path.exists():
        return None
    try:
        return json.loads(marker_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Could not read merit marker %s: %s", marker_path, e)
        return None