



"""Joint mode HTML builders for the Single tab. Plain HTML, no state or events."""

from pathlib import Path

from ...theme.icons import (
    ICON_X, ICON_OK, ICON_BAD, ICON_FILE, ICON_TYPE, ICON_JOINT,
    ICON_FINDINGS_EMPTY, ICON_DOWNLOAD,
)
from ...widgets.xlsx_grid import xlsx_grid_html


def files_list_html(photos: list) -> str:
    """Chosen photos list in the left config panel, one row per photo with delete."""
    if not photos:
        return (
            '<div class="joint-files-empty">'
            'No photos chosen yet — click <strong>Choose photos</strong> '
            'and pick up to 4 at once.'
            '</div>'
        )
    rows = []
    for i, p in enumerate(photos):
        safe = (p.get("filename") or "?").replace("<", "&lt;")
        rows.append(
            '<div class="joint-file-row">'
            f'<span class="joint-file-name mono" title="{safe}">{safe}</span>'
            '<button class="row-del-btn" type="button" '
            'onclick="window.emitEvent && '
            f'window.emitEvent(\'single_joint_del\', {i})" '
            f'title="Remove">{ICON_X}</button>'
            '</div>'
        )
    n = len(photos)
    summary = (
        f'<div class="joint-files-summary">{n} photo'
        f'{"s" if n != 1 else ""} selected</div>'
    )
    return (
        '<div class="joint-files-list">'
        f'{summary}'
        f'{"".join(rows)}'
        '</div>'
    )


def joint_mode_photo_info_html(photo: dict) -> str:
    """Read-only info pills (File / Type / Joint / RFID) for the active joint photo.
    Only File is known before extraction, the rest show a dash."""
    ex = photo.get("extraction")
    safe_name = (photo.get("filename") or "?").replace("<", "&lt;")
    rfid_html = ''
    if ex:
        if ex.rfid_present is True:
            rfid_html = (
                f'<div class="info-pill rfid-ok">{ICON_OK}'
                '<span class="k">RFID</span>'
                '<span class="v">Present</span></div>'
            )
        elif ex.rfid_present is False:
            rfid_html = (
                f'<div class="info-pill rfid-bad">{ICON_BAD}'
                '<span class="k">RFID</span>'
                '<span class="v">Missing</span></div>'
            )
    if ex and ex.joint_number:
        joint_num = ex.joint_number
    else:
        joint_num = "—"
    if ex and ex.photo_type:
        photo_type = ex.photo_type.upper()
    else:
        photo_type = "—"
    return (
        '<div class="photo-info">'
        '<div class="info-pills">'
        f'<div class="info-pill">{ICON_FILE}'
        '<span class="k">File</span>'
        f'<span class="v mono">{safe_name}</span></div>'
        f'<div class="info-pill">{ICON_TYPE}'
        '<span class="k">Type</span>'
        f'<span class="v">{photo_type}</span></div>'
        f'<div class="info-pill">{ICON_JOINT}'
        '<span class="k">Joint</span>'
        f'<span class="v mono">{joint_num}</span></div>'
        f'{rfid_html}'
        '</div>'
        '</div>'
    )


def findings_initial_html() -> str:
    """Empty state, no photos chosen yet."""
    return (
        '<div class="single-empty">'
        f'{ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">No photos chosen</div>'
        '<div class="single-empty-sub">Click Choose photos on the left '
        'to load up to 4 at once.</div>'
        '</div>'
    )


def findings_pre_extract_html() -> str:
    """Empty state, photos chosen but not extracted yet."""
    return (
        '<div class="single-empty">'
        f'{ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">Awaiting extraction</div>'
        '<div class="single-empty-sub">Use the filmstrip to verify '
        'each photo looks correctly oriented, then click Extract all '
        'to read their markings.</div>'
        '</div>'
    )


def initial_sheet_panel() -> str:
    """Empty sheets panel, nothing generated yet."""
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Sheets</h2>'
        '<span class="sub">No sheets generated yet</span></div>'
        '<div class="single-empty">'
        f'{ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">Awaiting Generate</div>'
        '<div class="single-empty-sub">Run Extract all, verify the '
        'detected types in the filmstrip, then click Generate sheets.'
        '</div></div></div>'
    )


def processing_html(sub_text: str = "Processing…") -> str:
    """Busy state shown during sheet generation."""
    safe = sub_text.replace("<", "&lt;")
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Sheets</h2>'
        f'<span class="sub">{safe}</span></div>'
        '<div class="single-empty">'
        '<div class="single-spinner"></div>'
        '<div class="single-empty-title">Building sheets…</div>'
        '<div class="single-empty-sub">Filling templates from each '
        'photo\'s extraction.</div>'
        '</div></div>'
    )


def sheet_panel_html(sheets: dict, joint_num: str, active: str) -> str:
    """Tabbed sheet preview. `sheets` maps BOX/PIN/MAIN_TUBE to a path or None,
    falls back to the first available sheet if `active` isn't one of them."""
    available = [s for s in ("BOX", "PIN", "MAIN_TUBE") if sheets.get(s)]
    if not available:
        return initial_sheet_panel()
    if active not in available:
        active = available[0]

    tabs = []
    for s in available:
        cls = "sheet-tab active" if s == active else "sheet-tab"
        fname = sheets[s].name if sheets[s] else f"{s}.xlsx"
        tabs.append(
            f'<button class="{cls}" type="button" '
            f'onclick="window.__single_sheet_tab && '
            f'window.__single_sheet_tab(\'{s}\')">'
            f'<span class="sheet-tab-name">{s}</span>'
            f'<span class="sheet-tab-file">{fname}</span>'
            f'</button>'
        )

    grid = xlsx_grid_html(sheets[active])
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header">'
        '<h2>Sheet preview</h2>'
        f'<span class="sub">Generated · {len(available)} sheet'
        f'{"s" if len(available) != 1 else ""}</span>'
        '<div class="right">'
        '<button class="btn primary sm" '
        f'onclick="window.__single_download && '
        f'window.__single_download(\'{active}\')">'
        f'{ICON_DOWNLOAD}<span>Download</span></button>'
        '</div></div>'
        f'<div class="sheet-tabs-bar">{"".join(tabs)}</div>'
        f'<div class="single-sheet-preview">{grid}</div>'
        '</div>'
    )


def resolve_joint_num(state: dict) -> str:
    """Joint number from the first extraction that has one, else "TEST"."""
    for p in state.get("joint_photos", []):
        ex = p.get("extraction")
        if ex and ex.joint_number:
            return ex.joint_number
    return "TEST"