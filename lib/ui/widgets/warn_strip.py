"""Warning strip widget — bulleted alert banner under the photo viewer.

Renders a yellow ``.warn-strip`` block when an extraction has any
warnings (top-level or per-finding). Empty input → empty string, so
callers can do ``warn_html.content = warn_strip(get_warnings(ex))``
unconditionally without checking emptiness.
"""

from typing import Iterable


def warn_strip(warnings: Iterable[str]) -> str:
    """Build the warning strip HTML, or empty string if no warnings."""
    items = [w for w in (warnings or []) if w]
    if not items:
        return ""
    li = "".join(f"<li>{w}</li>" for w in items)
    return (
        '<div class="warn-strip">'
        '<svg class="icon" viewBox="0 0 24 24">'
        '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3'
        'L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
        f'<ul>{li}</ul>'
        '</div>'
    )
