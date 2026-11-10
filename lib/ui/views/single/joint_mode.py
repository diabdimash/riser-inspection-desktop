



"""Joint mode HTML builders for the Single tab.

Pure HTML builders (no state, no events) used by the joint workflow:
drop 1–4 photos for one joint, auto-detect photo type per photo,
extract them all, edit per-photo findings, generate the full
BOX/PIN/MAIN_TUBE sheet set.

Functions:

* :func:`files_list_html`           — chosen photos list in the
                                      config panel (filename + delete)
* :func:`joint_mode_photo_info_html` — info-pill bar (file/type/joint/RFID)
                                      for the active joint-mode photo
* :func:`findings_initial_html`     — empty state ("No photos chosen")
* :func:`findings_pre_extract_html` — empty state ("Awaiting extraction")
* :func:`initial_sheet_panel`       — initial empty sheets panel
* :func:`processing_html`           — busy state during sheet generation
* :func:`sheet_panel_html`          — final tabbed sheet preview
* :func:`resolve_joint_num`         — utility to find the joint number
                                      from the first photo with one

The corresponding event handlers (extract_joint, generate_joint,
upload, photo pick, rotate, clear) live in ``handlers.py`` since they
mutate state and trigger re-renders.
"""

from pathlib import Path

from ...theme.icons import (
    ICON_X, ICON_OK, ICON_BAD, ICON_FILE, ICON_TYPE, ICON_JOINT,
    ICON_FINDINGS_EMPTY, ICON_DOWNLOAD,
)
from ...widgets.xlsx_grid import xlsx_grid_html


def files_list_html(photos: list) -> str:
    """File list shown in the LEFT config panel under the Choose
    photos button.

    One row per photo with filename + delete button. Lives in the
    config panel so the user can manage their selection before
    clicking Process all. Empty list shows a friendly call-to-action.
    """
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
    """Photo info pill bar for the active joint-mode photo.

    Distinct from ``widgets.photo_info.photo_info_html``: this version
    is read-only and tailored for the Single tab's joint mode, where
    there's no project context and no editable pills.

    Shows File + Type + Joint + RFID using whatever data is available.
    Before extraction, only File is meaningful — Type/Joint/RFID
    show '—'. After extraction, the photo's :class:`Extraction`
    fills in the real values.
    """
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
    """Empty state — no photos chosen yet."""
    return (
        '<div class="single-empty">'
        f'{ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">No photos chosen</div>'
        '<div class="single-empty-sub">Click Choose photos on the left '
        'to load up to 4 at once.</div>'
        '</div>'
    )


def findings_pre_extract_html() -> str:
    """Empty state — photos chosen but not yet extracted."""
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
    """Initial empty sheets panel — no sheets generated yet."""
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
    """Final tabbed sheet preview for joint mode.

    ``sheets`` is a dict ``{"BOX": Path, "PIN": Path, "MAIN_TUBE": Path}``
    where any of the values may be falsy (sheet not generated).
    ``active`` is the currently-selected tab. Falls back to the first
    available sheet if ``active`` isn't in the available set.
    """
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
    """Joint number derivation reused on tab switch.

    Uses the first extraction in the photos list that has a
    ``joint_number``. Falls back to ``"TEST"`` if none of the photos
    have an extraction yet, or if no extraction has a joint_number —
    matching the legacy fallback used in single-photo mode.
    """
    for p in state.get("joint_photos", []):
        ex = p.get("extraction")
        if ex and ex.joint_number:
            return ex.joint_number
    return "TEST"