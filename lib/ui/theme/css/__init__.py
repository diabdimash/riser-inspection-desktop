"""Joins the CSS files into one `CSS` string.

One file per tab, plus one per shared component (rail, photo, findings...).
New file? Add it to _PARTS: components go between base and the tabs.
"""

from . import (
    _base, _dashboard,
    # shared components (mostly Review for now)
    _rail, _stepper, _photo, _fullscreen, _findings, _excel, _bulk, _review,
    # tabs
    _upload, _reports, _single,
)

_PARTS = [
    _base, _dashboard,
    _rail, _stepper, _photo, _fullscreen, _findings, _excel, _bulk, _review,
    _upload, _reports, _single,
]

# strip each part's edge newlines so there's exactly one blank line between parts
CSS = "\n\n".join(p.CSS.strip("\n") for p in _PARTS)
