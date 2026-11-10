"""Dashboard event handlers.

Each handler is a module-level function taking ``ctx`` (and optional
event payload) as parameters. ``view.build_dashboard`` imports them
and attaches them inline to the right UI elements during layout build,
so Quasar reactive bindings (e.g. ``q-checkbox`` ``update:model-value``)
fire correctly and there's no closure-capture juggling.

Handlers:

* :func:`render_table`      — re-render the joints table from
                              ``rows_cache`` filtered through
                              ``view_state``.
* :func:`on_status_toggle`  — flip a single status filter on/off
                              and re-render.
* :func:`set_all_statuses`  — toggle every status filter at once
                              (called by the All / None buttons in the
                              filter menu).
* :func:`on_sort`           — handle a sortable column header click
                              (cycle asc → desc → asc).
* :func:`on_filter_change`  — handle a keystroke in the free-text
                              filter input.
* :func:`do_export`         — write a CSV of currently-visible rows.
* :func:`refresh`           — recompute rows from disk + push to all
                              UI slots. The view returns this from
                              ``build_dashboard``.

``ctx`` carries everything a handler needs: UI element refs (set by
the layout in view.py), view-local mutable state (``view_state``,
``status_filter``, ``rows_cache``), and pure helper callables
(``filter_and_sort``, ``compute_rows``, ``build_table_html``,
``build_kpi_cards``, ``build_progress_panel``, ``label_for``).
"""

import csv
import io
import logging
from datetime import datetime

from nicegui import ui

from ...state import AppState
from ...theme import STATUS_LABELS

logger = logging.getLogger(__name__)


def render_table(ctx: dict, state: AppState) -> None:
    """Re-render the joints table from the current view state."""
    ctx["view_state"]["status_filter"] = ctx["status_filter"]
    rows_filtered = ctx["filter_and_sort"](
        ctx["rows_cache"], ctx["view_state"]
    )
    total = len(ctx["rows_cache"])
    if not state.project:
        ctx["sub_html"].content = (
            '<span class="sub">No project loaded</span>'
        )
    elif (ctx["view_state"]["filter"]
          or any(not v for v in ctx["status_filter"].values())):
        ctx["sub_html"].content = (
            f'<span class="sub">{len(rows_filtered)} of {total} match · '
            f'sorted by {ctx["label_for"](ctx["view_state"]["sort_col"])}'
            f'</span>'
        )
    else:
        ctx["sub_html"].content = (
            f'<span class="sub">{total} total · '
            f'sorted by {ctx["label_for"](ctx["view_state"]["sort_col"])}'
            f'</span>'
        )
    ctx["table_html"].content = ctx["build_table_html"](
        rows_filtered, ctx["view_state"]
    )


def on_status_toggle(ctx: dict, state: AppState,
                     status_key: str, value) -> None:
    """One status checkbox flipped — update filter and re-render."""
    ctx["status_filter"][status_key] = bool(value)
    render_table(ctx, state)


def set_all_statuses(ctx: dict, state: AppState, value: bool) -> None:
    """All / None toggle — set every status filter to ``value``."""
    for k in ctx["status_filter"]:
        ctx["status_filter"][k] = value
    for cb in ctx["cb_refs"].values():
        cb.value = value
    render_table(ctx, state)


def on_sort(ctx: dict, state: AppState, e) -> None:
    """Sort header click — cycle asc → desc → asc on repeat clicks."""
    col = e.args if isinstance(e.args, str) else (
        e.args[0]
        if isinstance(e.args, (list, tuple)) and e.args else None
    )
    if not col:
        return
    vs = ctx["view_state"]
    if vs["sort_col"] == col:
        vs["sort_dir"] = "desc" if vs["sort_dir"] == "asc" else "asc"
    else:
        vs["sort_col"] = col
        vs["sort_dir"] = "asc"
    render_table(ctx, state)


def on_filter_change(ctx: dict, state: AppState, e) -> None:
    """Free-text filter input changed — apply and re-render."""
    text = e.args if isinstance(e.args, str) else ""
    ctx["view_state"]["filter"] = (text or "").strip()
    render_table(ctx, state)


def do_export(ctx: dict, state: AppState) -> None:
    """Export currently-visible rows as a CSV download."""
    if not state.project:
        ui.notify("Load a project first", type="warning")
        return
    rows = ctx["filter_and_sort"](ctx["rows_cache"], ctx["view_state"])
    if not rows:
        ui.notify("No rows to export", type="warning")
        return
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Joint", "Serial", "Status", "Photos",
                "Findings", "Max Cond", "Last Action"])
    for r in rows:
        w.writerow([
            r["short"], r["serial"],
            STATUS_LABELS.get(r["status"], r["status"]),
            r["photos_str"], r["findings_str"],
            r["max_cond"] or "",
            r["last_str"],
        ])
    data = buf.getvalue().encode("utf-8")
    fname = f"joints_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    try:
        ui.download(data, fname, "text/csv")
    except TypeError:
        try:
            ui.download(src=data, filename=fname)
        except Exception as e:
            ui.notify(f"Could not start download: {e}", type="negative")
            return
    ui.notify(f"Exported {len(rows)} rows", type="positive")


async def do_create_joint_folders(ctx: dict, state: AppState) -> None:
    """Show which joint folders are missing from the project folder, and
    create them once confirmed. Folders that exist are left alone."""
    from html import escape

    from ....joint_folders import create_joint_folders, plan_joint_folders

    project = state.project
    if not project:
        ui.notify("Load a project first", type="warning")
        return
    if not project.joint_dict:
        ui.notify("The config has no joints (Short# / Serial table)", type="warning")
        return

    plan = plan_joint_folders(project)
    if not plan.to_create and not plan.invalid:
        ui.notify(
            f"All {len(plan.existing)} joint folders already exist", type="info"
        )
        return

    lines = []
    if plan.to_create:
        names = ", ".join(escape(n) for n in plan.to_create)
        lines.append(
            f"<b>{len(plan.to_create)}</b> to create: "
            f'<span class="mono">{names}</span>'
        )
    if plan.existing:
        lines.append(f"{len(plan.existing)} already there, left as they are")
    for name, why in plan.invalid:
        lines.append(f"Can't create <b>{escape(name)}</b>: {escape(why)}")

    with ui.dialog() as confirm, ui.element("div").classes("panel confirm-card"):
        ui.html(
            '<div class="confirm-title">Create joint folders?</div>'
            '<div class="confirm-body">'
            f'In <span class="mono">{escape(str(plan.root))}</span>, one folder '
            "per joint in the config, ready for its photos.<br><br>"
            + "<br>".join(lines)
            + "</div>"
        )
        with ui.element("div").classes("confirm-actions"):
            c_cancel = ui.element("button").classes("btn sm")
            with c_cancel:
                ui.html("Cancel")
            if plan.to_create:
                c_ok = ui.element("button").classes("btn sm positive")
                with c_ok:
                    ui.html(f"Create {len(plan.to_create)}")
                c_ok.on("click", lambda: confirm.submit(True))
    c_cancel.on("click", lambda: confirm.submit(False))
    confirm.open()
    if not await confirm:
        return

    result = create_joint_folders(project)
    if result.failed:
        ui.notify(
            f"Created {len(result.created)}; failed: "
            + "; ".join(f"{n} ({e})" for n, e in result.failed),
            type="negative", multi_line=True,
        )
    else:
        ui.notify(f"Created {len(result.created)} joint folders", type="positive")
    state.invalidate_all()
    state.refresh_views()


def refresh(ctx: dict, state: AppState) -> None:
    """Recompute rows from disk + push to every UI slot.

    Called when a project is (re)loaded — the top-level shell wraps
    this in a no-arg lambda so it can pass it to the tab loader.
    """
    if not state.project:
        return
    ctx["rows_cache"], counts = ctx["compute_rows"](state)
    ctx["kpi_html"].content = ctx["build_kpi_cards"](
        counts["total"], counts["uploaded"],
        counts["ready"], counts["pending"],
    )
    ctx["progress_html"].content = ctx["build_progress_panel"](counts)
    render_table(ctx, state)
    if hasattr(state, "set_tab_count"):
        state.set_tab_count("review", counts["total"] - counts["uploaded"])
        state.set_tab_count("upload", counts["pending"])