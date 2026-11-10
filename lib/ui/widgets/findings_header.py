"""Findings panel header widget — pretty pills, no plain text.

Produces the contents of the ``.panel-header`` for the findings panel:
clipboard icon + "Findings" h2 + photo-type pill (PIN/BOX/...) + count
pill + optional "Unsaved" warning pill.

Used by Review tab; Single tab uses a simpler text sub-header instead.

Pure function — takes named keyword args, returns an HTML string.
"""

from ..theme.icons import ICON_FINDINGS


def findings_header(*, ptype: str = "", count: int = 0,
                    dirty: bool = False, placeholder: str = "") -> str:
    """Build the findings panel-header content.

    :param ptype:   photo type ("PIN", "BOX", "RH PIN", …). Rendered as
                    an info-colored pill. Pass ``""`` to omit.
    :param count:   number of findings on the active photo. Rendered as
                    an accent-colored pill. ``0`` omits the pill.
    :param dirty:   when True, append an amber "Unsaved" pill so the
                    user knows their typed edits haven't been persisted.
    :param placeholder: muted text used for empty states ("No photo
                    selected", "Joint X · not extracted"). When set,
                    replaces the type/count/dirty pills entirely.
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
