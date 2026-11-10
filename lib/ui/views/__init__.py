"""Views, one subpackage per tab: dashboard, review, single, reports, upload."""

from .dashboard import build_dashboard
from .review import build_review
from .single import build_single
from .reports import build_reports
from .upload import build_upload

__all__ = [
    "build_dashboard",
    "build_review",
    "build_single",
    "build_reports",
    "build_upload",
]
