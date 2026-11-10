"""Reports tab layout. Panel HTML is in the sibling modules, events in handlers.wire."""

import logging

from nicegui import ui

from ...state import AppState
from ...theme.icons import ICON_GENERATE
from . import handlers as _handlers

logger = logging.getLogger(__name__)


def build_reports(state: AppState):
    """Build the reports tab. Returns refresh function."""

    ctx: dict = {}

    # shared with the alerts panel click handler so it can open any finding's photo
    photo_dialog_state = {"dialog": None, "image_html": None,
                          "title_html": None, "meta_html": None}
    ctx["photo_dialog_state"] = photo_dialog_state

    # --- Outer shell ---
    with ui.element("div").classes("reports-shell"):

        # --- KPI strip ---
        ctx["kpi_html"] = ui.html('')

        # --- Daily report action bar ---
        # title and sub need separate ui.html calls, in one wrapper the h3 is
        # block level and pushes the span onto its own line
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

        # --- Alerts + activity side by side ---
        with ui.element("div").classes("alerts-activity-row"):
            ctx["alerts_html"] = ui.html('')
            ctx["activity_html"] = ui.html('')

        # --- Previous reports ---
        ctx["reports_list_html"] = ui.html('')

    # --- Photo viewer dialog, built once and filled per click ---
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

    # --- JS bridge for opening an alert photo or a report file ---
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

    # event wiring and refresh live in handlers.wire
    return _handlers.wire(state, ctx)
