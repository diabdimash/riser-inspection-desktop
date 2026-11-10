




"""Review tab — main work surface.

Flow: select joint from rail → review photos → edit findings →
generate sheets. Bulk extract is available in a collapsible panel.

Composition: this file builds the layout SHELL and composes the
panels — every actual panel (rail, bulk, photo, findings,
fullscreen) and event-handler logic lives in its own sibling module:

* ``rail.py``           — joint list + filter chips + search
* ``photo_panel.py``    — photo viewer + filmstrip + nav controls
* ``findings_panel.py`` — editable findings table + save button
* ``bulk_panel.py``     — bulk auto-rotate + extract panel
* ``fullscreen.py``     — zoom/pan image viewer dialog
* ``handlers.py``       — master orchestration: refresh, render_active,
                          select_joint, save_edits, do_generate, JS
                          bridges (filmstrip / findings / sheet tab)

The panels share state via a ``ctx`` dict that this view creates and
populates during layout build. Each panel's ``build(state, ctx)``
adds its element refs onto ``ctx``; ``handlers.wire(state, ctx)``
attaches all event handlers and returns the ``refresh`` callback.
"""

import logging

from nicegui import ui

from ...state import AppState
from ...widgets.stepper import stepper_html as build_stepper_html

from . import rail, photo_panel, findings_panel, bulk_panel, fullscreen
from . import handlers as _handlers

logger = logging.getLogger(__name__)


def build_review(state: AppState):
    """Build the review tab. Returns refresh function."""

    # Shared context — every panel + handler reads / writes through this
    ctx: dict = {
        # Shortcut to AppState (saves passing it around)
        "state": state,
        # Mutable view-local state
        "selected": {"short": None},
        "photo_idx": {"value": 0},
        "active_filter": {"key": "all"},
        "filters_open": {"value": False},
        "search_query": {"value": ""},
        "findings_buffer": [],
        "findings_dirty": {"value": False},
        "sheet_preview_tab": {"value": ""},
        "bulk_open": {"value": False},
        # Mutable collections (populated during layout / refresh)
        "rail_items": {},      # short → div element
        "chip_refs": {},       # filter key → chip element
        # Bulk panel state — two lists, one per mode. Populated by
        # bulk_panel.render_candidates() each refresh.
        "bulk_check_items_extract": [],   # [(short, checkbox)]
        "bulk_check_items_generate": [],  # [(short, checkbox)]
        "bulk_mode": "extract",
        "bulk_generate_preselect": set(),
        # UI element refs + cross-panel callables — populated by panels
        # and handlers.wire(). See the per-panel docstrings for what
        # each one stores.
    }

    # =================================================================
    # Layout
    # =================================================================
    with ui.element("div").classes("review-shell").style(
        "display:grid;grid-template-columns:320px 1fr;gap:16px;"
        "align-items:start;"
    ):
        # ---- LEFT: rail ----
        rail.build(state, ctx)

        # ---- RIGHT: main column ----
        with ui.element("section").classes("grow"):
            # Stepper — note we use a different variable name from the
            # imported builder function to avoid the name collision
            # the old code had.
            ctx["stepper_el"] = ui.html(
                build_stepper_html(None, "not_started")
            )

            # Bulk extract panel (collapsible)
            bulk_panel.build(state, ctx)

            # Photo viewer panel
            photo_panel.build(state, ctx)

            # Findings panel
            findings_panel.build(state, ctx)

            # Generate CTA / sheet preview swap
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

    # =================================================================
    # Fullscreen image viewer dialog (lives at the page level)
    # =================================================================
    fullscreen.build_fullscreen_dialog(ctx)

    # All event wiring + refresh logic lives in handlers.wire.
    return _handlers.wire(state, ctx)