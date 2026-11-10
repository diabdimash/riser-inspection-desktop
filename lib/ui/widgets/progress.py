"""Progress bars and spinners."""

from typing import Optional


def progress_bar_html(
    done: int,
    total: int,
    *,
    label: Optional[str] = None,
    show_pct: bool = True,
    show_count: bool = True,
) -> str:
    """Progress bar with optional label, count and percent.

    `total <= 0` gives an empty bar at 0%.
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
    """Inline spinner. `size` is in px."""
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
