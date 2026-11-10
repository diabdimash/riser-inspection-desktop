"""Dashboard view — at-a-glance KPI cards + sortable joint table.

Public entry point: :func:`build_dashboard`. View internals live in
``view.py`` (single file; the dashboard is small enough not to warrant
splitting into rail/handlers/etc.).
"""

from .view import build_dashboard

__all__ = ["build_dashboard"]
