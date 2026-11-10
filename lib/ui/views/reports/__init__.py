"""Reports view — daily inspection reports + condition alerts.

Composition: KPI strip with at-a-glance numbers (total reports, last
generated, cond 4 / cond 5 totals) → Daily report action bar (one-click
generate/regenerate the Excel report) → Alerts panel (cond 4 / 5
findings, click to open the originating photo) + Activity feed (recent
extractions / generations / uploads, side-by-side with alerts) →
Previous reports list (download links).

Public entry point: :func:`build_reports`.

Data collection (``collect_alerts``, ``collect_joints``, ...) and the
Excel writer (``write_excel_report``) live in ``services/`` so the
view module just composes layout and wires events.
"""

from .view import build_reports

__all__ = ["build_reports"]
