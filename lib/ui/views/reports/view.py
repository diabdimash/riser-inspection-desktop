"""Reports tab — daily Excel reports, condition alerts with photo viewer,
activity feed.

Layout composition: KPI strip → daily report action bar → alerts panel
+ activity panel side-by-side → previous reports list.

Each panel's HTML lives in its own sibling module
(``kpi_strip.py``, ``alerts_panel.py``, ``activity_panel.py``,
``reports_list.py``); refresh / generate / open-photo / open-report
event handlers live in ``handlers.py``.

This file just builds the visible layout, populates a ``ctx`` dict
with the four ``ui.html`` slots and the photo dialog state, and
delegates everything else to ``handlers.wire``.
"""

import logging

from nicegui import ui

from ...state import AppState
from ...theme.icons import ICON_GENERATE
from . import handlers as _handlers

logger = logging.getLogger(__name__)


def build_reports(state: AppState):
    """Build the reports tab. Returns refresh function."""

    ctx: dict = {}

    # Module-scoped photo dialog state — shared with the alerts panel
    # click handler so it can open the source photo for any finding.
    photo_dialog_state = {"dialog": None, "image_html": None,
                          "title_html": None, "meta_html": None}
    ctx["photo_dialog_state"] = photo_dialog_state

    # ------------- Outer shell -------------
    with ui.element("div").classes("reports-shell"):

        # ===== KPI strip =====
        ctx["kpi_html"] = ui.html('')

        # ===== Daily report — single-line action bar =====
        # Title and sub go in SEPARATE ui.html() calls so each gets its
        # own NiceGUI wrapper. If we put them in one call, both end up
        # inside a single <div class="nicegui-html"> and the block-level
        # h3 forces the span below it. With separate wrappers, each is
        # its own flex item and they sit side by side.
        with ui.element("div").classes("panel daily-report-line"):
            ui.html('<h3>Daily report</h3>').classes("dr-title-wrap")
            ui.html(
                '<span class="dr-sub">Excel summary of inspection '
                'activity, condition alerts, and joint status</span>'
            ).classes("dr-sub-wrap")
            ctx["btn_generate"] = ui.element("button").classes("btn primary")
            with ctx["btn_generate"]:
                ui.html(ICON_GENERATE)
                ui.html('<span>Generate Excel report</span>')

        # ===== Alerts + activity side-by-side =====
        with ui.element("div").classes("alerts-activity-row"):
            ctx["alerts_html"] = ui.html('')
            ctx["activity_html"] = ui.html('')

        # ===== Previous reports (full width) =====
        ctx["reports_list_html"] = ui.html('')

    # =================================================================
    # Photo viewer dialog — built once, populated per click
    # =================================================================
    with ui.dialog().classes("alert-photo-dialog") as photo_dialog, \
            ui.element("div").classes("alert-photo-shell"):
        with ui.element("div").classes("alert-photo-toolbar"):
            photo_title = ui.html(
                '<div class="alert-photo-title-block">'
                '<div class="t">Photo</div>'
                '<div class="s mono">—</div></div>'
            )
            photo_meta = ui.html('<div class="alert-photo-meta"></div>')
            with ui.element("div").classes("alert-photo-toolbar-spacer"):
                pass
            close_btn = ui.element("button").classes("btn sm flat")
            with close_btn:
                ui.html(
                    '<svg viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" '
                    'stroke-linecap="round" stroke-linejoin="round" '
                    'style="width:14px;height:14px;">'
                    '<line x1="18" y1="6" x2="6" y2="18"/>'
                    '<line x1="6" y1="6" x2="18" y2="18"/></svg>'
                )
                ui.html('<span>Close</span>')
        photo_image = ui.html(
            '<div class="alert-photo-canvas-empty">No photo</div>'
        )
    close_btn.on("click", photo_dialog.close)
    photo_dialog_state["dialog"] = photo_dialog
    photo_dialog_state["image_html"] = photo_image
    photo_dialog_state["title_html"] = photo_title
    photo_dialog_state["meta_html"] = photo_meta

    # =================================================================
    # JS bridge for "open photo for alert" + "open report file"
    # =================================================================
    ui.add_body_html(
        '<script>'
        'window.__open_alert_photo = function(joint, fname){'
        '  if (window.emitEvent) {'
        '    window.emitEvent("open_alert_photo", '
        '      JSON.stringify({joint: joint, fname: fname}));'
        '  }'
        '};'
        'window.__open_report = function(name){'
        '  if (window.emitEvent) window.emitEvent("open_report", name);'
        '};'
        '</script>'
    )

    # All event wiring + refresh logic lives in handlers.wire.
    return _handlers.wire(state, ctx)
