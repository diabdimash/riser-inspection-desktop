



"""Single-photo mode HTML builders for the Single tab.

These are pure HTML builders (no state, no events) used by the
single-photo workflow: drop one photo, Extract, edit findings if
needed, Generate one sheet, preview / download.

Functions:

* :func:`mode_segment_html`     — segmented control for switching
                                  between single and joint modes
                                  (shared between modes; lives here
                                  for proximity to the rest of single
                                  mode's UI bits)
* :func:`empty_photo_with_icon_html`  — empty-state photo mock with icon + message
* :func:`initial_findings_html` — placeholder before any photo loaded
* :func:`loading_findings_html` — spinner while extraction runs
* :func:`building_sheet_html`   — spinner while generate runs
* :func:`build_photo_info`      — info-pill bar (file / type / joint / RFID)
* :func:`build_warnings`        — warning strip from extraction.warnings
                                  + per-finding warnings
* :func:`build_warnings_strip`  — same shape but takes a ready list
* :func:`build_single_sheet_panel` — sheet card + grid preview after
                                     Generate succeeds
* :func:`build_sheet_error`     — sheet card in failed state
"""

from pathlib import Path

from ....notation import resolve_component
from ....models import get_spec
from ...theme.icons import (
    ICON_FILE, ICON_TYPE, ICON_JOINT, ICON_OK, ICON_BAD,
    ICON_PHOTO_EMPTY, ICON_FINDINGS_EMPTY, ICON_ERROR, ICON_DOWNLOAD,
)
from ...widgets.xlsx_grid import xlsx_grid_html


def mode_segment_html(active: str) -> str:
    """Segmented control for switching between single and joint modes."""
    def _btn(value, label, sub):
        cls = "seg-btn active" if value == active else "seg-btn"
        return (
            f'<button class="{cls}" type="button" '
            f'onclick="window.emitEvent(\'single_mode_change\', \'{value}\')">'
            f'<span class="seg-label">{label}</span>'
            f'<span class="seg-sub">{sub}</span>'
            f'</button>'
        )
    return (
        '<div class="seg-control">'
        f'{_btn("single", "Single photo", "1 photo · 1 sheet")}'
        f'{_btn("joint", "Joint", "up to 4 photos · BOX / PIN / MAIN_TUBE")}'
        '</div>'
    )


def empty_photo_with_icon_html(message: str) -> str:
    """Photo mock placeholder with an icon + custom message.

    Distinct from ``widgets.photo_frame.empty_photo_html``: this
    version adds the photo icon and HTML-escapes the message, used in
    the Single tab where messages can come from user input.
    """
    safe = message.replace("<", "&lt;")
    return (
        '<div class="photo-mock">'
        '<div style="text-align:center;display:flex;flex-direction:column;'
        'align-items:center;gap:10px;">'
        f'{ICON_PHOTO_EMPTY}'
        f'<div style="color:#94a3b8;font-size:13px;">{safe}</div>'
        '</div></div>'
    )


def initial_findings_html() -> str:
    """Empty state shown before any photo is loaded."""
    return (
        '<div class="single-empty">'
        f'{ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">No photo loaded</div>'
        '<div class="single-empty-sub">Choose a photo on the left, '
        'then click Extract to read its markings.</div>'
        '</div>'
    )


def loading_findings_html() -> str:
    """Spinner state shown while extraction runs."""
    return (
        '<div class="single-empty">'
        '<div class="single-spinner"></div>'
        '<div class="single-empty-title">Reading markings…</div>'
        '<div class="single-empty-sub">This usually takes a few '
        'seconds.</div>'
        '</div>'
    )


def building_sheet_html() -> str:
    """Sheet panel placeholder while Generate runs."""
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Generated sheet</h2></div>'
        '<div class="single-empty">'
        '<div class="single-spinner"></div>'
        '<div class="single-empty-title">Building sheet…</div>'
        '</div></div>'
    )


def build_photo_info(ex, filename: str) -> str:
    """Info-pill bar above the photo viewer.

    Renders File + Type + Joint + RFID pills using the extraction
    object (or '—' placeholders when it's not yet available).
    """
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
    joint_num = (ex.joint_number if ex and ex.joint_number else "—")
    photo_type = ((ex.photo_type or "").upper() if ex else "—") or "—"
    safe_name = (filename or "photo").replace("<", "&lt;")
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


def build_warnings(ex, spec=None) -> str:
    """Build the warning strip from an extraction's warnings + per-finding
    warnings (component-prefixed). Returns empty string if nothing to show.

    ``spec`` selects per-model component vocabulary. Defaults to HMF.
    """
    if not ex:
        return ''
    if spec is None:
        spec = get_spec("HMF")
    warns = list(ex.warnings or [])
    for f in (ex.findings or []):
        if getattr(f, "warnings", None):
            comp = spec.components.get(
                resolve_component(f.component, spec), f.component
            )
            for w in f.warnings:
                warns.append(f"{comp}: {w}")
    return build_warnings_strip(warns)


def build_warnings_strip(warns: list) -> str:
    """Same shape as :func:`build_warnings` but takes a ready list."""
    if not warns:
        return ''
    items = "".join(
        f'<li>{(w or "").replace("<", "&lt;")}</li>' for w in warns
    )
    return (
        '<div class="warn-strip">'
        '<svg class="icon" viewBox="0 0 24 24">'
        '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 '
        '1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
        f'<ul>{items}</ul>'
        '</div>'
    )


def build_single_sheet_panel(xlsx_path: Path, tag: str, joint: str,
                             n_cells: int, n_warns: int) -> str:
    """Sheet card + grid preview shown after Generate succeeds."""
    size_kb = max(1, xlsx_path.stat().st_size // 1024)
    grid = xlsx_grid_html(xlsx_path)
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header">'
        '<h2>Generated sheet</h2>'
        f'<span class="sub">{tag}_{joint}.xlsx · {size_kb} KB</span>'
        '<div class="right">'
        '<button class="btn primary sm" '
        'onclick="window.__single_download && '
        'window.__single_download(\'\')">'
        f'{ICON_DOWNLOAD}<span>Download</span></button>'
        '</div></div>'
        '<div class="single-sheet-body">'
        '<div class="single-sheet-stats">'
        '<div class="stat-pill">'
        '<span class="k">Cells filled</span>'
        f'<span class="v mono">{n_cells}</span></div>'
        f'<div class="stat-pill {"warn" if n_warns else ""}">'
        '<span class="k">Fill warnings</span>'
        f'<span class="v mono">{n_warns}</span></div>'
        '</div>'
        f'<div class="single-sheet-preview">{grid}</div>'
        '</div></div>'
    )


def build_sheet_error(msg: str) -> str:
    """Sheet card with a failure message."""
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Generated sheet</h2>'
        '<span class="sub" style="color:var(--bad);">Failed</span></div>'
        '<div class="single-empty">'
        f'{ICON_ERROR}'
        '<div class="single-empty-title">Could not generate sheet</div>'
        f'<div class="single-empty-sub">{msg.replace("<", "&lt;")}</div>'
        '</div></div>'
    )