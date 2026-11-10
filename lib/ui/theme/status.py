"""Re-export shim — the status model now lives in the state layer.

`joint_status_view`, `ready_to_upload`, and the stage/label tables are
domain/view-model logic, not presentation, so they were moved to
``lib.ui.state.status_view``. This shim preserves the historical
``from ..theme.status import ...`` and ``from .status import ...``
import surface (badges.py, theme/__init__.py) so presentation code can
keep importing them from here while the single definition lives below.
"""

from ..state.status_view import (  # noqa: F401
    STATUS_LABELS,
    STAGE_LABEL,
    STAGE_ORDER,
    joint_status_view,
    ready_to_upload,
)