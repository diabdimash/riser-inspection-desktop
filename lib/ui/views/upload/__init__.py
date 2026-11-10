"""Upload view — Merit cloud platform integration.

Login flow (when no session token), connected view (project + site
picker), pending-uploads queue, recent-uploads history. Uses the
``MeritClient`` service to actually push files.

Public entry point: :func:`build_upload`.
"""

from .view import build_upload

__all__ = ["build_upload"]
