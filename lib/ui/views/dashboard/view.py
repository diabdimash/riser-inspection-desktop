"""Dashboard tab: KPIs, project progress, joints table.

The joints table is one ui.html block, sort clicks and filter typing come
back through JS emitEvent and ui.on. Handlers from handlers.py are attached
inline during the layout build, otherwise the Quasar checkbox bindings don't fire.
"""

import logging
import re
from datetime import datetime

from nicegui import ui

from ...state import AppState
from ...theme import joint_status_view, side_badges, activity_chips, cond_badge
from ...theme.status import STAGE_LABEL
from . import handlers as h

logger = logging.getLogger(__name__)

# Sortable columns: (key, label, width)
_COLS = [
    ("short",     "Joint",         "90px"),
    ("serial",    "Serial number", "200px"),
    ("status",    "Status",        "110px"),
    ("attention", "Attention",     "170px"),
    ("photos",    "Photos",        "100px"),
    ("findings",  "Findings",      "100px"),
    ("max_cond",  "Max cond",      "100px"),
    ("last",      "Last action",   "170px"),
]

_STATUS_ORDER = {"uploaded": 0, "generated": 1, "extracted": 2,
                 "ready": 3, "incomplete": 4, "not_started": 5}


def build_dashboard(state: AppState):
    """Build the dashboard tab. Returns a no-arg refresh()."""

    ctx: dict = {
        "view_state": {"sort_col": "short", "sort_dir": "asc", "filter": ""},
        "rows_cache": [],
        "status_filter": {
            "uploaded": True, "sheets": True, "extracted": True,
            "ready": True, "none": True,
        },
        # pure helpers the handlers use
        "build_kpi_cards":      _kpi_cards,
        "build_progress_panel": _progress_panel,
        "build_table_html":     _build_table_html,
        "label_for":            _label_for,
        "filter_and_sort":      _filter_and_sort,
        "compute_rows":         _compute_rows,
    }

    # ---- KPI cards ----
    ctx["kpi_html"] = ui.html(_kpi_cards(0, 0, 0, 0))

    # ---- Project progress ----
    ctx["progress_html"] = ui.html(_progress_panel({
        "uploaded": 0, "generated": 0, "extracted": 0,
        "ready": 0, "incomplete": 0, "not_started": 0,
    }))

    # ---- Joints panel ----
    with ui.element("div").classes("panel"):
        with ui.element("div").classes("panel-header"):
            ui.html('<h2>Joints</h2>')
            ctx["sub_html"] = ui.html(
                '<span class="sub">No project loaded</span>'
            )
            with ui.element("div").classes("right"):
                # raw <input> so it gets the .input height (28px) instead of
                # fighting q-input's wrapper
                ui.html(
                    '<input class="input" placeholder="Filter joints…" '
                    'oninput="emitEvent(\'dash_filter\', this.value)" '
                    'style="width:220px;height:28px;">'
                )
                # filter button, opens a menu with status checkboxes
                btn_filter = ui.button() \
                    .props("flat dense no-caps").classes("btn sm flat")
                with btn_filter:
                    ui.html(
                        '<span style="display:inline-flex;'
                        'align-items:center;gap:6px;">'
                        '<svg class="icon" viewBox="0 0 24 24">'
                        '<line x1="3" y1="6" x2="21" y2="6"/>'
                        '<line x1="3" y1="12" x2="15" y2="12"/>'
                        '<line x1="3" y1="18" x2="9" y2="18"/></svg>'
                        'Filter'
                        '</span>'
                    )
                    with ui.menu().classes("filter-menu") \
                            .props("anchor='bottom right' self='top right'"):
                        ui.html(
                            '<div class="filter-menu-title">Show statuses</div>'
                        )
                        cb_refs = {}
                        for skey in ["uploaded", "sheets", "extracted",
                                     "ready", "none"]:
                            with ui.element("div").classes("filter-menu-row"):
                                # pass on_change to the constructor, newer NiceGUI
                                # doesn't fire .on("update:model-value") for these
                                cb = ui.checkbox(
                                    STAGE_LABEL[skey], value=True,
                                    on_change=lambda e, k=skey:
                                        h.on_status_toggle(
                                            ctx, state, k, e.value
                                        ),
                                )
                                cb_refs[skey] = cb
                        with ui.element("div").classes("filter-menu-actions"):
                            btn_all = ui.element("button") \
                                .classes("btn sm flat")
                            with btn_all:
                                ui.html("All", tag='span')
                            btn_none = ui.element("button") \
                                .classes("btn sm flat")
                            with btn_none:
                                ui.html("None", tag='span')
                ctx["cb_refs"] = cb_refs

                btn_folders = ui.element("button").classes("btn sm")
                with btn_folders:
                    ui.html(
                        '<span style="display:inline-flex;'
                        'align-items:center;gap:6px;">'
                        '<svg class="icon" viewBox="0 0 24 24">'
                        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8'
                        'a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
                        '<line x1="12" y1="11" x2="12" y2="16"/>'
                        '<line x1="9.5" y1="13.5" x2="14.5" y2="13.5"/></svg>'
                        'Create joint folders'
                        '</span>'
                    )

                btn_export = ui.element("button").classes("btn sm")
                with btn_export:
                    ui.html(
                        '<span style="display:inline-flex;'
                        'align-items:center;gap:6px;">'
                        '<svg class="icon" viewBox="0 0 24 24">'
                        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
                        '<polyline points="7 10 12 15 17 10"/>'
                        '<line x1="12" y1="15" x2="12" y2="3"/></svg>'
                        'Export CSV'
                        '</span>'
                    )
        # Whole table as one ui.html block
        ctx["table_html"] = ui.html(_empty_table_html())

    # ---- Wire button + JS bridge handlers ----
    btn_all.on("click", lambda: h.set_all_statuses(ctx, state, True))
    btn_none.on("click", lambda: h.set_all_statuses(ctx, state, False))
    btn_export.on("click", lambda: h.do_export(ctx, state))
    btn_folders.on("click", lambda: h.do_create_joint_folders(ctx, state))

    # JS bridge events for sort + filter input
    ui.on("dash_sort",   lambda e: h.on_sort(ctx, state, e))
    ui.on("dash_filter", lambda e: h.on_filter_change(ctx, state, e))

    return lambda: h.refresh(ctx, state)


# --- HTML builders (pure, no state or events) ---

def _legend_html() -> str:
    """Legend above the joints table: what the B / P badges and colours mean.
    Uses the real .side-badge swatches so it always matches the table."""
    swatches = [
        ("none", "Empty"),
        ("ready", "Photos in"),
        ("extracted", "Extracted"),
        ("sheets", "Sheet ready"),
        ("uploaded", "Uploaded"),
    ]
    chips = "".join(
        f'<span class="lg-item"><span class="side-badge stage-{s}"></span>'
        f'<span class="lg-lbl">{lbl}</span></span>'
        for s, lbl in swatches
    )
    return (
        '<div class="dash-legend">'
        '<span class="lg-keys">'
        '<span class="side-badge key">B</span> Box side'
        '<span class="lg-sep">·</span>'
        '<span class="side-badge key">P</span> Pin side'
        '</span>'
        f'<span class="lg-swatches">{chips}</span>'
        '</div>'
    )


def _empty_table_html() -> str:
    return (
        _legend_html()
        + '<div class="tbl-wrap"><table class="tbl">'
        '<thead><tr>'
        + "".join(
            '<th class="sortable"'
            + (f' style="width:{w};"' if w else '')
            + f'>{lbl}<span class="sort-arrow"></span></th>'
            for _, lbl, w in _COLS
        )
        + '</tr></thead>'
        '<tbody>'
        '<tr><td colspan="8" style="text-align:center;padding:32px;'
        'color:var(--muted);">No joints to display. '
        'Load a project to begin.</td></tr>'
        '</tbody></table></div>'
    )


def _build_table_html(rows: list, view_state: dict) -> str:
    th_cells = []
    for col_key, col_label, col_width in _COLS:
        arrow = ''
        if view_state["sort_col"] == col_key:
            arrow = ' ↑' if view_state["sort_dir"] == 'asc' else ' ↓'
        style_attr = f' style="width:{col_width};"' if col_width else ''
        th_cells.append(
            f'<th class="sortable"{style_attr} '
            f"onclick=\"emitEvent('dash_sort', '{col_key}')\">"
            f'{col_label}<span class="sort-arrow">{arrow}</span></th>'
        )
    thead = '<thead><tr>' + "".join(th_cells) + '</tr></thead>'

    if not rows:
        body = (
            '<tr><td colspan="8" style="text-align:center;padding:32px;'
            'color:var(--muted);">No joints match the current filter.</td></tr>'
        )
    else:
        tr = []
        for r in rows:
            tr.append(
                '<tr>'
                f'<td class="mono">{r["short"]}</td>'
                f'<td class="mono">{r["serial"]}</td>'
                f'<td>{side_badges(r["view"])}</td>'
                f'<td class="att-cell">{activity_chips(r["view"])}</td>'
                f'<td>{r["photos_str"]}</td>'
                f'<td>{r["findings_str"]}</td>'
                f'<td>{cond_badge(r["max_cond"]) if r["max_cond"] else "—"}</td>'
                f'<td>{r["last_str"]}</td>'
                '</tr>'
            )
        body = "".join(tr)

    return (
        _legend_html()
        + '<div class="tbl-wrap"><table class="tbl">'
        f'{thead}<tbody>{body}</tbody></table></div>'
    )


def _kpi_cards(total: int, uploaded: int, ready: int, pending: int) -> str:
    pct_uploaded = (100 * uploaded / total) if total else 0
    return (
        '<div class="dash-grid">'
          f'<div class="stat">'
            f'<div class="lbl">Total joints</div>'
            f'<div class="num">{total}</div>'
            f'<div class="sub">in current project</div>'
          f'</div>'
          f'<div class="stat acc-uploaded">'
            f'<div class="lbl">Uploaded</div>'
            f'<div class="num">{uploaded}</div>'
            f'<div class="sub">{pct_uploaded:.0f}% complete</div>'
          f'</div>'
          f'<div class="stat acc-ready">'
            f'<div class="lbl">Ready</div>'
            f'<div class="num">{ready}</div>'
            f'<div class="sub">Photos in, not extracted</div>'
          f'</div>'
          f'<div class="stat acc-pending">'
            f'<div class="lbl">Pending</div>'
            f'<div class="num">{pending}</div>'
            f'<div class="sub">Sheets ready, not uploaded</div>'
          f'</div>'
        '</div>'
    )


def _progress_panel(c: dict) -> str:
    real_total = sum(c.get(k, 0) for k in
                     ("uploaded", "generated", "extracted",
                      "ready", "incomplete", "not_started"))
    pct_total = real_total or 1

    def pct(k):
        return 100 * c.get(k, 0) / pct_total

    uploaded = c.get("uploaded", 0)
    if real_total == 0:
        sub_text = 'No joints loaded'
    else:
        remaining = 100 - 100 * uploaded / pct_total
        sub_text = (f'{uploaded} / {real_total} uploaded · '
                    f'{remaining:.0f}% remaining')

    return (
        '<div class="panel mb-12">'
          '<div class="panel-pad">'
            '<div style="display:flex;align-items:baseline;'
                  'justify-content:space-between;margin-bottom:10px;">'
              '<h3 class="section-title" style="margin:0;">Project progress</h3>'
              f'<div class="text-mono small" style="color:var(--muted);">'
              f'{sub_text}</div>'
            '</div>'
            '<div class="progress-bar split" style="height:8px;margin-bottom:12px;">'
              f'<span class="seg-uploaded"   style="width:{pct("uploaded"):.2f}%;"></span>'
              f'<span class="seg-generated"  style="width:{pct("generated"):.2f}%;"></span>'
              f'<span class="seg-extracted"  style="width:{pct("extracted"):.2f}%;"></span>'
              f'<span class="seg-ready"      style="width:{pct("ready"):.2f}%;"></span>'
              f'<span class="seg-incomplete" style="width:{pct("incomplete"):.2f}%;"></span>'
            '</div>'
            '<div class="progress-legend">'
              f'<span class="item"><span class="dot" style="background:#15803d;"></span>Uploaded · {c.get("uploaded",0)}</span>'
              f'<span class="item"><span class="dot" style="background:#2563eb;"></span>Sheets ready · {c.get("generated",0)}</span>'
              f'<span class="item"><span class="dot" style="background:#0891b2;"></span>Extracted · {c.get("extracted",0)}</span>'
              f'<span class="item"><span class="dot" style="background:#ea580c;"></span>Ready · {c.get("ready",0)}</span>'
              f'<span class="item"><span class="dot" style="background:#d97706;"></span>Incomplete · {c.get("incomplete",0)}</span>'
              f'<span class="item"><span class="dot" style="background:#cbd5e1;"></span>Not started · {c.get("not_started",0)}</span>'
            '</div>'
          '</div>'
        '</div>'
    )


def _label_for(col: str) -> str:
    for k, lbl, _ in _COLS:
        if k == col:
            return lbl.lower()
    return col


def _natural_key(value):
    """Natural sort key for joint IDs and serials ("2" < "10", "PAR-29" < "PAR-100").

    Splitting on digit runs puts str at even positions and int at odd ones,
    so any two keys compare fine.
    """
    return [
        int(tok) if tok.isdigit() else tok.lower()
        for tok in re.split(r"(\d+)", str(value))
    ]


def _filter_and_sort(rows: list, view_state: dict) -> list:
    flt = (view_state.get("filter") or "").strip().lower()
    status_filter = view_state.get("status_filter") or {}
    out = rows
    if flt:
        out = [r for r in out if flt in r["short"].lower()
               or flt in r["serial"].lower()]
    if status_filter:
        out = [r for r in out if status_filter.get(r["stage"], True)]
    col = view_state["sort_col"]
    rev = view_state["sort_dir"] == "desc"

    def keyfn(r):
        if col == "status":
            return r.get("stage_order", 99)
        if col == "attention":
            # most urgent first by top qualifier rank
            # (warn < extract < review < pending), 9 when clean
            quals = r["view"].get("qualifiers", [])
            ranks = {"warn": 0, "extract": 1, "review": 2, "pending": 3}
            return min((ranks.get(q["kind"], 9) for q in quals), default=9)
        # always a float so None and datetimes compare, returning "" for None
        # crashed the sort
        if col == "last":
            v = r.get("last")
            return v.timestamp() if v else 0.0
        v = r.get(col)
        # Numeric columns (photos / findings / max_cond) sort as numbers.
        if isinstance(v, (int, float)):
            return v
        # text columns sort naturally, see _natural_key
        return _natural_key(v if v is not None else "")

    return sorted(out, key=keyfn, reverse=rev)


def _compute_rows(state: AppState):
    rows = []
    counts = {"total": 0, "uploaded": 0, "ready": 0, "pending": 0,
              "generated": 0, "extracted": 0, "incomplete": 0,
              "not_started": 0}

    project = state.project
    if not project:
        return rows, counts

    for short in sorted(project.joint_dict.keys()):
        serial = project.joint_dict.get(short, "?")
        status = state.status_of(short)

        # everything comes from the cached detail record (warmed by AppState.prime),
        # so we don't walk joint folders on the UI thread
        rec = state.detail_of(short)
        photos = rec["photo_count"]
        findings = rec["findings"]
        max_cond = rec["max_cond"]
        last = (datetime.fromtimestamp(rec["last_mtime"])
                if rec["last_mtime"] else None)

        # "Partial" = extraction started but a side is missing, pending says
        # which one ("Box side pending")
        view = joint_status_view(status, rec)

        rows.append({
            "short": short, "serial": serial, "status": status,
            "stage": view["stage"], "stage_order": view["stage_order"],
            "view": view,
            "photos": photos,
            "photos_str": f"{photos} / 4" if photos else "—",
            "findings": findings,
            "findings_str": str(findings) if findings else "—",
            "max_cond": max_cond,
            "last": last,
            "last_str": _fmt_time(last),
        })

        counts["total"] += 1
        counts[status] = counts.get(status, 0) + 1
        # "pending" = ready_to_upload, same rule as the upload tab so the counts match
        if view["ready_to_upload"]:
            counts["pending"] += 1

    return rows, counts


def _fmt_time(dt):
    if not dt:
        return "—"
    now = datetime.now()
    delta = now - dt
    secs = delta.total_seconds()
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{int(secs // 3600)} hr ago"
    if secs < 7 * 86400:
        return dt.strftime("%a %H:%M")
    return dt.strftime("%b %d %H:%M")