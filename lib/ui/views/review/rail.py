"""Joint rail panel for the Review tab.
 
Renders the LEFT column of the review tab: joint list with status
indicator + photo count, filter chips (All / Needs attention / Ready /
Extracted / Sheets / Uploaded), inline search box, top progress bar
showing upload completion across the project.
 
Each joint row is clickable and triggers ``ctx["select_joint"]`` which
is set by ``handlers.py`` (it kicks off async photo loading).
 
Public API:
 
* :func:`build` — create the rail layout under the current NiceGUI
  parent and stuff element refs onto ``ctx``.
* :func:`apply_filter` — show/hide rail items per the active filter
  + search query (called by handlers when either changes).
* :func:`render` — full rebuild of rail items (called by master
  refresh after the project changes).
"""
 
import logging
import re
 
from nicegui import ui
 
from ...state import AppState
from ...theme import joint_status_view, side_badges
 
logger = logging.getLogger(__name__)
 
 
# Filter chip definitions: (key, label, predicate(view)). Predicates
# receive the unified status view (stage + qualifiers) so a filter can
# key off the pipeline stage OR a cross-cutting signal like "needs
# attention" (any qualifier present).
FILTERS = [
    ("all",       "All",             lambda v: True),
    ("attention", "Needs attention", lambda v: v["needs_attention"]),
    ("ready",     "Ready",           lambda v: v["stage"] == "ready"),
    ("extracted", "Extracted",       lambda v: v["stage"] == "extracted"),
    ("sheets",    "Sheets",          lambda v: v["stage"] == "sheets"),
    ("uploaded",  "Uploaded",        lambda v: v["stage"] == "uploaded"),
]
 
 
def _natural_key(value):
    """Human/natural sort key so the rail lists joints 1, 2, 10, 100
    (not 1, 10, 100, 2) and groups prefixed IDs sensibly (PAR-29,
    PAR-100, PAR-100B). Mirrors the dashboard's sort; kept local so
    this view stays self-contained."""
    return [
        int(tok) if tok.isdigit() else tok.lower()
        for tok in re.split(r"(\d+)", str(value))
    ]
 
 
def build(state: AppState, ctx: dict) -> None:
    """Build the rail layout under the current parent.
 
    Populates ``ctx`` with: ``rail``, ``rail_count``, ``filter_toggle``,
    ``rail_progress``, ``filters_row``, ``rail_list``, ``rail_empty``,
    ``chip_refs`` (dict of filter key → chip element).
    """
    rail = ui.element("aside").classes("rail")
    ctx["rail"] = rail
    with rail:
        with ui.element("div").classes("rail-head"):
            with ui.element("div").classes("rail-head-row"):
                ui.html('<h3>Joints</h3>')
                ctx["rail_count"] = ui.html('<span class="count">0</span>')
                ctx["filter_toggle"] = ui.element("button") \
                    .classes("rail-filter-toggle")
                with ctx["filter_toggle"]:
                    ui.html(
                        '<svg viewBox="0 0 24 24" fill="none" '
                        'stroke="currentColor" stroke-width="2" '
                        'stroke-linecap="round" stroke-linejoin="round" '
                        'style="width:12px;height:12px;flex:0 0 auto;">'
                        '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 '
                        '12.46 22 3"/>'
                        '</svg>'
                        '<span class="ft-dot"></span>'
                    )
                ctx["filter_toggle"].on(
                    "click", lambda: _toggle_filters(ctx)
                )
            ctx["rail_progress"] = ui.html('')
 
        # Search — raw HTML for full layout control. Quasar's nested
        # input structure makes absolute-positioned icons fragile.
        ui.html(
            '<div class="rail-search">'
            '<svg class="rail-search-icon" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="11" cy="11" r="7"/>'
            '<line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>'
            '<input class="rail-search-input" type="text" '
            'placeholder="Search joint or serial…" '
            'oninput="window.__rail_search(this.value)">'
            '</div>'
        )
 
        ctx["filters_row"] = ui.element("div").classes("rail-filters")
        chip_refs = {}
        with ctx["filters_row"]:
            for key, label, _ in FILTERS:
                chip = ui.element("button").classes("chip")
                if key == "all":
                    chip.classes(add="active")
                with chip:
                    ui.html(f'{label}<span class="c">0</span>')
                chip.on("click", lambda k=key: set_filter(state, ctx, k))
                chip_refs[key] = chip
        ctx["chip_refs"] = chip_refs
 
        ctx["rail_list"] = ui.element("div").classes("rail-list")
        ctx["rail_empty"] = ui.element("div").classes("rail-empty hidden")
        with ctx["rail_empty"]:
            ui.html(
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
                'style="width:32px;height:32px;color:var(--muted-2);opacity:.6;">'
                '<circle cx="11" cy="11" r="8"/>'
                '<line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>'
            )
            ui.html('<div class="rail-empty-title">No matches</div>')
            ui.html(
                '<div class="rail-empty-sub">Try clearing the filter or search.</div>'
            )
            clear_btn = ui.element("button").classes("rail-empty-clear")
            with clear_btn:
                ui.html("Clear filter")
            clear_btn.on(
                "click", lambda: _clear_filter_and_search(state, ctx)
            )
 
    # Rail-search JS bridge handler — uses the global emitEvent set up
    # by view.py; we listen on the server side.
    ui.on("rail_search", lambda e: _on_rail_search(state, ctx, e))
 
 
def render(state: AppState, ctx: dict) -> None:
    """Rebuild the rail items + filter chip counts + progress bar.
 
    Called by ``handlers.refresh`` whenever the project, joint
    statuses, or selection might have changed.
 
    The joint list comes from ``state.known_joints()`` — the set
    discovered by the last prime (config joints UNION on-disk folders),
    read entirely from the cache. This is deliberate: walking the
    project tree here, on the UI thread, is what used to freeze the
    "Building views" step on a single slow Google Drive folder.
    """
    ctx["rail_list"].clear()
    ctx["rail_items"].clear()
    if not state.project:
        return
 
    joints = state.known_joints()
    joints_sorted = sorted(joints, key=lambda j: _natural_key(j.short_number))
 
    counts = {k: 0 for k, _, _ in FILTERS}
    per_status = {}
 
    with ctx["rail_list"]:
        for j in joints_sorted:
            short = j.short_number
            serial = state.project.joint_dict.get(short, "")
            status = state.status_of(short)
            per_status[short] = status
            # One cached detail read serves the filter view, the partial
            # dot, and the "new photos waiting" badge below.
            detail = state.detail_of(short)
            view = joint_status_view(status, detail)
            for k, _, pred in FILTERS:
                if pred(view):
                    counts[k] += 1
 
            cls = f"joint-item stage-{view['stage']}"
            if ctx["selected"]["short"] == short:
                cls += " active"
            item = ui.element("div").classes(cls)
            with item:
                ui.html(f'<span class="num">{short}</span>')
                ui.html(
                    f'<div class="ser-wrap">'
                    f'<div class="ser">{serial or "—"}</div>'
                    f'</div>'
                )
                photos = j.photo_count
                new_photos = detail.get("new_photos", 0)
                photo_cls = "photo-count"
                if photos == 0:
                    photo_cls += " zero"
                if new_photos:
                    photo_cls += " has-new"
                photo_title = (
                    f'{new_photos} new photo'
                    f'{"" if new_photos == 1 else "s"} to extract'
                    if new_photos
                    else f'{photos} photo{"" if photos == 1 else "s"}'
                )
                ui.html(
                    f'<span class="{photo_cls}" '
                    f'title="{photo_title}">'
                    '<svg viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" '
                    'stroke-linecap="round" stroke-linejoin="round" '
                    'style="width:11px;height:11px;flex:0 0 auto;">'
                    '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8'
                    'a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>'
                    '<circle cx="12" cy="13" r="4"/></svg>'
                    f'<span>{photos}</span></span>'
                )
                ui.html(side_badges(view))
            item.on("click", lambda s=short: ctx["select_joint"](s))
            ctx["rail_items"][short] = item
 
    total = counts["all"]
    uploaded = counts.get("uploaded", 0)
    pct = int((uploaded / total) * 100) if total else 0
    ctx["rail_count"].content = (
        f'<span class="count">{total} joint'
        f'{"s" if total != 1 else ""}</span>'
    )
    if total > 0:
        pending = total - uploaded
        ctx["rail_progress"].content = (
            f'<div class="rail-progress-bar">'
            f'<div class="rail-progress-fill" style="width:{pct}%;"></div>'
            f'</div>'
            f'<div class="rail-progress-label">'
            f'<span><strong>{uploaded}</strong> uploaded</span>'
            f'<span class="sep">·</span>'
            f'<span>{pending} pending</span>'
            f'<span class="pct">{pct}%</span>'
            f'</div>'
        )
    else:
        ctx["rail_progress"].content = ''
 
    # Filter chip counts
    for k, label, _ in FILTERS:
        chip = ctx["chip_refs"][k]
        chip.clear()
        with chip:
            ui.html(f'{label}<span class="c">{counts[k]}</span>')
        if k == ctx["active_filter"]["key"]:
            chip.classes(add="active")
 
    # Side-effect for tab badge
    if hasattr(state, "set_tab_count"):
        not_uploaded = sum(
            1 for s in per_status.values() if s != "uploaded"
        )
        state.set_tab_count("review", not_uploaded)
 
    apply_filter(state, ctx)
 
 
def set_filter(state: AppState, ctx: dict, key: str) -> None:
    """Activate a filter chip; updates chip styling + applies filter."""
    ctx["active_filter"]["key"] = key
    for k, chip in ctx["chip_refs"].items():
        if k == key:
            chip.classes(add="active")
        else:
            chip.classes(remove="active")
    # Show a small dot on the filter toggle when a non-default filter
    # is active, so users can tell at a glance even when chips are hidden.
    if key == "all":
        ctx["filter_toggle"].classes(remove="has-active")
    else:
        ctx["filter_toggle"].classes(add="has-active")
    apply_filter(state, ctx)
 
 
def apply_filter(state: AppState, ctx: dict) -> None:
    """Show/hide rail items per the active filter + search query."""
    if not state.project:
        return
    pred = next(
        (p for k, _, p in FILTERS if k == ctx["active_filter"]["key"]),
        lambda s: True,
    )
    q = ctx["search_query"]["value"].lower().strip()
    visible = 0
    for short, item in ctx["rail_items"].items():
        status = state.status_of(short)
        view = joint_status_view(status, state.detail_of(short))
        serial = state.project.joint_dict.get(short, "")
        text_match = (
            (q in short.lower() or q in serial.lower()) if q else True
        )
        if pred(view) and text_match:
            item.classes(remove="hidden")
            visible += 1
        else:
            item.classes(add="hidden")
    if ctx["rail_items"] and visible == 0:
        ctx["rail_empty"].classes(remove="hidden")
        ctx["rail_list"].classes(add="hidden")
    else:
        ctx["rail_empty"].classes(add="hidden")
        ctx["rail_list"].classes(remove="hidden")
 
 
def _toggle_filters(ctx: dict) -> None:
    """Expand/collapse the filter chip row."""
    ctx["filters_open"]["value"] = not ctx["filters_open"]["value"]
    if ctx["filters_open"]["value"]:
        ctx["filters_row"].classes(add="open")
        ctx["filter_toggle"].classes(add="open")
    else:
        ctx["filters_row"].classes(remove="open")
        ctx["filter_toggle"].classes(remove="open")
 
 
def _clear_filter_and_search(state: AppState, ctx: dict) -> None:
    """Reset filter to 'all' and clear search box (state + DOM)."""
    ctx["search_query"]["value"] = ""
    ui.run_javascript(
        'document.querySelectorAll(".rail-search-input")'
        '.forEach(function(el){ el.value = ""; });'
    )
    set_filter(state, ctx, "all")
 
 
def _on_rail_search(state: AppState, ctx: dict, e) -> None:
    ctx["search_query"]["value"] = (
        (e.args or "") if e.args is not None else ""
    )
    apply_filter(state, ctx)