"""Findings panel header for the Review tab: title, type, count and Unsaved pills."""

from ..theme.icons import ICON_FINDINGS


def findings_header(*, ptype: str = "", count: int = 0,
                    dirty: bool = False, placeholder: str = "") -> str:
    """Findings header HTML.

    Empty `ptype` or a `count` of 0 leaves that pill out. `dirty` adds the
    Unsaved pill. `placeholder` shows muted text instead of all the pills.
    """
    parts = [ICON_FINDINGS, '<h2 style="margin:0;">Findings</h2>']
    if placeholder:
        parts.append(f'<span class="sub">{placeholder}</span>')
    else:
        if ptype:
            parts.append(f'<span class="findings-type">{ptype}</span>')
        if count > 0:
            parts.append(
                f'<span class="findings-count">'
                f'{count} component{"s" if count != 1 else ""}</span>'
            )
        if dirty:
            parts.append(
                '<span class="findings-unsaved">'
                '<span class="dot"></span>Unsaved</span>'
            )
    return (
        '<div style="display:flex;align-items:center;gap:8px;flex:1;'
        'flex-wrap:wrap;">'
        + ''.join(parts) +
        '</div>'
    )
