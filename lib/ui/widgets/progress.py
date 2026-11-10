"""Progress widgets — bars and spinners for long-running ops.

* :func:`progress_bar_html` — horizontal fill bar with optional label.
  Used by the dashboard project-progress strip and the bulk extract
  panel during multi-photo extraction.
* :func:`spinner_html` — inline animated loader. Drop into a button
  or status line while an async op is in flight.

These are pure HTML strings; layout containers (``ui.html``) live in
the views.
"""

from typing import Optional


def progress_bar_html(
    done: int,
    total: int,
    *,
    label: Optional[str] = None,
    show_pct: bool = True,
    show_count: bool = True,
) -> str:
    """Build a progress bar with optional label/count/percent.

    ``done`` and ``total`` are clamped: if ``total <= 0`` we render an
    empty bar at 0 % rather than dividing by zero. Labels and counts
    are individually toggleable so callers can compose just the parts
    they want (the dashboard wants a label + count + percent, the bulk
    panel just wants a percent under the bar).
    """
    pct = 0
    if total > 0:
        pct = max(0, min(100, round(100 * done / total)))

    bar = (
        '<div class="rail-progress-bar">'
        f'<div class="rail-progress-fill" style="width:{pct}%"></div>'
        '</div>'
    )

    parts = ['<div class="rail-progress-label">']
    if label:
        parts.append(f'<strong>{label}</strong>')
        if show_count or show_pct:
            parts.append('<span class="sep">·</span>')
    if show_count:
        parts.append(f'<span>{done} / {total}</span>')
        if show_pct:
            parts.append('<span class="sep">·</span>')
    if show_pct:
        parts.append(f'<span class="pct">{pct}%</span>')
    parts.append('</div>')

    return f'<div>{bar}{"".join(parts)}</div>'


def spinner_html(size: int = 14, label: Optional[str] = None) -> str:
    """Inline animated spinner. ``size`` is in CSS pixels."""
    label_html = (
        f'<span style="margin-left:8px;color:var(--muted);">{label}</span>'
        if label else ''
    )
    return (
        '<span style="display:inline-flex;align-items:center;gap:0;'
        'vertical-align:middle;">'
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        'style="animation:spin 0.9s linear infinite;">'
        '<circle cx="12" cy="12" r="9" fill="none" '
        'stroke="currentColor" stroke-width="2.5" '
        'stroke-dasharray="42 14" stroke-linecap="round"/>'
        '</svg>'
        f'{label_html}'
        '</span>'
    )
