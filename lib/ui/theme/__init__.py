"""Theme package — design system for the Riser Inspection System UI.

Layout:
    theme/
      ├── badges.py     small HTML primitives: cond_badge, status_pill, status_dot
      ├── icons.py      every SVG icon constant used in the app
      ├── status.py     STATUS_LABELS dict (joint status → human label)
      └── css/          CSS string, split into one file per major UI area

Public re-exports below preserve the surface that ``from .theme import …``
expects throughout the codebase (CSS, STATUS_LABELS, cond_badge, etc.).
That way the package swap is a structure change, not an API change.
"""

from .badges import (
    cond_badge, status_pill, status_dot,
    stage_pill, qualifier_chips, stage_dot, attention_cell,
    side_badges, activity_chips,
)
from .css import CSS
from .status import STATUS_LABELS, joint_status_view, ready_to_upload

# Icons aren't re-exported as ``ICON_*`` at the package level on purpose:
# views and widgets that need them should ``from .theme.icons import …``
# explicitly. Keeps the __init__ namespace from ballooning into 30+ names.

__all__ = [
    "CSS",
    "STATUS_LABELS",
    "joint_status_view",
    "ready_to_upload",
    "cond_badge",
    "status_pill",
    "status_dot",
    "stage_pill",
    "qualifier_chips",
    "stage_dot",
    "attention_cell",
    "side_badges",
    "activity_chips",
]