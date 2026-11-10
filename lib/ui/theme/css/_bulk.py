"""Bulk extract panel CSS.

The bulk panel currently uses inline styles only — no class-based CSS
rules of its own. This module exists so the CSS package layout
matches the architecture diagram; if you add any ``.bulk-*`` classes
in the future, put their styles here and they'll be picked up
automatically by ``css/__init__.py``.
"""

CSS = r"""
/* (empty — bulk panel styles are inline; add .bulk-* rules here when needed) */
"""
