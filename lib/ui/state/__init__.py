"""State layer — runtime state + persistence.

Modules:

* ``app_state``    — :class:`AppState` (global UI state, project/joints/auth)
* ``joint_state``  — :class:`JointState` (per-joint photos + flags)
* ``persistence``  — :func:`save_extraction`, :func:`load_extraction`,
                     :func:`ensure_joint_loaded` (disk round-trip)

Re-exports below preserve the old ``from .state import …`` surface so
nothing outside this package needs to change.
"""

from .app_state import AppState
from .joint_state import JointState
from .persistence import save_extraction, load_extraction, ensure_joint_loaded
from .reconcile import (
    reconcile_photos,
    present_types,
    missing_types,
    is_complete,
    type_issues,
    complete_from_types,
    missing_from_types,
    side_progress,
    pending_label,
    parse_extracted_at,
    is_new_photo,
    new_photo_count,
    EXPECTED_TYPES,
)

__all__ = [
    "AppState",
    "JointState",
    "save_extraction",
    "load_extraction",
    "ensure_joint_loaded",
    "reconcile_photos",
    "present_types",
    "missing_types",
    "is_complete",
    "type_issues",
    "complete_from_types",
    "missing_from_types",
    "side_progress",
    "pending_label",
    "parse_extracted_at",
    "is_new_photo",
    "new_photo_count",
    "EXPECTED_TYPES",
]