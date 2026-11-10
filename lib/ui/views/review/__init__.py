"""Review view — main work surface.

Composition: joint rail (left) + photo viewer + findings panel +
stepper + bulk extract + sheet preview. Wires per-tab event handlers
and re-renders against AppState.

Public entry point: :func:`build_review`.

The view file is still substantial (~1500 lines) but every piece of
shared / reusable HTML it once built has been lifted into widgets/ —
``stepper``, ``findings_header``, ``sheet_preview``, ``xlsx_grid``,
``editable_findings_table`` — and every operation it triggers
(extraction, generation, lazy load) lives in services/. What's left
in ``view.py`` is genuinely view-specific: layout assembly, refresh
plumbing, and the closures that wire UI events to those services.

Future work: split ``view.py`` further into ``rail.py``,
``photo_panel.py``, ``findings_panel.py``, ``bulk_panel.py``,
``handlers.py``. Holding off on that until natural boundaries appear in
practice — premature splitting just adds import noise.
"""

from .view import build_review

__all__ = ["build_review"]
