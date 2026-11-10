




"""Review tab layout. The panels live in their own modules.

Everything shares one `ctx` dict: each panel's build() puts its elements
on it, then handlers.wire() hooks up the events and returns `refresh`.
"""

import logging

from nicegui import ui

from ...state import AppState
from ...widgets.stepper import stepper_html as build_stepper_html

from . import rail, photo_panel, findings_panel, bulk_panel, fullscreen
from . import handlers as _handlers

logger = logging.getLogger(__name__)


def build_review(state: AppState):
    """Build the review tab and return its refresh function."""

    # Shared by all panels and handlers.
    ctx: dict = {
        "state": state,
        # View state
        "selected": {"short": None},
        "photo_idx": {"value": 0},
        "active_filter": {"key": "all"},
        "filters_open": {"value": False},
        "search_query": {"value": ""},
        "findings_buffer": [],
        "findings_dirty": {"value": False},
        "sheet_preview_tab": {"value": ""},
        "bulk_open": {"value": False},
        # Filled in during layout and refresh
        "rail_items": {},      # short -> div
        "chip_refs": {},       # filter key -> chip
        # Bulk panel checkboxes, one list per mode
        "bulk_check_items_extract": [],   # [(short, checkbox)]
        "bulk_check_items_generate": [],  # [(short, checkbox)]
        "bulk_mode": "extract",
        "bulk_generate_preselect": set(),
        # Element refs and shared callbacks get added by the panels and handlers.wire().
    }

    # --- Layout ---
    with ui.element("div").classes("review-shell").style(
        "display:grid;grid-template-columns:320px 1fr;gap:16px;"
        "align-items:start;"
    ):
        # Left: rail
        rail.build(state, ctx)

        # Right: main column
        with ui.element("section").classes("grow"):
            ctx["stepper_el"] = ui.html(
                build_stepper_html(None, "not_started")
            )

            bulk_panel.build(state, ctx)

            photo_panel.build(state, ctx)

            findings_panel.build(state, ctx)

            # Generate CTA, swapped for the sheet preview once sheets exist
            with ui.element("div"):
                ctx["generate_cta"] = ui.element("div") \
                    .classes("generate-cta")
                with ctx["generate_cta"]:
                    ctx["cta_inner"] = ui.html('')
                    ctx["btn_generate"] = ui.element("button") \
                        .classes("btn positive lg")
                    with ctx["btn_generate"]:
                        ui.html("Generate sheets")
                    ctx["cta_footer"] = ui.html('')

                ctx["sheet_preview_panel"] = ui.element("div") \
                    .classes("panel hidden")
                with ctx["sheet_preview_panel"]:
                    ctx["sheet_preview_html"] = ui.html('')

    # Fullscreen viewer sits at page level.
    fullscreen.build_fullscreen_dialog(ctx)

    return _handlers.wire(state, ctx)