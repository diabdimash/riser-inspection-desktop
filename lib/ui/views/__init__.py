"""Views layer — pages / tabs of the Riser Inspection System.

Each subpackage is a self-contained tab: public entry point
``build_<tab>``, internal layout in ``view.py``, and (in the future)
sub-panels split out as the natural boundaries emerge.

Tabs:

* ``dashboard``  — at-a-glance KPI cards + sortable joint table
* ``review``     — main inspection workflow (rail / photos / findings /
                   sheet generation)
* ``single``     — quick photo-by-photo or joint-batch extraction
                   without a project
* ``reports``    — daily Excel reports, condition alerts, activity feed
* ``upload``     — Merit cloud platform integration (login + uploads)

Top-level imports (from ``lib.ui.__init__``) come straight through here::

    from .views import (build_dashboard, build_review, build_single,
                        build_reports, build_upload)
"""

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
