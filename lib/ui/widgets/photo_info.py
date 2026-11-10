"""Info pills above the photo: file, type, joint, painted joint#, RFID, inspector.

With `editable=True` some pills turn into an editor on click. That all
happens in the browser, and only the final value is sent back as a
photo_meta_edit event. Review uses it editable, Single is read-only.
"""

from ... import inspectors as inspector_registry
from ..theme.icons import (
    ICON_FILE, ICON_TYPE, ICON_JOINT, ICON_OK, ICON_BAD, ICON_INSPECTOR,
)

# keep in sync with the photo grouping in services/sheets.py
_TYPE_OPTIONS = ["BOX", "PIN", "RH BOX", "RH PIN"]

# pencil shown on hover next to editable values
_ICON_PENCIL = (
    '<svg class="edit-hint" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" '
    'style="width:11px;height:11px;flex:0 0 auto;">'
    '<path d="M12 20h9"/>'
    '<path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4z"/>'
    '</svg>'
)


def _esc(s) -> str:
    """Escape a value for use in an HTML attribute."""
    return (str(s).replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def photo_info_html(photo: dict, joint_short: str = "",
                    editable: bool = False) -> str:
    """Info pill bar for `photo`.

    `joint_short` is the folder joint number, empty hides that pill (the
    Single tab has no project).
    """
    ex = photo.get("extraction")
    filename = photo.get("filename", "?")
    ptype = (photo.get("type") or "").upper()

    # File (read-only)
    file_pill = (
        f'<div class="info-pill">{ICON_FILE}'
        f'<span class="k">File</span>'
        f'<span class="v mono">{_esc(filename)}</span></div>'
    )

    # folder Joint (read-only)
    folder_joint_pill = ""
    if joint_short:
        folder_joint_pill = (
            f'<div class="info-pill">{ICON_JOINT}'
            f'<span class="k">Joint</span>'
            f'<span class="v mono">{_esc(joint_short)}</span></div>'
        )

    # Type. When editable, a click swaps in the <select> kept in a <template>.
    if editable:
        opts = []
        for t in _TYPE_OPTIONS:
            sel = ' selected' if t == ptype else ''
            opts.append(f'<option value="{t}"{sel}>{t}</option>')
        # show UNKNOWN / ERROR as a disabled option so the old value stays visible
        if ptype and ptype not in _TYPE_OPTIONS:
            opts.insert(
                0,
                f'<option value="{_esc(ptype)}" selected disabled>'
                f'{_esc(ptype)}</option>'
            )
        type_select_html = (
            '<select class="info-pill-select" '
            'onchange="window.__pi_commit_type(this)">'
            + ''.join(opts) +
            '</select>'
        )
        type_pill = (
            f'<div class="info-pill info-pill-editable" '
            f'data-edit-field="type" '
            f'onclick="window.__pi_edit(this)">{ICON_TYPE}'
            f'<span class="k">Type</span>'
            f'<span class="v">{_esc(ptype) if ptype else "—"}</span>'
            f'{_ICON_PENCIL}'
            f'<template>{type_select_html}</template>'
            f'</div>'
        )
    else:
        display = ptype or "—"
        type_pill = (
            f'<div class="info-pill">{ICON_TYPE}'
            f'<span class="k">Type</span>'
            f'<span class="v">{_esc(display)}</span></div>'
        )

    # Painted joint number. Only worth showing if it differs from the folder
    # joint or wasn't read at all.
    painted_joint_pill = ""
    if ex is not None:
        painted = (getattr(ex, "joint_number", None) or "").strip()
        differs = bool(painted) and bool(joint_short) \
            and painted != str(joint_short).strip()
        empty = not painted
        # also show it when there's no folder joint to compare with (Single tab)
        show = differs or empty or not joint_short
        if show:
            if editable:
                input_html = (
                    f'<input class="info-pill-input mono" '
                    f'value="{_esc(painted)}" '
                    f'placeholder="—" '
                    f'onkeydown="window.__pi_input_keydown(event, this)" '
                    f'onblur="window.__pi_commit_joint(this)" />'
                )
                display = painted or "—"
                # highlight a mismatch, empty stays neutral
                extra_cls = " joint-mismatch" if differs else ""
                painted_joint_pill = (
                    f'<div class="info-pill info-pill-editable'
                    f'{extra_cls}" '
                    f'data-edit-field="joint" '
                    f'onclick="window.__pi_edit(this)">{ICON_JOINT}'
                    f'<span class="k">Joint #</span>'
                    f'<span class="v mono">{_esc(display)}</span>'
                    f'{_ICON_PENCIL}'
                    f'<template>{input_html}</template>'
                    f'</div>'
                )
            else:
                display = painted or "—"
                extra_cls = " joint-mismatch" if differs else ""
                painted_joint_pill = (
                    f'<div class="info-pill{extra_cls}">{ICON_JOINT}'
                    f'<span class="k">Joint #</span>'
                    f'<span class="v mono">{_esc(display)}</span>'
                    f'</div>'
                )

    # RFID
    rfid_state = getattr(ex, "rfid_present", None) if ex else None
    rfid_html = ""
    if editable and ex is not None:
        # click swaps the chip for a 3-button toggle
        if rfid_state is True:
            ro_class = "info-pill-editable rfid-ok"
            ro_value = (
                f'<span class="v">Present</span>'
            )
        elif rfid_state is False:
            ro_class = "info-pill-editable rfid-bad"
            ro_value = (
                f'<span class="v">Missing</span>'
            )
        else:
            ro_class = "info-pill-editable rfid-unset"
            ro_value = (
                f'<span class="v">— set</span>'
            )

        toggle_html = (
            '<div class="rfid-tog-group">'
            '<button type="button" class="rfid-tog-btn rfid-tog-yes" '
            'onclick="window.__pi_commit_rfid(this, \'true\')">'
            'Present</button>'
            '<button type="button" class="rfid-tog-btn rfid-tog-no" '
            'onclick="window.__pi_commit_rfid(this, \'false\')">'
            'Missing</button>'
            '<button type="button" class="rfid-tog-btn rfid-tog-unk" '
            'onclick="window.__pi_commit_rfid(this, \'unknown\')">'
            '?</button>'
            '</div>'
        )
        rfid_html = (
            f'<div class="info-pill {ro_class}" '
            f'data-edit-field="rfid" '
            f'onclick="window.__pi_edit(this)">{ICON_OK}'
            f'<span class="k">RFID</span>'
            f'{ro_value}'
            f'{_ICON_PENCIL}'
            f'<template>{toggle_html}</template>'
            f'</div>'
        )
    else:
        # read-only: only show when we actually know
        if rfid_state is True:
            rfid_html = (
                f'<div class="info-pill rfid-ok">{ICON_OK}'
                f'<span class="k">RFID</span>'
                f'<span class="v">Present</span></div>'
            )
        elif rfid_state is False:
            rfid_html = (
                f'<div class="info-pill rfid-bad">{ICON_BAD}'
                f'<span class="k">RFID</span>'
                f'<span class="v">Missing</span></div>'
            )

    # Inspector. Works like Type, with a <select> of the active inspectors
    # from lib/inspectors.json. The signature is stored on the extraction,
    # so no extraction means no pill.
    sig_html = ""
    sig_value = getattr(ex, "signature", None) if ex else None

    if ex is not None:
        # full name if known, else initials, else "(none)"
        if sig_value:
            insp = inspector_registry.lookup(sig_value)
            if insp is not None:
                ro_display = f"{sig_value} — {insp.name}"
                ro_class = "info-pill-editable signature-known"
            else:
                ro_display = f"{sig_value} (unknown)"
                ro_class = "info-pill-editable signature-unknown"
        else:
            ro_display = "—"
            ro_class = "info-pill-editable signature-unset"

        if editable:
            # (none), then the active inspectors
            roster = inspector_registry.list_active()
            opts = ['<option value="">(no signature)</option>']
            for r in roster:
                sel = ' selected' if r.initials == sig_value else ''
                opts.append(
                    f'<option value="{_esc(r.initials)}"{sel}>'
                    f'{_esc(r.initials)} — {_esc(r.name)}</option>'
                )
            if sig_value and not any(r.initials == sig_value for r in roster):
                # not in the roster: show it disabled so it's still visible
                opts.insert(
                    1,
                    f'<option value="{_esc(sig_value)}" selected disabled>'
                    f'{_esc(sig_value)} (not in registry)</option>'
                )
            sig_select_html = (
                '<select class="info-pill-select" '
                'onchange="window.__pi_commit_signature(this)">'
                + ''.join(opts) +
                '</select>'
            )
            sig_html = (
                f'<div class="info-pill {ro_class}" '
                f'data-edit-field="signature" '
                f'onclick="window.__pi_edit(this)">{ICON_INSPECTOR}'
                f'<span class="k">Insp.</span>'
                f'<span class="v">{_esc(ro_display)}</span>'
                f'{_ICON_PENCIL}'
                f'<template>{sig_select_html}</template>'
                f'</div>'
            )
        else:
            # read-only: only show when there's a value
            if sig_value:
                sig_html = (
                    f'<div class="info-pill">{ICON_INSPECTOR}'
                    f'<span class="k">Insp.</span>'
                    f'<span class="v">{_esc(ro_display)}</span>'
                    f'</div>'
                )

    return (
        '<div class="info-pills">'
        f'{file_pill}'
        f'{type_pill}'
        f'{folder_joint_pill}'
        f'{painted_joint_pill}'
        f'{rfid_html}'
        f'{sig_html}'
        '</div>'
    )


    