
"""Single tab — quick extraction + sheet generation for one photo
or one joint (up to 4 photos).

Two modes share this tab:

  • Single photo: drop one photo, Extract, edit findings if needed,
    Generate one sheet, preview / download. Clear button resets state
    so you can test another photo without page reload.

  • Joint (4 photos): drop one photo per type (BOX / PIN / RH BOX /
    RH PIN), Process all → runs extraction on each + builds BOX, PIN
    and MAIN_TUBE sheets in one pass. Tabbed sheet preview switches
    between the three. RH photos contribute to BOX/PIN right-hand
    side and to MAIN_TUBE.

Sheet preview reuses _xlsx_grid_html from review.py so the rendering
matches the Review tab exactly. JS bridges are prefixed `single_` so
they don't collide with Review's `finding_*` / `sheet_tab_change`.
"""

import asyncio
import copy
import io
import logging
import os
import tempfile
from pathlib import Path

from nicegui import ui
from PIL import Image

from ....notation import (
    resolve_component, describe_finding, parse_finding
)
from ....models import get_spec
from ....sheet_configs import AVAILABLE_MODELS
from ....riser_model import get_riser_model
from ....config import NO_API_KEY, vision_api_key
from ...helpers import pil_to_src, rotate_image
from ...theme import cond_badge
from ...widgets.xlsx_grid import xlsx_grid_html
from ...widgets.findings_table import editable_findings_table_html

from . import joint_mode as _joint
from . import handlers as _handlers

logger = logging.getLogger(__name__)


def _findings_from_buffer(buffer, saved_findings=None, spec=None):
    """Translate an edit-buffer (list of raw strings) into a list of
    Finding objects suitable for sheet generation.

    When ``saved_findings`` is provided (one per buffer position),
    each row prefers the saved Finding if its ``raw_text`` matches
    the buffer entry exactly — preserving the vision model's
    structured interpretation (e.g. component="H2" when the painted
    line was "#2"). Rows whose buffer text differs from saved (user
    edited that row) fall back to re-parsing via ``parse_finding``.

    ``spec`` selects the per-model vocabulary used when re-parsing
    edited rows. Pass the current dropdown's value (HMF or FTH) so
    model-specific tokens like FT-H DPG and zone D survive a user
    edit. Defaults to HMF.

    Empty / whitespace-only entries are dropped. Parse failures are
    silently skipped, matching the prior behaviour of this code path.
    """
    out = []
    for i, raw in enumerate(buffer or []):
        raw = (raw or "").strip()
        if not raw:
            continue

        # Prefer saved Finding when its raw_text matches — this keeps
        # the model's interpretation intact for unedited rows.
        saved = None
        if saved_findings is not None and i < len(saved_findings):
            cand = saved_findings[i]
            if cand is not None and raw == (cand.raw_text or "").strip():
                saved = cand

        if saved is not None:
            out.append(saved)
            continue

        try:
            out.append(parse_finding(raw, spec=spec))
        except Exception:
            pass
    return out


# Photo types for joint mode, in display order
JOINT_PHOTO_TYPES = ["BOX", "PIN", "RH BOX", "RH PIN"]


# =====================================================================
# Icons
# =====================================================================
_ICON_FILE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'class="info-icon">'
    '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
    '<polyline points="14 2 14 8 20 8"/></svg>'
)
_ICON_TYPE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'class="info-icon">'
    '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59'
    'a2 2 0 0 1 0 2.82z"/>'
    '<line x1="7" y1="7" x2="7.01" y2="7"/></svg>'
)
_ICON_JOINT = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'class="info-icon">'
    '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>'
    '<path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'
    '</svg>'
)
_ICON_OK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" '
    'class="info-icon">'
    '<polyline points="20 6 9 17 4 12"/></svg>'
)
_ICON_BAD = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" '
    'class="info-icon">'
    '<line x1="18" y1="6" x2="6" y2="18"/>'
    '<line x1="6" y1="6" x2="18" y2="18"/></svg>'
)
_ICON_INFO = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;color:var(--muted-2);'
    'flex:0 0 auto;margin-top:2px;">'
    '<circle cx="12" cy="12" r="10"/>'
    '<line x1="12" y1="16" x2="12" y2="12"/>'
    '<line x1="12" y1="8" x2="12.01" y2="8"/></svg>'
)
_ICON_PHOTO_EMPTY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:42px;height:42px;color:#475569;opacity:.65;">'
    '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>'
    '<circle cx="8.5" cy="8.5" r="1.5"/>'
    '<polyline points="21 15 16 10 5 21"/></svg>'
)
_ICON_FINDINGS_EMPTY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:32px;height:32px;color:var(--muted-2);opacity:.55;">'
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 '
    '2 2z"/></svg>'
)
_ICON_ERROR = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:32px;height:32px;color:var(--bad);opacity:.7;">'
    '<circle cx="12" cy="12" r="10"/>'
    '<line x1="12" y1="8" x2="12" y2="12"/>'
    '<line x1="12" y1="16" x2="12.01" y2="16"/></svg>'
)
_ICON_FOLDER = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 '
    '3h9a2 2 0 0 1 2 2z"/></svg>'
)
_ICON_PLAY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<polygon points="5 3 19 12 5 21 5 3"/></svg>'
)
_ICON_SHEET = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>'
    '<line x1="3" y1="9" x2="21" y2="9"/>'
    '<line x1="3" y1="15" x2="21" y2="15"/>'
    '<line x1="9" y1="3" x2="9" y2="21"/>'
    '<line x1="15" y1="3" x2="15" y2="21"/></svg>'
)
_ICON_DOWNLOAD = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
    '<polyline points="7 10 12 15 17 10"/>'
    '<line x1="12" y1="15" x2="12" y2="3"/></svg>'
)
_ICON_PLUS = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;">'
    '<line x1="12" y1="5" x2="12" y2="19"/>'
    '<line x1="5" y1="12" x2="19" y2="12"/></svg>'
)
_ICON_X = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;">'
    '<line x1="18" y1="6" x2="6" y2="18"/>'
    '<line x1="6" y1="6" x2="18" y2="18"/></svg>'
)
_ICON_SAVE_CHECK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<polyline points="20 6 9 17 4 12"/></svg>'
)
_ICON_CHECK_LARGE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:32px;height:32px;color:var(--ok);opacity:.7;">'
    '<polyline points="20 6 9 17 4 12"/></svg>'
)
_ICON_CLEAR = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<polyline points="3 6 5 6 21 6"/>'
    '<path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 '
    '2-2h4a2 2 0 0 1 2 2v2"/></svg>'
)


# =====================================================================
# Build
# =====================================================================
def build_single():
    """Build the Single tab (single-photo + joint modes)."""

    state = {
        "mode": "single",  # or "joint"
        # ---- Single-photo mode state ----
        "image": None,
        "filename": None,
        "extraction": None,
        "findings_buffer": [],
        "single_xlsx_path": None,
        # ---- Joint mode state ----
        # Flat list of photos; types are derived from each photo's
        # extraction.photo_type after Extract all runs.
        "joint_photos": [],          # list of {"filename","image","extraction"}
        "joint_active_idx": 0,       # which photo is shown in the viewer
        "joint_sheets": {"BOX": None, "PIN": None, "MAIN_TUBE": None},
        "joint_warnings": [],
        "joint_active_tab": "BOX",
    }

    # --- JS bridges (prefixed `single_` to avoid clashing with Review) ---
    ui.add_body_html(
        '<script>'
        'window.__single_find_emit = function(i, v){'
        '  if (window.emitEvent) {'
        '    window.emitEvent("single_finding_edit", '
        '      JSON.stringify({i: i, v: v}));'
        '  }'
        '};'
        'window.__single_find_del = function(i){'
        '  if (window.emitEvent) window.emitEvent("single_finding_del", i);'
        '};'
        'window.__single_find_add = function(){'
        '  if (window.emitEvent) window.emitEvent("single_finding_add");'
        '};'
        'window.__single_download = function(name){'
        '  if (window.emitEvent) window.emitEvent("single_download", name);'
        '};'
        'window.__single_sheet_tab = function(s){'
        '  if (window.emitEvent) window.emitEvent("single_sheet_tab", s);'
        '};'
        'window.__single_joint_pick = function(i){'
        '  if (window.emitEvent) window.emitEvent("single_joint_pick", i);'
        '};'
        '</script>'
    )

    # =================================================================
    # Layout
    # =================================================================
    shell = ui.element("div").classes("single-shell")
    with shell:

        with ui.element("div").classes("single-grid"):

            # ---------- LEFT: Mode toggle + Configuration ----------
            with ui.element("div").classes("single-left-col"):

                # ===== Mode toggle (segmented control) =====
                # Lives at the top of the left column so its width matches
                # the config panel below (360px) and the right column's
                # photo viewer aligns with the toggle's top edge.
                with ui.element("div").classes("single-mode-toggle"):
                    mode_segment_html = ui.html(_mode_segment_html("single"))

                with ui.element("div").classes("panel single-config-panel"):
                    with ui.element("div").classes("panel-header"):
                        config_title_h2 = ui.html('<h2>Spot check</h2>')
                    with ui.element("div").classes("single-config-body"):

                        # Riser model — shared across both modes
                        with ui.element("div").classes("field"):
                            ui.html('<label>Riser model</label>')
                            s_model = ui.select(
                                AVAILABLE_MODELS, value="HMF"
                            ).props("outlined dense").classes("select")

                        # ===== SINGLE MODE config =====
                        single_config = ui.element("div").classes(
                            "single-mode-panel single-mode-single"
                        )
                        with single_config:
                            # Hidden upload widget
                            s_upload_single = ui.upload(
                                auto_upload=True,
                                max_file_size=24_000_000,
                            ).props(
                                "accept='.jpg,.jpeg,.png,.bmp,.tiff'"
                            ).classes("single-hidden-upload")

                            single_file_label = ui.html(
                                '<div class="single-file-label empty">'
                                '<span class="k">Photo</span>'
                                '<span class="v">No file chosen</span></div>'
                            )

                            with ui.element("div").classes(
                                "single-actions single-actions-stacked"
                            ):
                                btn_choose = ui.element("button").classes(
                                    "btn primary single-action-btn"
                                )
                                with btn_choose:
                                    ui.html(_ICON_FOLDER)
                                    ui.html('<span>Choose photo</span>')

                                with ui.element("div").classes(
                                    "single-actions"
                                ):
                                    btn_extract = ui.element("button").classes(
                                        "btn single-action-btn"
                                    ).props('disabled')
                                    with btn_extract:
                                        ui.html(_ICON_PLAY)
                                        btn_extract_label = ui.html(
                                            '<span>Extract</span>'
                                        )
                                    btn_generate = ui.element("button").classes(
                                        "btn positive single-action-btn"
                                    ).props('disabled')
                                    with btn_generate:
                                        ui.html(_ICON_SHEET)
                                        ui.html('<span>Generate sheet</span>')

                                btn_clear_single = ui.element("button").classes(
                                    "btn ghost single-action-btn"
                                )
                                with btn_clear_single:
                                    ui.html(_ICON_CLEAR)
                                    ui.html('<span>Clear & start over</span>')

                        # ===== JOINT MODE config =====
                        joint_config = ui.element("div").classes(
                            "single-mode-panel single-mode-joint hidden"
                        )
                        with joint_config:
                            # Hidden multi-file upload widget. Triggered by
                            # the "Choose photos" button below. Files come
                            # in one at a time via on_upload; we accumulate
                            # them in state["joint_photos"].
                            s_upload_joint = ui.upload(
                                multiple=True,
                                auto_upload=True,
                                max_file_size=24_000_000,
                            ).props(
                                "accept='.jpg,.jpeg,.png,.bmp,.tiff' multiple"
                            ).classes(
                                "single-hidden-upload joint-multi-upload"
                            )

                            ui.html(
                                '<div class="joint-intro">'
                                'Pick up to 4 photos for one joint — types '
                                '(BOX / PIN / RH BOX / RH PIN) are detected '
                                'automatically. RH variants enable MAIN_TUBE.'
                                '</div>'
                            )

                            # Dynamic file list
                            joint_files_list_html = ui.html(
                                _joint_files_list_html([])
                            )

                            with ui.element("div").classes(
                                "single-actions single-actions-stacked"
                            ):
                                btn_choose_joint = ui.element(
                                    "button"
                                ).classes(
                                    "btn primary single-action-btn"
                                )
                                with btn_choose_joint:
                                    ui.html(_ICON_FOLDER)
                                    ui.html('<span>Choose photos</span>')

                                with ui.element("div").classes(
                                    "single-actions"
                                ):
                                    btn_extract_joint = ui.element(
                                        "button"
                                    ).classes(
                                        "btn single-action-btn"
                                    ).props('disabled')
                                    with btn_extract_joint:
                                        ui.html(_ICON_PLAY)
                                        btn_extract_joint_label = ui.html(
                                            '<span>Extract all</span>'
                                        )
                                    btn_generate_joint = ui.element(
                                        "button"
                                    ).classes(
                                        "btn positive single-action-btn"
                                    ).props('disabled')
                                    with btn_generate_joint:
                                        ui.html(_ICON_SHEET)
                                        ui.html(
                                            '<span>Generate sheets</span>'
                                        )

                                btn_clear_joint = ui.element(
                                    "button"
                                ).classes(
                                    "btn ghost single-action-btn"
                                )
                                with btn_clear_joint:
                                    ui.html(_ICON_CLEAR)
                                    ui.html('<span>Clear all</span>')

                        # Hint
                        ui.html(
                            '<div class="single-hint">'
                            f'{_ICON_INFO}'
                            '<span>Quick-test extraction. Nothing is saved '
                            'to a project — use the Review tab for '
                            'production runs.</span></div>'
                        )

            # ---------- RIGHT: Result viewer ----------
            with ui.element("div").classes("single-result"):

                # ===== SINGLE MODE result =====
                single_result = ui.element("div").classes(
                    "single-mode-panel single-mode-single"
                )
                with single_result:
                    photo_section = ui.element("div").classes(
                        "photo-section single-photo-section"
                    )
                    with photo_section:
                        with ui.element("div").classes("photo-row"):
                            with ui.element("div").classes("photo-frame"):
                                ui.html('<div class="bezel"></div>')
                                photo_mock = ui.html(_empty_photo_html(
                                    'Click "Choose photo" on the left to begin'
                                ))
                                with ui.element("div").classes(
                                    "photo-controls-overlay"
                                ):
                                    btn_rot_left_single = ui.element(
                                        "button"
                                    ).classes("ico-btn").props(
                                        'title="Rotate −90° (counter-clockwise)"'
                                    )
                                    with btn_rot_left_single:
                                        ui.html(
                                            '<svg class="icon" '
                                            'style="width:13px;height:13px;" '
                                            'viewBox="0 0 24 24">'
                                            '<polyline points="1 4 1 10 7 10"/>'
                                            '<path d="M3.51 15a9 9 0 1 0 '
                                            '2.13-9.36L1 10"/></svg>'
                                        )
                                    btn_rot_right_single = ui.element(
                                        "button"
                                    ).classes("ico-btn").props(
                                        'title="Rotate +90° (clockwise)"'
                                    )
                                    with btn_rot_right_single:
                                        ui.html(
                                            '<svg class="icon" '
                                            'style="width:13px;height:13px;" '
                                            'viewBox="0 0 24 24">'
                                            '<polyline points="23 4 23 10 17 10"/>'
                                            '<path d="M20.49 15a9 9 0 1 1 '
                                            '-2.12-9.36L23 10"/></svg>'
                                        )
                        photo_info_html = ui.html('')
                        warn_html = ui.html('')

                    with ui.element("div").classes(
                        "panel single-findings-panel"
                    ):
                        with ui.element("div").classes("panel-header"):
                            findings_h2 = ui.html('<h2>Findings</h2>')
                            findings_sub = ui.html(
                                '<span class="sub">No photo loaded</span>'
                            )
                            with ui.element("div").classes("right"):
                                btn_save_single = ui.element(
                                    "button"
                                ).classes(
                                    "btn sm primary findings-save-btn"
                                ).props('disabled')
                                with btn_save_single:
                                    ui.html(_ICON_SAVE_CHECK)
                                    ui.html('<span>Save</span>')
                        findings_body = ui.html(_initial_findings_html())

                    # Sheet result panel — covers loading, success card,
                    # and the xlsx grid preview
                    single_sheet_panel = ui.html('')

                # ===== JOINT MODE result =====
                joint_result = ui.element("div").classes(
                    "single-mode-panel single-mode-joint hidden"
                )
                with joint_result:
                    # ---- Photo viewer (active photo + filmstrip) ----
                    joint_photo_section = ui.element("div").classes(
                        "photo-section single-photo-section"
                    )
                    with joint_photo_section:
                        with ui.element("div").classes("photo-row"):
                            with ui.element("div").classes("photo-frame"):
                                ui.html('<div class="bezel"></div>')
                                joint_photo_mock = ui.html(
                                    _empty_photo_html(
                                        'Choose photos on the left to '
                                        'preview them here'
                                    )
                                )
                                with ui.element("div").classes(
                                    "photo-controls-overlay"
                                ):
                                    btn_rot_left_joint = ui.element(
                                        "button"
                                    ).classes("ico-btn").props(
                                        'title="Rotate −90° (counter-clockwise)"'
                                    )
                                    with btn_rot_left_joint:
                                        ui.html(
                                            '<svg class="icon" '
                                            'style="width:13px;height:13px;" '
                                            'viewBox="0 0 24 24">'
                                            '<polyline points="1 4 1 10 7 10"/>'
                                            '<path d="M3.51 15a9 9 0 1 0 '
                                            '2.13-9.36L1 10"/></svg>'
                                        )
                                    btn_rot_right_joint = ui.element(
                                        "button"
                                    ).classes("ico-btn").props(
                                        'title="Rotate +90° (clockwise)"'
                                    )
                                    with btn_rot_right_joint:
                                        ui.html(
                                            '<svg class="icon" '
                                            'style="width:13px;height:13px;" '
                                            'viewBox="0 0 24 24">'
                                            '<polyline points="23 4 23 10 17 10"/>'
                                            '<path d="M20.49 15a9 9 0 1 1 '
                                            '-2.12-9.36L23 10"/></svg>'
                                        )
                                btn_joint_prev = ui.element(
                                    "button"
                                ).classes("nav-arrow left").props(
                                    'aria-label="Previous photo"'
                                )
                                with btn_joint_prev:
                                    ui.html(
                                        '<svg class="icon" '
                                        'style="width:18px;height:18px;" '
                                        'viewBox="0 0 24 24">'
                                        '<polyline points="15 18 9 12 15 6"/>'
                                        '</svg>'
                                    )
                                btn_joint_next = ui.element(
                                    "button"
                                ).classes("nav-arrow right").props(
                                    'aria-label="Next photo"'
                                )
                                with btn_joint_next:
                                    ui.html(
                                        '<svg class="icon" '
                                        'style="width:18px;height:18px;" '
                                        'viewBox="0 0 24 24">'
                                        '<polyline points="9 18 15 12 9 6"/>'
                                        '</svg>'
                                    )
                            # Vertical filmstrip — one thumb per photo
                            joint_filmstrip = ui.html('').classes(
                                "filmstrip"
                            )
                        # Photo info pill bar (per active photo)
                        joint_photo_info_html = ui.html('')
                        # Warnings strip (per active photo)
                        joint_warn_html = ui.html('')

                    # ---- Findings panel (editable, per active photo) ----
                    with ui.element("div").classes(
                        "panel single-findings-panel"
                    ):
                        with ui.element("div").classes("panel-header"):
                            joint_findings_h2 = ui.html('<h2>Findings</h2>')
                            joint_findings_sub = ui.html(
                                '<span class="sub">No photo selected</span>'
                            )
                            with ui.element("div").classes("right"):
                                btn_save_joint = ui.element(
                                    "button"
                                ).classes(
                                    "btn sm primary findings-save-btn"
                                ).props('disabled')
                                with btn_save_joint:
                                    ui.html(_ICON_SAVE_CHECK)
                                    ui.html('<span>Save</span>')
                        joint_findings_body = ui.html(
                            _joint_findings_initial_html()
                        )

                    # ---- Sheet preview (after Generate) ----
                    joint_sheet_panel = ui.html(
                        _joint_initial_sheet_panel()
                    )

    # =================================================================
    # MODE TOGGLE
    # =================================================================
    def _switch_mode(new_mode: str):
        if new_mode == state["mode"]:
            return
        state["mode"] = new_mode
        mode_segment_html.content = _mode_segment_html(new_mode)
        if new_mode == "single":
            single_config.classes(remove="hidden")
            single_result.classes(remove="hidden")
            joint_config.classes(add="hidden")
            joint_result.classes(add="hidden")
            config_title_h2.content = '<h2>Spot check</h2>'
        else:
            single_config.classes(add="hidden")
            single_result.classes(add="hidden")
            joint_config.classes(remove="hidden")
            joint_result.classes(remove="hidden")
            config_title_h2.content = '<h2>Joint check</h2>'

    ui.on("single_mode_change", lambda e: _switch_mode(str(e.args)))

    # =================================================================
    # SINGLE MODE handlers
    # =================================================================
    def _set_btn_enabled(btn, enabled: bool):
        if enabled:
            btn.props(remove='disabled')
        else:
            btn.props('disabled')

    def _update_findings_header():
        if state["extraction"] is None:
            findings_sub.content = (
                '<span class="sub">No photo loaded</span>'
            )
            _set_btn_enabled(btn_save_single, False)
            return
        # Has extraction → delegate to the save-indicator helper
        # which writes the count + dirty marker and toggles the
        # Save button.
        _refresh_save_indicator()

    def _render_findings_table():
        ex = state.get("extraction")
        saved = list(ex.findings) if (ex and ex.findings) else None
        findings_body.content = editable_findings_table_html(
            state["findings_buffer"], saved=saved,
            spec=get_spec(s_model.value or "HMF"),
        )

    def _reset_for_new_photo():
        state["extraction"] = None
        state["findings_buffer"] = []
        state["single_xlsx_path"] = None
        photo_info_html.content = ''
        warn_html.content = ''
        single_sheet_panel.content = ''
        _update_findings_header()
        findings_body.content = _initial_findings_html()
        btn_extract_label.content = '<span>Extract</span>'
        _set_btn_enabled(btn_generate, False)

    def _full_clear_single():
        """Clear button — wipe everything, back to initial state."""
        state["image"] = None
        state["filename"] = None
        _reset_for_new_photo()
        photo_mock.content = _empty_photo_html(
            'Click "Choose photo" on the left to begin'
        )
        single_file_label.content = (
            '<div class="single-file-label empty">'
            '<span class="k">Photo</span>'
            '<span class="v">No file chosen</span></div>'
        )
        _set_btn_enabled(btn_extract, False)
        ui.notify("Cleared", type="info")

    btn_clear_single.on("click", _full_clear_single)

    def _rotate_single(degrees: int):
        """Rotate the loaded single-mode photo. Updates state["image"]
        in place so the next Extract call sees the rotated version."""
        if state["image"] is None:
            return
        try:
            state["image"] = rotate_image(state["image"], degrees)
            src = pil_to_src(state["image"], max_size=1400)
            photo_mock.content = (
                f'<div class="photo-mock"><img src="{src}" /></div>'
            )
            ui.notify(
                f"Rotated {degrees:+d}° · re-Extract to read with the "
                "new orientation",
                type="info"
            )
        except Exception as exc:
            logger.exception("Single rotate failed")
            ui.notify(f"Rotate failed: {exc}", type="negative")

    btn_rot_left_single.on("click", lambda: _rotate_single(-90))
    btn_rot_right_single.on("click", lambda: _rotate_single(90))

    btn_choose.on("click", lambda: ui.run_javascript(
        "var inp = document.querySelector("
        "'.single-mode-single .single-hidden-upload "
        "input[type=file]'); "
        "if (inp) inp.click();"
    ))

    async def on_upload_single(e):
        try:
            content = e.content.read()
            img = Image.open(io.BytesIO(content))
            img.load()
            try:
                from ....image_prep import auto_rotate_image
                img = auto_rotate_image(img.copy())
            except Exception:
                pass

            state["image"] = img
            state["filename"] = getattr(e, "name", None) or "photo.jpg"
            _reset_for_new_photo()

            src = pil_to_src(img, max_size=1400)
            photo_mock.content = (
                f'<div class="photo-mock"><img src="{src}" /></div>'
            )
            safe = state["filename"].replace("<", "&lt;")
            single_file_label.content = (
                '<div class="single-file-label">'
                '<span class="k">Photo</span>'
                f'<span class="v mono">{safe}</span></div>'
            )
            findings_sub.content = (
                '<span class="sub">Click Extract to read markings</span>'
            )
            _set_btn_enabled(btn_extract, True)
            ui.notify("Photo loaded — click Extract to begin",
                      type="info")
        except Exception as exc:
            logger.exception("Upload handling failed")
            ui.notify(f"Could not load photo: {exc}", type="negative")

    s_upload_single.on_upload(on_upload_single)

    async def on_extract():
        if state["image"] is None:
            ui.notify("Choose a photo first.", type="warning")
            return
        api_key = vision_api_key()
        if not api_key:
            ui.notify(NO_API_KEY, type="negative")
            return

        photo_section.classes(add="loading")
        warn_html.content = ''
        photo_info_html.content = ''
        findings_sub.content = '<span class="sub">Reading markings…</span>'
        findings_body.content = _loading_findings_html()
        single_sheet_panel.content = ''
        _set_btn_enabled(btn_extract, False)
        _set_btn_enabled(btn_generate, False)
        _set_btn_enabled(btn_save_single, False)

        try:
            from ....extraction import extract_from_image
            ex = await asyncio.get_event_loop().run_in_executor(
                None, extract_from_image, state["image"], api_key,
                s_model.value or "HMF",
            )
            state["extraction"] = ex
            state["findings_buffer"] = [
                (f.raw_text or "") for f in (ex.findings or [])
            ]
            state["single_xlsx_path"] = None
            # Fresh extraction → buffer matches displayed table → clean
            state["single_findings_dirty"] = False

            photo_section.classes(remove="loading")
            photo_info_html.content = _build_photo_info(
                ex, state["filename"]
            )
            warn_html.content = _build_warnings(ex, spec=get_spec(s_model.value or "HMF"))
            _update_findings_header()
            _render_findings_table()
            btn_extract_label.content = '<span>Re-extract</span>'
            _set_btn_enabled(btn_extract, True)
            _set_btn_enabled(btn_generate, True)
            ui.notify("Extraction complete", type="positive")
        except Exception as exc:
            photo_section.classes(remove="loading")
            findings_sub.content = (
                '<span class="sub" style="color:var(--bad);">'
                'Extraction failed</span>'
            )
            findings_body.content = (
                '<div class="single-empty">'
                f'{_ICON_ERROR}'
                '<div class="single-empty-title">Extraction failed</div>'
                f'<div class="single-empty-sub">{str(exc)[:240]}</div>'
                '</div>'
            )
            _set_btn_enabled(btn_extract, True)
            _set_btn_enabled(btn_save_single, False)
            logger.exception("Single photo extraction failed")
            ui.notify(str(exc)[:200], type="negative")

    btn_extract.on("click", on_extract)

    def _active_findings_buffer():
        """Return the buffer the JS bridges should mutate based on
        current mode. None if no valid target (e.g. joint mode but
        no photos)."""
        if state["mode"] == "single":
            return state["findings_buffer"]
        photos = state["joint_photos"]
        idx = state["joint_active_idx"]
        if 0 <= idx < len(photos):
            return photos[idx].setdefault("findings_buffer", [])
        return None

    def _is_dirty():
        if state["mode"] == "single":
            return bool(state.get("single_findings_dirty"))
        photos = state["joint_photos"]
        idx = state["joint_active_idx"]
        if 0 <= idx < len(photos):
            return bool(photos[idx].get("findings_dirty"))
        return False

    def _set_dirty(dirty: bool):
        """Flag the active context's edits as needing a Save click
        to refresh the parsed display (or clear the flag after
        Save/Add/Del refreshes the display)."""
        if state["mode"] == "single":
            state["single_findings_dirty"] = dirty
        else:
            photos = state["joint_photos"]
            idx = state["joint_active_idx"]
            if 0 <= idx < len(photos):
                photos[idx]["findings_dirty"] = dirty

    def _refresh_save_indicator():
        """Update Save button state + sub-header dirty marker for
        the currently visible findings panel."""
        dirty = _is_dirty()
        if state["mode"] == "single":
            btn = btn_save_single
            sub = findings_sub
            buf = state["findings_buffer"]
            ex = state["extraction"]
        else:
            btn = btn_save_joint
            sub = joint_findings_sub
            photos = state["joint_photos"]
            idx = state["joint_active_idx"]
            if not (0 <= idx < len(photos)):
                _set_btn_enabled(btn, False)
                return
            buf = photos[idx].get("findings_buffer") or []
            ex = photos[idx].get("extraction")

        # Save is enabled only when there's an active findings table
        # AND there's something to save (dirty)
        has_table = ex is not None
        _set_btn_enabled(btn, has_table and dirty)

        # Update the sub text to show dirty / count
        if not has_table:
            return  # leave whatever message is there
        n = len(buf)
        base = (
            f'{n} finding{"s" if n != 1 else ""}'
        )
        if state["mode"] == "joint":
            base = f'{base} on this photo'
        if dirty:
            sub.content = (
                f'<span class="sub dirty">{base} · '
                'unsaved edits</span>'
            )
        else:
            base += (
                ' · edit raw text inline, or add / delete rows'
                if n else ''
            )
            sub.content = f'<span class="sub">{base}</span>'

    def _rerender_active_findings():
        """Re-render the findings table for whichever mode is active.
        Called after add / delete; NOT after every keystroke."""
        spec = get_spec(s_model.value or "HMF")
        if state["mode"] == "single":
            ex = state.get("extraction")
            saved = list(ex.findings) if (ex and ex.findings) else None
            findings_body.content = editable_findings_table_html(
                state["findings_buffer"], saved=saved, spec=spec,
            )
        else:
            photos = state["joint_photos"]
            idx = state["joint_active_idx"]
            if 0 <= idx < len(photos):
                buf = photos[idx].setdefault("findings_buffer", [])
                ex = photos[idx].get("extraction")
                saved = list(ex.findings) if (ex and ex.findings) else None
                joint_findings_body.content = (
                    editable_findings_table_html(buf, saved=saved, spec=spec)
                )

    def _on_finding_edit(e):
        try:
            import json as _json
            data = (
                _json.loads(e.args)
                if isinstance(e.args, str) else e.args
            )
            idx = int(data["i"])
            val = data["v"]
            buf = _active_findings_buffer()
            if buf is None:
                return
            if 0 <= idx < len(buf) and buf[idx] != val:
                buf[idx] = val
                # No re-render here — would lose input focus mid-type.
                # Just flag dirty so the Save button lights up and the
                # header shows "unsaved edits".
                if not _is_dirty():
                    _set_dirty(True)
                    _refresh_save_indicator()
        except Exception:
            logger.exception("single_finding_edit handler failed")

    def _on_finding_del(e):
        try:
            idx = int(e.args)
        except Exception:
            return
        buf = _active_findings_buffer()
        if buf is None:
            return
        if 0 <= idx < len(buf):
            del buf[idx]
            # After re-render, displayed table matches buffer → clean
            _set_dirty(False)
            _rerender_active_findings()
            _refresh_save_indicator()

    def _on_finding_add(_e=None):
        buf = _active_findings_buffer()
        if buf is None:
            return
        buf.append("")
        _set_dirty(False)
        _rerender_active_findings()
        _refresh_save_indicator()

    def _on_save_findings(_e=None):
        """Save button clicked — re-parse the buffer and refresh the
        Component / Cond / Sheet notes columns. Buffer was already
        being updated on every keystroke; this just makes the parsed
        view catch up, and gives the user explicit feedback."""
        buf = _active_findings_buffer()
        if buf is None:
            return
        _set_dirty(False)
        _rerender_active_findings()
        _refresh_save_indicator()
        n = len(buf)
        ui.notify(
            f"Saved · {n} finding{'s' if n != 1 else ''} · "
            f"interpretation refreshed",
            type="positive"
        )

    ui.on("single_finding_edit", _on_finding_edit)
    ui.on("single_finding_del", _on_finding_del)
    ui.on("single_finding_add", _on_finding_add)
    btn_save_single.on("click", _on_save_findings)
    btn_save_joint.on("click", _on_save_findings)

    async def on_generate():
        ex = state["extraction"]
        if ex is None:
            ui.notify("Run Extract first.", type="warning")
            return

        ptype = (ex.photo_type or "").strip().upper().replace("_", " ")
        if ptype in ("BOX", "RH BOX"):
            cfg_key, tag, is_rh = "Box", "BOX", ptype.startswith("RH")
        elif ptype in ("PIN", "RH PIN"):
            cfg_key, tag, is_rh = "Pin", "PIN", ptype.startswith("RH")
        else:
            ui.notify(
                f"Photo type detected as '{ex.photo_type or 'unknown'}'. "
                "Single-photo mode supports BOX / PIN (and their RH "
                "variants). For MAIN_TUBE, switch to Joint mode.",
                type="negative"
            )
            return

        model = s_model.value or "HMF"
        try:
            config = get_riser_model(model).config(cfg_key)
        except Exception as e:
            ui.notify(f"No template found for {model} {cfg_key}: {e}",
                      type="negative")
            return

        ex_for_fill = copy.deepcopy(ex)
        # Honor the model's structured interpretation for unedited
        # rows; re-parse only the rows the user actually changed.
        ex_for_fill.findings = _findings_from_buffer(
            state["findings_buffer"],
            saved_findings=list(ex.findings or []),
            spec=get_spec(model),
        )

        joint = (ex_for_fill.joint_number or "TEST").strip() or "TEST"
        single_sheet_panel.content = _building_sheet_html()
        _set_btn_enabled(btn_generate, False)

        try:
            from ....fill import build_fill, build_rh_side_fill
            from ....writer import write_filled_sheet

            if is_rh:
                fill = build_rh_side_fill(ex_for_fill, config)
            else:
                fill = build_fill(ex_for_fill, config)

            tmp_dir = Path(tempfile.gettempdir()) / "single_photo_sheets"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{tag}_{joint}.xlsx"
            xlsx_path = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: write_filled_sheet(
                    config, fill,
                    joint_number=joint,
                    output_dir=tmp_dir,
                    filename=filename,
                )
            )
            state["single_xlsx_path"] = xlsx_path

            n_cells = len(fill.cell_values) if fill else 0
            n_warns = len(fill.warnings) if fill else 0
            single_sheet_panel.content = _build_single_sheet_panel(
                xlsx_path, tag, joint, n_cells, n_warns
            )
            _set_btn_enabled(btn_generate, True)
            ui.notify(f"Sheet generated · {filename}", type="positive")

        except FileNotFoundError as exc:
            single_sheet_panel.content = _build_sheet_error(
                f"Template missing: {exc}"
            )
            _set_btn_enabled(btn_generate, True)
            ui.notify(str(exc), type="negative")
        except Exception as exc:
            single_sheet_panel.content = _build_sheet_error(str(exc)[:240])
            _set_btn_enabled(btn_generate, True)
            logger.exception("Sheet generation failed")
            ui.notify(str(exc)[:200], type="negative")

    btn_generate.on("click", on_generate)

    # =================================================================
    # JOINT MODE handlers
    # =================================================================
    def _refresh_joint_views():
        """Re-render everything that depends on joint state: file list
        in the LEFT config panel, filmstrip + active photo viewer +
        findings + photo info on the RIGHT."""
        photos = state["joint_photos"]
        joint_files_list_html.content = _joint_files_list_html(photos)

        # Button enable/disable based on what's available
        _set_btn_enabled(btn_extract_joint, len(photos) > 0)
        _set_btn_enabled(
            btn_generate_joint,
            any(p.get("extraction") is not None for p in photos)
        )

        # Clamp active index
        if not photos:
            state["joint_active_idx"] = 0
            joint_photo_mock.content = _empty_photo_html(
                'Choose photos on the left to preview them here'
            )
            joint_filmstrip.content = ''
            joint_photo_info_html.content = ''
            joint_warn_html.content = ''
            joint_findings_h2.content = '<h2>Findings</h2>'
            joint_findings_sub.content = (
                '<span class="sub">No photo selected</span>'
            )
            joint_findings_body.content = (
                _joint_findings_initial_html()
            )
            return

        idx = state["joint_active_idx"]
        if idx < 0 or idx >= len(photos):
            idx = 0
            state["joint_active_idx"] = 0

        # Active photo
        active = photos[idx]
        try:
            src = pil_to_src(active["image"], max_size=1400)
            joint_photo_mock.content = (
                f'<div class="photo-mock"><img src="{src}" /></div>'
            )
        except Exception:
            joint_photo_mock.content = _empty_photo_html(
                'Could not render photo'
            )

        # Filmstrip — one thumb per photo, active highlighted
        thumbs = []
        for i, p in enumerate(photos):
            cls = "thumb active" if i == idx else "thumb"
            ex = p.get("extraction")
            badge = ''
            if ex is not None:
                t = (
                    (ex.photo_type or "?").strip().upper()
                    .replace("_", " ")
                )
                badge = f'<span class="thumb-type">{t}</span>'
            try:
                tsrc = pil_to_src(p["image"], max_size=140)
            except Exception:
                tsrc = ''
            safe = (p.get("filename") or "?").replace("<", "&lt;")
            thumbs.append(
                f'<div class="{cls}" '
                f'onclick="window.__single_joint_pick && '
                f'window.__single_joint_pick({i})" '
                f'title="{safe}">'
                f'<img src="{tsrc}" alt="{safe}" />'
                f'{badge}'
                '</div>'
            )
        joint_filmstrip.content = "".join(thumbs)

        # Photo info pill bar — uses extraction if available, otherwise
        # shows just the filename so the user can still verify rotation
        # before extraction has run.
        joint_photo_info_html.content = _joint_photo_info_html(active)

        # Warnings strip for the active photo
        joint_warn_html.content = _build_warnings(
            active.get("extraction"),
            spec=get_spec(s_model.value or "HMF"),
        )

        # Findings panel for the active photo — editable like single
        # mode. Uses the active photo's findings_buffer.
        ex = active.get("extraction")
        if ex is None:
            joint_findings_sub.content = (
                '<span class="sub">Click Extract all to read markings</span>'
            )
            joint_findings_body.content = _joint_findings_pre_extract_html()
            _set_btn_enabled(btn_save_joint, False)
        else:
            buf = active.setdefault(
                "findings_buffer",
                [(f.raw_text or "") for f in (ex.findings or [])]
            )
            saved = list(ex.findings) if ex.findings else None
            joint_findings_body.content = (
                editable_findings_table_html(
                    buf, saved=saved,
                    spec=get_spec(s_model.value or "HMF"),
                )
            )
            # Header sub + Save button driven by dirty flag for this
            # specific photo (each photo carries its own findings_dirty)
            _refresh_save_indicator()

    btn_choose_joint.on("click", lambda: ui.run_javascript(
        "var inp = document.querySelector("
        "'.joint-multi-upload input[type=file]'); "
        "if (inp) inp.click();"
    ))

    async def on_joint_upload(e):
        """Each file appends a new entry; previously generated sheets
        become stale and are cleared."""
        try:
            content = e.content.read()
            img = Image.open(io.BytesIO(content))
            img.load()
            try:
                from ....image_prep import auto_rotate_image
                img = auto_rotate_image(img.copy())
            except Exception:
                pass
            state["joint_photos"].append({
                "filename": getattr(e, "name", None) or "photo.jpg",
                "image": img,
                "extraction": None,
                "findings_buffer": [],   # populated after Extract all
            })
            # Active follows the newest photo so the user sees what
            # they just dropped right away
            state["joint_active_idx"] = len(state["joint_photos"]) - 1
            # New photo invalidates results
            state["joint_sheets"] = {
                "BOX": None, "PIN": None, "MAIN_TUBE": None
            }
            state["joint_warnings"] = []
            joint_sheet_panel.content = _joint_initial_sheet_panel()
            _refresh_joint_views()
        except Exception as exc:
            logger.exception("Joint multi-upload failed")
            ui.notify(f"Could not load photo: {exc}", type="negative")

    s_upload_joint.on_upload(on_joint_upload)

    def _on_joint_del(e):
        try:
            idx = int(e.args)
        except Exception:
            return
        photos = state["joint_photos"]
        if 0 <= idx < len(photos):
            del photos[idx]
            # Adjust active index — move back if we deleted what was
            # being viewed (or any photo before it)
            if state["joint_active_idx"] >= len(photos):
                state["joint_active_idx"] = max(0, len(photos) - 1)
            elif idx < state["joint_active_idx"]:
                state["joint_active_idx"] -= 1
            state["joint_sheets"] = {
                "BOX": None, "PIN": None, "MAIN_TUBE": None
            }
            state["joint_warnings"] = []
            joint_sheet_panel.content = _joint_initial_sheet_panel()
            _refresh_joint_views()

    ui.on("single_joint_del", _on_joint_del)

    def _on_joint_pick(e):
        """Filmstrip thumb clicked — switch active photo."""
        try:
            idx = int(e.args)
        except Exception:
            return
        photos = state["joint_photos"]
        if 0 <= idx < len(photos):
            state["joint_active_idx"] = idx
            _refresh_joint_views()

    ui.on("single_joint_pick", _on_joint_pick)

    def _step_joint(delta: int):
        photos = state["joint_photos"]
        if not photos:
            return
        new_idx = (state["joint_active_idx"] + delta) % len(photos)
        if new_idx != state["joint_active_idx"]:
            state["joint_active_idx"] = new_idx
            _refresh_joint_views()

    btn_joint_prev.on("click", lambda: _step_joint(-1))
    btn_joint_next.on("click", lambda: _step_joint(1))

    def _rotate_joint_active(degrees: int):
        """Rotate the currently-viewed joint-mode photo. Updates
        the photo's PIL image so the next Extract all uses the
        rotated version, then re-renders the viewer + filmstrip."""
        photos = state["joint_photos"]
        idx = state["joint_active_idx"]
        if not (0 <= idx < len(photos)):
            return
        if photos[idx].get("image") is None:
            return
        try:
            photos[idx]["image"] = rotate_image(
                photos[idx]["image"], degrees
            )
            _refresh_joint_views()
            ui.notify(
                f"Rotated {degrees:+d}° · re-Extract all to read "
                "with the new orientation",
                type="info"
            )
        except Exception as exc:
            logger.exception("Joint rotate failed")
            ui.notify(f"Rotate failed: {exc}", type="negative")

    btn_rot_left_joint.on("click", lambda: _rotate_joint_active(-90))
    btn_rot_right_joint.on("click", lambda: _rotate_joint_active(90))

    def _clear_all_joint(_e=None):
        state["joint_photos"] = []
        state["joint_active_idx"] = 0
        state["joint_sheets"] = {
            "BOX": None, "PIN": None, "MAIN_TUBE": None
        }
        state["joint_warnings"] = []
        state["joint_active_tab"] = "BOX"
        joint_sheet_panel.content = _joint_initial_sheet_panel()
        _refresh_joint_views()
        ui.notify("Joint photos cleared", type="info")

    btn_clear_joint.on("click", _clear_all_joint)

    async def on_extract_joint():
        """Stage 1 — runs extraction on every photo in parallel.
        Does NOT generate sheets; user clicks Generate sheets next."""
        photos = state["joint_photos"]
        if not photos:
            ui.notify("Pick photos first.", type="warning")
            return
        api_key = vision_api_key()
        if not api_key:
            ui.notify(NO_API_KEY, type="negative")
            return

        btn_extract_joint_label.content = '<span>Extracting…</span>'
        _set_btn_enabled(btn_extract_joint, False)
        _set_btn_enabled(btn_generate_joint, False)
        joint_photo_section.classes(add="loading")
        joint_findings_sub.content = (
            '<span class="sub">Reading markings on all photos…</span>'
        )
        joint_findings_body.content = _loading_findings_html()

        try:
            from ....extraction import extract_from_image
            loop = asyncio.get_event_loop()
            _model = s_model.value or "HMF"
            tasks = [
                loop.run_in_executor(
                    None, extract_from_image, p["image"], api_key, _model
                )
                for p in photos
            ]
            results = await asyncio.gather(
                *tasks, return_exceptions=True
            )
            for p, res in zip(photos, results):
                if isinstance(res, Exception):
                    p["extraction"] = None
                    p["findings_buffer"] = []
                    logger.exception("Joint extraction failed for %s",
                                     p["filename"])
                else:
                    p["extraction"] = res
                    # Populate the photo's editable buffer with the
                    # raw_text of each finding so the user can edit
                    # before clicking Generate sheets.
                    p["findings_buffer"] = [
                        (f.raw_text or "")
                        for f in (res.findings or [])
                    ]
                # Fresh extraction → not dirty
                p["findings_dirty"] = False

            joint_photo_section.classes(remove="loading")
            _refresh_joint_views()
            n_done = sum(1 for p in photos if p["extraction"])
            ui.notify(
                f"Extracted {n_done} of {len(photos)} photo"
                f"{'s' if len(photos) != 1 else ''}",
                type="positive"
            )
        except Exception as exc:
            joint_photo_section.classes(remove="loading")
            _refresh_joint_views()
            logger.exception("Joint extract-all failed")
            ui.notify(str(exc)[:200], type="negative")
        finally:
            btn_extract_joint_label.content = '<span>Extract all</span>'
            _set_btn_enabled(btn_extract_joint, True)

    btn_extract_joint.on("click", on_extract_joint)

    async def on_generate_joint():
        """Stage 2 — group extractions by detected type, build
        BOX/PIN/MAIN_TUBE sheets. Requires Extract all first."""
        photos = state["joint_photos"]
        if not photos:
            ui.notify("Pick photos first.", type="warning")
            return
        with_ex = [p for p in photos if p.get("extraction")]
        if not with_ex:
            ui.notify(
                "Run Extract all first — no extractions available.",
                type="warning"
            )
            return

        # Group by detected photo type. First wins on duplicates.
        # We snapshot a deep-copied extraction per type with findings
        # rebuilt from the user-edited buffer so edits flow through.
        def _photo_to_extraction(photo):
            """Reconstruct an Extraction from a photo's edited buffer.
            Falls back to the original extraction's findings if the
            buffer is missing for any reason."""
            ex = copy.deepcopy(photo["extraction"])
            buf = photo.get("findings_buffer")
            if buf is None:
                return ex
            # Honor the model's structured interpretation for unedited
            # rows; re-parse only the rows the user actually changed.
            ex.findings = _findings_from_buffer(
                buf,
                saved_findings=list(photo["extraction"].findings or []),
                spec=get_spec(s_model.value or "HMF"),
            )
            return ex

        by_type = {}
        duplicates = []
        unknowns = []
        for p in photos:
            ex = p["extraction"]
            if ex is None:
                continue
            t = (
                (ex.photo_type or "").strip().upper()
                .replace("_", " ")
            )
            if t not in ("BOX", "PIN", "RH BOX", "RH PIN"):
                unknowns.append(p["filename"])
                continue
            if t in by_type:
                duplicates.append((t, p["filename"]))
            else:
                by_type[t] = p

        box_ex = (
            _photo_to_extraction(by_type["BOX"]) if "BOX" in by_type
            else None
        )
        pin_ex = (
            _photo_to_extraction(by_type["PIN"]) if "PIN" in by_type
            else None
        )
        rh_box_ex = (
            _photo_to_extraction(by_type["RH BOX"])
            if "RH BOX" in by_type else None
        )
        rh_pin_ex = (
            _photo_to_extraction(by_type["RH PIN"])
            if "RH PIN" in by_type else None
        )

        if not (box_ex or pin_ex or rh_box_ex or rh_pin_ex):
            ui.notify(
                "No usable extractions — none of the photos were "
                "classified as BOX / PIN / RH BOX / RH PIN.",
                type="negative"
            )
            return

        model = s_model.value or "HMF"
        try:
            riser_model = get_riser_model(model)
        except Exception as e:
            ui.notify(f"Unusable riser model {model!r}: {e}", type="negative")
            return
        box_cfg = riser_model.config("Box")
        pin_cfg = riser_model.config("Pin")
        mt_cfg = riser_model.config("MainTube")

        joint_num = None
        for ex in (box_ex, pin_ex, rh_box_ex, rh_pin_ex):
            if ex and ex.joint_number:
                joint_num = ex.joint_number
                break
        joint_num = (joint_num or "TEST").strip() or "TEST"

        joint_sheet_panel.content = _joint_processing_html(
            f"Building sheets for joint {joint_num}…"
        )
        _set_btn_enabled(btn_generate_joint, False)

        try:
            from ....fill import (
                build_fill, build_rh_side_fill, build_maintube_fill
            )
            from ....writer import write_filled_sheet
            loop = asyncio.get_event_loop()

            tmp_dir = (
                Path(tempfile.gettempdir())
                / f"single_joint_sheets_{joint_num}"
            )
            tmp_dir.mkdir(parents=True, exist_ok=True)
            sheets = {"BOX": None, "PIN": None, "MAIN_TUBE": None}
            collected_warns = []

            if box_cfg and box_ex:
                box_fill = build_fill(box_ex, box_cfg)
                if rh_box_ex:
                    rh_side = build_rh_side_fill(rh_box_ex, box_cfg)
                    box_fill.cell_values.update(rh_side.cell_values)
                    box_fill.warnings.extend(rh_side.warnings)
                path = await loop.run_in_executor(
                    None,
                    lambda: write_filled_sheet(
                        box_cfg, box_fill,
                        joint_number=joint_num,
                        output_dir=tmp_dir,
                        filename=f"BOX_{joint_num}.xlsx",
                    )
                )
                sheets["BOX"] = path
                collected_warns.extend(
                    f"BOX · {w}" for w in box_fill.warnings
                )

            if pin_cfg and pin_ex:
                pin_fill = build_fill(pin_ex, pin_cfg)
                if rh_pin_ex:
                    rh_side = build_rh_side_fill(rh_pin_ex, pin_cfg)
                    pin_fill.cell_values.update(rh_side.cell_values)
                    pin_fill.warnings.extend(rh_side.warnings)
                path = await loop.run_in_executor(
                    None,
                    lambda: write_filled_sheet(
                        pin_cfg, pin_fill,
                        joint_number=joint_num,
                        output_dir=tmp_dir,
                        filename=f"PIN_{joint_num}.xlsx",
                    )
                )
                sheets["PIN"] = path
                collected_warns.extend(
                    f"PIN · {w}" for w in pin_fill.warnings
                )

            if mt_cfg and (rh_box_ex or rh_pin_ex):
                mt_fill = build_maintube_fill(
                    rh_box_ex, rh_pin_ex, mt_cfg
                )
                path = await loop.run_in_executor(
                    None,
                    lambda: write_filled_sheet(
                        mt_cfg, mt_fill,
                        joint_number=joint_num,
                        output_dir=tmp_dir,
                        filename=f"MAIN_TUBE_{joint_num}.xlsx",
                    )
                )
                sheets["MAIN_TUBE"] = path
                collected_warns.extend(
                    f"MAIN_TUBE · {w}" for w in mt_fill.warnings
                )

            for (t, fn) in duplicates:
                collected_warns.insert(
                    0,
                    f"Duplicate {t} · '{fn}' was ignored — only the "
                    f"first {t} photo fills the sheet."
                )
            for fn in unknowns:
                collected_warns.insert(
                    0,
                    f"Unrecognised type · '{fn}' was skipped — model "
                    f"could not classify it."
                )

            state["joint_sheets"] = sheets
            state["joint_warnings"] = collected_warns
            for s in ("BOX", "PIN", "MAIN_TUBE"):
                if sheets[s]:
                    state["joint_active_tab"] = s
                    break

            joint_sheet_panel.content = _joint_sheet_panel_html(
                sheets, joint_num, state["joint_active_tab"]
            )
            n_done = sum(1 for v in sheets.values() if v)
            ui.notify(
                f"{n_done} sheet"
                f"{'s' if n_done != 1 else ''} generated",
                type="positive"
            )
        except Exception as exc:
            joint_sheet_panel.content = _build_sheet_error(
                str(exc)[:240]
            )
            logger.exception("Joint sheet generation failed")
            ui.notify(str(exc)[:200], type="negative")
        finally:
            _set_btn_enabled(btn_generate_joint, True)

    btn_generate_joint.on("click", on_generate_joint)

    # =================================================================
    # Sheet tab switch (joint mode) + Download bridge
    # =================================================================
    def _on_sheet_tab(e):
        s = str(e.args) if e.args else ""
        if s in state["joint_sheets"] and state["joint_sheets"][s]:
            state["joint_active_tab"] = s
            joint_sheet_panel.content = _joint_sheet_panel_html(
                state["joint_sheets"], _resolve_joint_num(state),
                state["joint_active_tab"]
            )

    ui.on("single_sheet_tab", _on_sheet_tab)

    def _on_download(e=None):
        # Argument is the sheet name (BOX, PIN, MAIN_TUBE) for joint
        # mode, or empty string for single mode (one path only).
        name = ''
        try:
            name = str(e.args) if e and e.args else ''
        except Exception:
            name = ''

        if name and name in state["joint_sheets"]:
            path = state["joint_sheets"].get(name)
        else:
            path = state.get("single_xlsx_path")

        if not path:
            ui.notify("Generate a sheet first.", type="warning")
            return
        try:
            ui.download(str(path))
        except Exception as exc:
            ui.notify(f"Download failed: {exc}", type="negative")

    ui.on("single_download", _on_download)


# =====================================================================
# HTML builders
# =====================================================================
def _mode_segment_html(active: str) -> str:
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


def _empty_photo_html(message: str) -> str:
    safe = message.replace("<", "&lt;")
    return (
        '<div class="photo-mock">'
        '<div style="text-align:center;display:flex;flex-direction:column;'
        'align-items:center;gap:10px;">'
        f'{_ICON_PHOTO_EMPTY}'
        f'<div style="color:#94a3b8;font-size:13px;">{safe}</div>'
        '</div></div>'
    )


def _initial_findings_html() -> str:
    return (
        '<div class="single-empty">'
        f'{_ICON_FINDINGS_EMPTY}'
        '<div class="single-empty-title">No photo loaded</div>'
        '<div class="single-empty-sub">Choose a photo on the left, '
        'then click Extract to read its markings.</div>'
        '</div>'
    )


def _loading_findings_html() -> str:
    return (
        '<div class="single-empty">'
        '<div class="single-spinner"></div>'
        '<div class="single-empty-title">Reading markings…</div>'
        '<div class="single-empty-sub">This usually takes a few '
        'seconds.</div>'
        '</div>'
    )


def _building_sheet_html() -> str:
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Generated sheet</h2></div>'
        '<div class="single-empty">'
        '<div class="single-spinner"></div>'
        '<div class="single-empty-title">Building sheet…</div>'
        '</div></div>'
    )


def _build_photo_info(ex, filename: str) -> str:
    rfid_html = ''
    if ex:
        if ex.rfid_present is True:
            rfid_html = (
                f'<div class="info-pill rfid-ok">{_ICON_OK}'
                '<span class="k">RFID</span>'
                '<span class="v">Present</span></div>'
            )
        elif ex.rfid_present is False:
            rfid_html = (
                f'<div class="info-pill rfid-bad">{_ICON_BAD}'
                '<span class="k">RFID</span>'
                '<span class="v">Missing</span></div>'
            )
    joint_num = (ex.joint_number if ex and ex.joint_number else "—")
    photo_type = ((ex.photo_type or "").upper() if ex else "—") or "—"
    safe_name = (filename or "photo").replace("<", "&lt;")
    return (
        '<div class="photo-info">'
        '<div class="info-pills">'
        f'<div class="info-pill">{_ICON_FILE}'
        '<span class="k">File</span>'
        f'<span class="v mono">{safe_name}</span></div>'
        f'<div class="info-pill">{_ICON_TYPE}'
        '<span class="k">Type</span>'
        f'<span class="v">{photo_type}</span></div>'
        f'<div class="info-pill">{_ICON_JOINT}'
        '<span class="k">Joint</span>'
        f'<span class="v mono">{joint_num}</span></div>'
        f'{rfid_html}'
        '</div>'
        '</div>'
    )


def _build_warnings(ex, spec=None) -> str:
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
    return _build_warnings_strip(warns)


def _build_warnings_strip(warns: list) -> str:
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


def _build_single_sheet_panel(xlsx_path: Path, tag: str, joint: str,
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
        f'{_ICON_DOWNLOAD}<span>Download</span></button>'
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


def _build_sheet_error(msg: str) -> str:
    return (
        '<div class="panel single-sheet-panel">'
        '<div class="panel-header"><h2>Generated sheet</h2>'
        '<span class="sub" style="color:var(--bad);">Failed</span></div>'
        '<div class="single-empty">'
        f'{_ICON_ERROR}'
        '<div class="single-empty-title">Could not generate sheet</div>'
        f'<div class="single-empty-sub">{msg.replace("<", "&lt;")}</div>'
        '</div></div>'
    )



# =====================================================================
# Joint mode HTML builders → delegated to ``joint_mode`` module
# =====================================================================
# These thin shims keep the existing ``_joint_*`` call sites in
# build_single working while the real implementations live alongside
# their single_mode counterparts. Same goes for ``_resolve_joint_num``.

def _joint_files_list_html(photos: list) -> str:
    return _joint.files_list_html(photos)


def _joint_photo_info_html(photo: dict) -> str:
    return _joint.joint_mode_photo_info_html(photo)


def _joint_findings_initial_html() -> str:
    return _joint.findings_initial_html()


def _joint_findings_pre_extract_html() -> str:
    return _joint.findings_pre_extract_html()


def _joint_initial_sheet_panel() -> str:
    return _joint.initial_sheet_panel()


def _joint_processing_html(sub_text: str = "Processing…") -> str:
    return _joint.processing_html(sub_text)


def _joint_sheet_panel_html(sheets: dict, joint_num: str,
                            active: str) -> str:
    return _joint.sheet_panel_html(sheets, joint_num, active)


def _resolve_joint_num(state: dict) -> str:
    return _joint.resolve_joint_num(state)