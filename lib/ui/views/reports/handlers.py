"""Reports event handlers — refresh, generate, open-photo, open-report.

The reports tab has four event-driven entry points:

* ``refresh()`` — recompute KPIs, alerts, activity, reports list, and
  push them into the four ``ui.html`` slots in the layout.
* ``generate_report()`` — invoke the Excel report writer, then refresh.
* ``on_open_alert_photo`` — JS bridge handler: open the source photo
  for an alert in the modal dialog.
* ``on_open_report`` — JS bridge handler: stream a generated report
  back to the browser as a download.

The :func:`wire` function attaches all of these to the layout's UI
elements (read from ``ctx``) and returns the ``refresh`` callback
the tab loader uses.
"""

import json
import logging
from datetime import datetime
from typing import Callable

from nicegui import ui
from PIL import Image

from ...services.reports import write_excel_report
from ...services.collectors import collect_alerts
from ...state import AppState
from ....slow_io import DriveTimeout, run_with_timeout

from .kpi_strip import kpi_strip
from .alerts_panel import alerts_panel, alerts_panel_empty
from .activity_panel import activity_panel, activity_panel_empty
from .reports_list import reports_list_panel

logger = logging.getLogger(__name__)

# How long the Reports tab waits for the project's files.
REPORTS_SECS = 120


def wire(state: AppState, ctx: dict) -> Callable[[], None]:
    """Attach handlers and return the ``refresh`` callback.

    ``ctx`` must be populated by ``view.build_reports`` with:

    * ``kpi_html``, ``alerts_html``, ``activity_html``,
      ``reports_list_html`` — the four ui.html slots
    * ``btn_generate`` — the Generate button
    * ``photo_dialog_state`` — dict with ``dialog``, ``image_html``,
      ``title_html``, ``meta_html`` for the alert-photo modal
    """

    def refresh():
        if not state.project:
            ctx["kpi_html"].content = kpi_strip(0, None, 0, 0)
            ctx["alerts_html"].content = alerts_panel_empty(state_loaded=False)
            ctx["activity_html"].content = activity_panel_empty()
            ctx["reports_list_html"].content = ''
            return
        # Reading every joint's files can take a long time on Google
        # Drive. Done in the background: on the page's own thread it held
        # up the whole app after every load, long enough for the browser
        # to lose its connection.
        ui.timer(0, _refresh_from_disk, once=True)

    async def _refresh_from_disk():
        try:
            contents = await run_with_timeout(
                _panels_from_disk, timeout=REPORTS_SECS,
                what="the project's _output folder")
        except DriveTimeout:
            ctx["alerts_html"].content = (
                '<div class="panel-empty">The project folder did not answer '
                'in time. Press Refresh to try again.</div>'
            )
            return
        except Exception:
            logger.exception("Reports refresh failed")
            ctx["alerts_html"].content = (
                '<div class="panel-empty">The reports could not be read. '
                'Press Refresh to try again.</div>'
            )
            return
        for key, html in contents.items():
            ctx[key].content = html

    def _panels_from_disk() -> dict:
        """Every Reports panel's HTML, read from the project folder.
        Runs in a background thread; touches no page elements."""
        alerts = collect_alerts(state)
        c4 = sum(1 for a in alerts if a["condition"] == 4)
        c5 = sum(1 for a in alerts if a["condition"] >= 5)

        rdir = state.project.reports_dir
        report_files = []
        if rdir.exists():
            try:
                report_files = sorted(
                    [f for f in rdir.iterdir()
                     if f.is_file() and f.name.lower().startswith("daily")
                     and f.suffix.lower() in (".xlsx", ".md")],
                    key=lambda f: f.stat().st_mtime, reverse=True
                )
            except Exception:
                pass

        last_dt = None
        if report_files:
            try:
                last_dt = datetime.fromtimestamp(
                    report_files[0].stat().st_mtime
                )
            except Exception:
                pass

        return {
            "kpi_html": kpi_strip(len(report_files), last_dt, c4, c5),
            "alerts_html": alerts_panel(alerts),
            "activity_html": activity_panel(state),
            "reports_list_html": reports_list_panel(report_files),
        }

    def generate_report():
        if not state.project:
            ui.notify("Load project first", type="warning")
            return
        try:
            path = write_excel_report(state)
            if path is None:
                ui.notify("No data to report on yet.", type="info")
                return
            ui.notify(f"Report saved · {path.name}", type="positive")
            refresh()
        except Exception as e:
            ui.notify(str(e), type="negative")
            logger.exception("Excel report error")

    def on_open_alert_photo(e):
        try:
            payload = (json.loads(e.args)
                       if isinstance(e.args, str) else e.args)
            joint = payload.get("joint", "")
            fname = payload.get("fname", "")
        except Exception:
            return
        _open_photo(state, joint, fname, ctx["photo_dialog_state"])

    def on_open_report(e):
        """Stream a generated report back to the browser as a download."""
        if not state.project:
            return
        name = (e.args or "").strip()
        if not name:
            return
        path = state.project.reports_dir / name
        if not path.exists():
            ui.notify(f"Report not found: {name}", type="negative")
            return
        try:
            ui.download(str(path))
        except Exception as exc:
            ui.notify(f"Could not open report: {exc}", type="negative")

    ctx["btn_generate"].on("click", generate_report)
    ui.on("open_alert_photo", on_open_alert_photo)
    ui.on("open_report", on_open_report)

    return refresh


def _open_photo(state: AppState, joint: str, fname: str,
                dlg_state: dict) -> None:
    """Look up the source photo on disk and load it into the dialog.

    Tries ``project_root/<joint>/<fname>`` first, falls back to
    ``output_dir/<joint>/<fname>``. Notifies with a warning if the
    photo can't be found.
    """
    dialog = dlg_state.get("dialog")
    image_el = dlg_state.get("image_html")
    title_el = dlg_state.get("title_html")
    meta_el = dlg_state.get("meta_html")
    if not (dialog and image_el and title_el and meta_el):
        return
    if not state.project or not joint or not fname:
        ui.notify("No source photo available for this finding.",
                  type="warning")
        return

    photo_path = state.project.project_root / joint / fname
    if not photo_path.exists():
        alt = state.project.output_dir / joint / fname
        if alt.exists():
            photo_path = alt
        else:
            ui.notify(f"Photo not found: {fname}", type="negative")
            return

    try:
        img = Image.open(str(photo_path))
        img.load()
        from ...services.photo_io import pil_to_src
        src = pil_to_src(img, max_size=1600)
    except Exception as e:
        logger.exception("Failed to load alert photo")
        ui.notify(f"Could not load photo: {e}", type="negative")
        return

    title_el.content = (
        '<div class="alert-photo-title-block">'
        f'<div class="t">Joint {joint}</div>'
        f'<div class="s mono">{fname}</div></div>'
    )
    meta_el.content = (
        '<div class="alert-photo-meta">'
        f'<span class="text-muted small">'
        f'{photo_path.stat().st_size // 1024} KB</span></div>'
    )
    image_el.content = (
        f'<div class="alert-photo-canvas"><img src="{src}" /></div>'
    )
    dialog.open()
