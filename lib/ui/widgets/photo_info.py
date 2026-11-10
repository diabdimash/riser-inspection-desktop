"""Photo info bar widget — horizontal pill bar above the photo frame.

Renders 4-6 ``.info-pill`` chips showing the active photo's metadata:

* File   — original filename in monospace (always read-only)
* Type   — BOX / PIN / RH BOX / RH PIN / UNKNOWN (editable)
* Joint  — the project's folder/manifest joint number (always read-only)
* Joint# — the joint number the vision model read off the photo
           (``extraction.joint_number``); editable
* RFID   — present / missing / unknown; editable
* Insp.  — inspector signature (initials extracted from INSP-XX paint
           marker, resolved to full name via lib/inspectors.json);
           editable, lists active inspectors plus "(no signature)"

When ``editable=True`` the editable pills look identical to their
read-only versions but turn into inline editors on click. The
transformation is purely client-side — the editor swaps in, captures
the new value, and on commit dispatches a single ``photo_meta_edit``
JS-bridge event. The server doesn't see any intermediate state and
the visual chrome stays calm by default.

Used by the Review tab (editable when joint not uploaded) and the
Single tab (always read-only — Single is a sandbox).
"""

from ... import inspectors as inspector_registry
from ..theme.icons import (
    ICON_FILE, ICON_TYPE, ICON_JOINT, ICON_OK, ICON_BAD, ICON_INSPECTOR,
)

# Type values the vision model may produce. Must stay in sync with the photo
# grouping in services/sheets.py (BOX / PIN / RH BOX / RH PIN).
_TYPE_OPTIONS = ["BOX", "PIN", "RH BOX", "RH PIN"]

# Inline pencil glyph shown on hover next to editable values.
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
    """HTML-attribute-safe escape for user-supplied values."""
    return (str(s).replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def photo_info_html(photo: dict, joint_short: str = "",
                    editable: bool = False) -> str:
    """Build the info-pill bar for ``photo``.

    :param photo:       photo dict (filename, type, extraction, ...).
    :param joint_short: project folder / manifest joint number for the
                        Joint pill. Empty string omits the pill (used
                        by the Single tab where there's no project).
    :param editable:    when True, Type / Joint# / RFID pills become
                        click-to-edit. Default False (sandbox / uploaded).
    """
    ex = photo.get("extraction")
    filename = photo.get("filename", "?")
    ptype = (photo.get("type") or "").upper()

    # ---- File pill — always read-only ----
    file_pill = (
        f'<div class="info-pill">{ICON_FILE}'
        f'<span class="k">File</span>'
        f'<span class="v mono">{_esc(filename)}</span></div>'
    )

    # ---- Folder/manifest Joint pill — always read-only ----
    folder_joint_pill = ""
    if joint_short:
        folder_joint_pill = (
            f'<div class="info-pill">{ICON_JOINT}'
            f'<span class="k">Joint</span>'
            f'<span class="v mono">{_esc(joint_short)}</span></div>'
        )

    # ---- Type pill ----
    # Always renders as a read-only chip; when editable, an extra
    # data attribute + click handler swaps in a <select>. The select
    # template is embedded as a `<template>` so it doesn't render
    # but lives in the DOM ready for the swap.
    if editable:
        opts = []
        for t in _TYPE_OPTIONS:
            sel = ' selected' if t == ptype else ''
            opts.append(f'<option value="{t}"{sel}>{t}</option>')
        # Surface non-canonical vision-model output (UNKNOWN / ERROR) as a
        # disabled option so the user can see the original before
        # picking a correction.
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

    # ---- Painted-joint-number pill (extraction.joint_number) ----
    # Strategy: this pill only matters when the painted number on
    # the photo disagrees with the folder/manifest joint, OR when
    # the vision model didn't read a number at all (empty). When painted ==
    # folder there's nothing useful to show — the folder pill says
    # the same thing and we keep the bar minimal.
    painted_joint_pill = ""
    if ex is not None:
        painted = (getattr(ex, "joint_number", None) or "").strip()
        differs = bool(painted) and bool(joint_short) \
            and painted != str(joint_short).strip()
        empty = not painted
        # Show only when there's a signal (discrepancy or empty),
        # OR when no folder context to compare against (e.g. Single
        # tab joint mode passes joint_short=""). In the latter case
        # the pill is the only place the painted number appears.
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
                # Add discrepancy class when painted ≠ folder so the
                # pill draws attention; empty values stay neutral —
                # they're a "please fill" not a "you're wrong" signal.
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

    # ---- RFID pill ----
    rfid_state = getattr(ex, "rfid_present", None) if ex else None
    rfid_html = ""
    if editable and ex is not None:
        # Click-to-edit: read-only chip swaps into a 3-button toggle.
        # Pick the chip's read-only display from the current state.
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
        # Read-only — preserve original behavior: only render when
        # the extraction has explicit knowledge either way.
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

    # ---- Inspector signature pill ----
    #
    # Mirrors the type pill: read-only chip in the bar, click expands
    # to a <select> populated from the active roster in
    # lib/inspectors.json. Two synthetic options frame the roster:
    #   "" (no signature)  — clears the field on the photo
    #   the current value's initials, when unknown, surfaced as a
    #                        disabled option so the user sees the
    #                        original before correcting
    #
    # The signature lives on the Extraction. Without an extraction
    # the pill is hidden entirely — there's nothing to attach the
    # value to. (Photos in ERROR state can have their Type fixed
    # because Type also lives on the photo dict; signature does not.)
    sig_html = ""
    sig_value = getattr(ex, "signature", None) if ex else None

    if ex is not None:
        # Display label for the read-only chip — uses the registry's
        # full-name resolution when known, falls back to initials,
        # or "(none)" when blank.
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
            # Build options: (none) sentinel first, then active roster,
            # then current value as a disabled extra if it's not in the
            # roster (so it doesn't get silently dropped).
            roster = inspector_registry.list_active()
            opts = ['<option value="">(no signature)</option>']
            for r in roster:
                sel = ' selected' if r.initials == sig_value else ''
                opts.append(
                    f'<option value="{_esc(r.initials)}"{sel}>'
                    f'{_esc(r.initials)} — {_esc(r.name)}</option>'
                )
            if sig_value and not any(r.initials == sig_value for r in roster):
                # Current value is not in active roster — show it as a
                # disabled option so the user sees the original. To
                # actually keep it, they'd have to add it to
                # inspectors.json; the dropdown alone can only pick
                # active roster or clear.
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
            # Read-only — only render when there's an actual value,
            # to keep the bar minimal. Matches the convention RFID
            # uses in non-editable mode.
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


    