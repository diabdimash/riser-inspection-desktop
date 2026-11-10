"""CSS package — concatenates section files into a single CSS string.

The CSS is split TWICE: by tab AND by component. Tab-level files
(``_dashboard``, ``_upload``, ``_reports``, ``_single``) hold styles
specific to one tab. Component files (``_rail``, ``_photo``,
``_findings``, ``_stepper``, ``_excel``, ``_fullscreen``) hold the
rules for reusable visual pieces — these are mostly used by the
Review tab today but are general enough that other tabs could pick
them up without copy-paste.

The output ``CSS`` constant is just the parts concatenated in
deterministic order, so the runtime output is byte-equivalent to the
original monolithic ``theme.py``.

Adding a new tab? Drop ``theme/css/_<tab>.py`` and add it to ``_PARTS``.
Adding a new reusable component style? Drop ``theme/css/_<component>.py``
and add it to ``_PARTS`` between the base and the tab styles.
"""

from . import (
    _base, _dashboard,
    # Component styles — general visual pieces, mostly used by Review
    # today but conceptually reusable across tabs.
    _rail, _stepper, _photo, _fullscreen, _findings, _excel, _bulk, _review,
    # Tab-specific styles
    _upload, _reports, _single,
)

_PARTS = [
    _base, _dashboard,
    _rail, _stepper, _photo, _fullscreen, _findings, _excel, _bulk, _review,
    _upload, _reports, _single,
]

# Each part's CSS string includes a leading + trailing newline from the
# surrounding triple-quoted literal; we strip & join with a double
# newline so the concatenated output reads like the original (blank
# line between sections) without compounding newlines.
CSS = "\n\n".join(p.CSS.strip("\n") for p in _PARTS)
