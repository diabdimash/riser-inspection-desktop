"""Upload tab — Merit login and pending uploads.

Standardized to match the design language of Review and Dashboard:
- Polished login card (centered, branded)
- Panels with .panel-header (title + sub + right action)
- Pending and Recently-uploaded panels share the same row grid so
  their columns align vertically when scrolling between them
- Empty states with SVG icons (no emojis)
- Outer layout uses flex column + gap (avoids the .mb-N tailwind conflict)
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path

from nicegui import ui

from ....sheet_configs import get_config
from ...state import AppState
from ...theme import status_pill
from . import handlers as _handlers

logger = logging.getLogger(__name__)


# =====================================================================
# SVG icons used in this tab — defined once at module level
# =====================================================================
_ICON_LOCK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:28px;height:28px;">'
    '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
    '<path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
)
_ICON_USER = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'class="merit-field-icon">'
    '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>'
    '<circle cx="12" cy="7" r="4"/></svg>'
)
_ICON_KEY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'class="merit-field-icon">'
    '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
    '<path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
)
_ICON_INBOX_EMPTY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:36px;height:36px;color:var(--muted-2);opacity:.55;">'
    '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
    '<path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89'
    'A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>'
)
_ICON_FOLDER_EMPTY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:36px;height:36px;color:var(--muted-2);opacity:.55;">'
    '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9'
    'a2 2 0 0 1 2 2z"/></svg>'
)
_ICON_UPLOAD = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:13px;height:13px;flex:0 0 auto;">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
    '<polyline points="17 8 12 3 7 8"/>'
    '<line x1="12" y1="3" x2="12" y2="15"/></svg>'
)
_ICON_EXTERNAL = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'style="width:11px;height:11px;flex:0 0 auto;">'
    '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
    '<polyline points="15 3 21 3 21 9"/>'
    '<line x1="10" y1="14" x2="21" y2="3"/></svg>'
)


# =====================================================================
# Helpers
# =====================================================================
def _site_label(state: AppState) -> str:
    """Resolve the merit site to a human-friendly name. Falls back to
    the raw site ID, then to em-dash.

    Resolution order:
      1. state._merit_site_name_cache[site_id]  — populated by
         _ensure_site_name() after login (this is the only path that
         actually surfaces the real Merit name — the project model
         doesn't carry it)
      2. project.merit_site_name / site_name / merit_site — defensive,
         in case some future config exposes the name directly
      3. project.merit_site_id — raw ID, last-resort fallback
    """
    proj = getattr(state, "project", None)
    if not proj:
        return "—"
    site_id = getattr(proj, "merit_site_id", None)
    cache = getattr(state, "_merit_site_name_cache", None) or {}
    if site_id and site_id in cache:
        return cache[site_id]
    return (
        getattr(proj, "merit_site_name", None)
        or getattr(proj, "site_name", None)
        or getattr(proj, "merit_site", None)
        or site_id
        or "—"
    )


async def _ensure_site_name(state: AppState, merit_bar, email: str) -> None:
    """Fetch the friendly site name from Merit and update the status bar.

    MeritClient.get_sites() returns [{id, name, account, account_id}, ...].
    We cache the entire id→name mapping on state so subsequent project
    switches (to a different site under the same account) resolve
    instantly without another round trip.

    Silently no-ops if the user is not authenticated, no project is
    loaded, the cache is already populated for this site, or the
    Merit call fails (network issue, etc.). In every failure case the
    status bar continues to show whatever _site_label() resolved to
    on the initial render — typically the raw site ID — which is the
    correct fallback behavior.
    """
    proj = getattr(state, "project", None)
    if not proj or not state.merit_auth:
        return
    site_id = getattr(proj, "merit_site_id", None)
    if not site_id:
        return
    cache = getattr(state, "_merit_site_name_cache", None) or {}
    if site_id in cache:
        return  # already resolved on a previous refresh

    try:
        from ....merit.client import MeritClient
        client = MeritClient(state.merit_auth)
        loop = asyncio.get_event_loop()
        sites = await loop.run_in_executor(None, client.get_sites)
        # Build the full lookup at once — cheaper than re-fetching when
        # the user switches between projects on different sites
        new_cache = dict(cache)
        for s in sites or []:
            sid = s.get("id")
            name = s.get("name")
            if sid and name:
                new_cache[sid] = name
        state._merit_site_name_cache = new_cache

        resolved = new_cache.get(site_id)
        if resolved:
            # Re-render the status bar with the friendly name
            merit_bar.content = _merit_status_bar(email, resolved)
    except Exception as e:
        logger.debug("Could not resolve Merit site name: %s", e)


def _merit_inspection_url(state: AppState, iid: str) -> str:
    """Best-effort URL builder for a Merit inspection page.

    Real Merit URLs look like:
       https://merit.mertonriser.com/inspection-details.html?inspectionid=<uuid>

    Resolution order for the base host:
      1. state.merit_auth.inspection_url(iid) — full URL if MeritAuth provides it
      2. state.merit_auth.base_url           — base host attribute, if set
      3. MERIT_BASE_URL environment variable — base host
      4. https://merit.mertonriser.com       — sensible default
    """
    if not iid:
        return ""
    auth = getattr(state, "merit_auth", None)
    # 1. full-URL helper on auth
    if auth and hasattr(auth, "inspection_url"):
        try:
            url = auth.inspection_url(iid)
            if url:
                return url
        except Exception:
            pass
    # 2-4. base host with three fallbacks
    base = (
        (getattr(auth, "base_url", None) if auth else None)
        or os.environ.get("MERIT_BASE_URL", "").strip()
        or "https://merit.mertonriser.com"
    ).rstrip("/")
    return f"{base}/inspection-details.html?inspectionid={iid}"


def _view_link(url: str) -> str:
    """Render a small 'View' pill that opens an external Merit page.
    Returns an empty string when no URL is available so the action cell
    just stays clean instead of showing a dead link."""
    if not url:
        return ''
    return (
        f'<a href="{url}" target="_blank" rel="noopener" '
        f'class="upload-view-link" title="Open in Merit">'
        f'<span>View</span>{_ICON_EXTERNAL}</a>'
    )


def _read_marker(state: AppState, short: str) -> dict:
    """Read MERIT_{short}.json marker for an already-uploaded joint.
    Returns {} if missing or unreadable, so callers can use .get().

    Checks both the new technical/ subfolder location and the legacy
    joint-root location, so pre-2026-05 uploads are still recognized.
    """
    proj = getattr(state, "project", None)
    if not proj:
        return {}
    from ....output_paths import merit_json_read_path
    p = merit_json_read_path(proj.output_dir, short)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def build_upload(state: AppState):
    """Build the upload tab. Returns refresh function."""

    # =================================================================
    # Outer shell: flex column with gap (no margin classes — sidesteps
    # the .mb-N Tailwind name collision)
    # =================================================================
    upload_shell = ui.element("div").classes("upload-shell")

    with upload_shell:

        # =============================================================
        # DISCONNECTED VIEW — polished centered login card
        # =============================================================
        disconnected_view = ui.element("div").classes("merit-login-wrap")
        with disconnected_view:
            with ui.element("div").classes("merit-login-card"):
                with ui.element("div").classes("merit-login-header"):
                    ui.html(
                        f'<div class="merit-login-icon">{_ICON_LOCK}</div>'
                    )
                    ui.html('<h2>Sign in to Merit</h2>')
                    ui.html(
                        '<p>Authenticate to enable uploading inspection '
                        'sheets to the Merit cloud platform.</p>'
                    )

                with ui.element("div").classes("merit-login-body"):
                    # Email
                    with ui.element("div").classes("merit-field"):
                        ui.html('<label>Email</label>')
                        with ui.element("div").classes("merit-field-input"):
                            ui.html(_ICON_USER)
                            merit_email = ui.input(
                                value=os.environ.get("MERIT_EMAIL", "")
                            ).props("borderless dense").classes("input")
                    # Password
                    with ui.element("div").classes("merit-field"):
                        ui.html('<label>Password</label>')
                        with ui.element("div").classes("merit-field-input"):
                            ui.html(_ICON_KEY)
                            merit_pass = ui.input(
                                value=os.environ.get("MERIT_PASSWORD", ""),
                                password=True,
                                password_toggle_button=True,
                            ).props("borderless dense").classes("input")

                    login_btn = ui.element("button").classes(
                        "btn primary lg merit-login-btn"
                    )
                    with login_btn:
                        ui.html("Sign in")
                    login_status = ui.html('')

        # =============================================================
        # CONNECTED VIEW — Merit banner, pending panel, recent panel
        # =============================================================
        connected_view = ui.element("div").classes("hidden upload-connected")
        with connected_view:
            # Merit status banner
            merit_bar = ui.html('')

            # ---- Pending uploads panel ----
            pending_panel = ui.element("div").classes("panel")
            with pending_panel:
                with ui.element("div").classes("panel-header"):
                    pending_title = ui.html(
                        '<h2>Pending uploads</h2>'
                        '<span class="sub">No project loaded</span>'
                    )
                    with ui.element("div").classes("right"):
                        btn_refresh = ui.element("button").classes("btn sm flat")
                        with btn_refresh:
                            ui.html("Refresh")
                        btn_select_all = ui.element("button").classes("btn sm")
                        with btn_select_all:
                            ui.html("Select all")
                        btn_clear = ui.element("button").classes("btn sm")
                        with btn_clear:
                            ui.html("Clear")

                # Sticky table header — same grid as rows
                ui.html(
                    '<div class="upload-header-row">'
                    '<div></div>'
                    '<div>Joint</div>'
                    '<div>Serial number</div>'
                    '<div>Sheets</div>'
                    '<div>Status</div>'
                    '<div style="text-align:right;">Action</div>'
                    '</div>'
                )

                pending_list = ui.element("div").classes("upload-list")

                # Sticky-style action bar at bottom
                with ui.element("div").classes("upload-action-bar"):
                    batch_msg = ui.html(
                        '<span class="upload-action-status">'
                        'Ready · 0 joints queued</span>'
                    )
                    btn_upload = ui.element("button").classes(
                        "btn positive upload-action-btn"
                    )
                    with btn_upload:
                        ui.html(_ICON_UPLOAD)
                        ui.html('<span>Upload selected</span>')

            # ---- Recently uploaded ----
            recent_panel = ui.html('')

    # ---- State refs ----
    pending_check_items: list = []
    row_refs: dict = {}

    # =================================================================
    # Refresh
    # =================================================================
    def refresh():
        if state.merit_auth:
            disconnected_view.classes(add="hidden")
            connected_view.classes(remove="hidden")
        else:
            disconnected_view.classes(remove="hidden")
            connected_view.classes(add="hidden")
            return

        email = getattr(state.merit_auth, "email", None) \
            or os.environ.get("MERIT_EMAIL", "")
        site_label = _site_label(state)
        merit_bar.content = _merit_status_bar(email, site_label)
        # If we're still showing the raw site ID, fetch the friendly name
        # from Merit asynchronously and re-render the bar in place. We
        # don't block the rest of refresh() on this — pending uploads
        # render immediately with the ID, then the bar upgrades a moment
        # later when get_sites() returns.
        if state.project and site_label == getattr(
            state.project, "merit_site_id", None
        ):
            asyncio.create_task(_ensure_site_name(state, merit_bar, email))

        pending_list.clear()
        pending_check_items.clear()
        row_refs.clear()

        if not state.project:
            with pending_list:
                with ui.element("div").classes("upload-empty"):
                    ui.html(_ICON_FOLDER_EMPTY)
                    ui.html('<div class="upload-empty-title">'
                            'No project loaded</div>')
                    ui.html('<div class="upload-empty-sub">'
                            'Open a project from the header to see pending '
                            'sheets ready to upload.</div>')
            pending_title.content = (
                '<h2>Pending uploads</h2>'
                '<span class="sub">No project loaded</span>'
            )
            batch_msg.content = (
                '<span class="upload-action-status">—</span>'
            )
            recent_panel.content = ''
            return

        from ....output_paths import spreadsheets_dir, joint_dir as _joint_dir
        from ...state.status_view import ready_to_upload

        # A joint is uploadable per the ONE shared definition —
        # ready_to_upload(detail): all four photo types + all three
        # sheets (BOX/PIN/MAIN_TUBE) + not uploaded. This is the same
        # predicate the dashboard count and the rail use, read from the
        # warmed cache, so the list, every count derived from it (header
        # sub-count, queued count, tab badge), and the dashboard can't
        # disagree. Iterates the project's joints — the same set the
        # dashboard shows.
        pending = [
            s for s in sorted(state.project.joint_dict.keys())
            if ready_to_upload(state.detail_of(s))
        ]

        sheet_count = 0
        with pending_list:
            for short in pending:
                serial = state.project.joint_dict.get(short, "?")
                new_jdir = spreadsheets_dir(state.project.output_dir, short)
                legacy_jdir = _joint_dir(state.project.output_dir, short)

                def _sheet_exists(fn):
                    return (new_jdir / fn).exists() or (legacy_jdir / fn).exists()

                sheets = [tag for tag, fn in [
                    ("BOX", f"BOX_{short}.xlsx"),
                    ("PIN", f"PIN_{short}.xlsx"),
                    ("MAIN_TUBE", f"MAIN_TUBE_{short}.xlsx"),
                ] if _sheet_exists(fn)]
                sheet_count += len(sheets)

                row_div = ui.element("div").classes("upload-row")
                with row_div:
                    cb = ui.checkbox(value=False)
                    ui.html(f'<span class="num">{short}</span>')
                    ui.html(f'<span class="ser">{serial}</span>')
                    ui.html(
                        '<div class="files-sum">'
                        + "".join(
                            f'<span class="sheet-tag">{t}</span>' for t in sheets
                        )
                        + '</div>'
                    )
                    pill_el = ui.html(
                        '<span class="pill s-not_started">'
                        '<span class="dot"></span>Queued</span>'
                    )
                    # Action cell starts EMPTY for queued rows — the bulk
                    # action bar handles the upload, so a per-row action
                    # would be misleading. The cell fills in once the row
                    # finishes uploading (View link).
                    action_el = ui.html(
                        '<div class="right-action"></div>'
                    )

                pending_check_items.append((short, cb))
                row_refs[short] = {
                    "pill": pill_el, "action": action_el, "row": row_div
                }

            if not pending:
                with ui.element("div").classes("upload-empty"):
                    ui.html(_ICON_INBOX_EMPTY)
                    ui.html('<div class="upload-empty-title">'
                            'Nothing pending</div>')
                    ui.html('<div class="upload-empty-sub">'
                            'All generated sheets have been uploaded. Generate '
                            'new sheets in the Review tab to queue them here.'
                            '</div>')

        pending_title.content = (
            '<h2>Pending uploads</h2>'
            f'<span class="sub">{len(pending)} joint'
            f'{"s" if len(pending) != 1 else ""} · '
            f'{sheet_count} sheet{"s" if sheet_count != 1 else ""} '
            'queued</span>'
        )
        batch_msg.content = (
            f'<span class="upload-action-status">'
            f'<strong>{len(pending)}</strong> joint'
            f'{"s" if len(pending) != 1 else ""} queued · '
            f'<strong>{sheet_count}</strong> sheet'
            f'{"s" if sheet_count != 1 else ""} ready</span>'
        )
        recent_panel.content = _recent_uploads_html(state)

        if hasattr(state, "set_tab_count"):
            state.set_tab_count("upload", len(pending))

    # ---- Build ctx for the handlers module to receive shared refs ----
    ctx = {
        "state": state,
        "merit_email": merit_email,
        "merit_pass": merit_pass,
        "login_status": login_status,
        "pending_check_items": pending_check_items,
        "row_refs": row_refs,
        # set after refresh is defined below — handlers use ctx["refresh"]()
        "refresh": None,
        "set_error": _set_error,
        "read_marker": _read_marker,
        "merit_inspection_url": _merit_inspection_url,
        "view_link": _view_link,
    }
    ctx["refresh"] = refresh

    # ---- Login ----
    # Pass the (sync) handler DIRECTLY — no asyncio.create_task wrapper.
    # Wrapping detaches it from the click event's slot stack, breaking
    # `ui.notify`.
    login_btn.on("click", lambda: _handlers.do_login(ctx))

    # ---- Selection helpers ----
    btn_refresh.on("click", lambda: refresh())
    btn_select_all.on(
        "click",
        lambda: [setattr(cb, 'value', True) for _, cb in pending_check_items]
    )
    btn_clear.on(
        "click",
        lambda: [setattr(cb, 'value', False) for _, cb in pending_check_items]
    )

    # ---- Upload run (delegated to handlers.do_upload) ----
    # Async handler passed DIRECTLY (no asyncio.create_task wrapper).
    # We wrap `do_upload(ctx)` in a small async closure so the .on()
    # handler is itself a coroutine FUNCTION (which NiceGUI awaits
    # within the click event's slot context). A plain
    # `lambda: do_upload(ctx)` would return a coroutine object from a
    # sync function and miss NiceGUI's coroutine-function detection.
    async def _on_upload_click():
        await _handlers.do_upload(ctx)
    btn_upload.on("click", _on_upload_click)

    return refresh


# =====================================================================
# HTML helpers
# =====================================================================
def _merit_status_bar(email, site_label) -> str:
    """Banner shown at the top of the connected view. site_label is the
    resolved site name (or fallback)."""
    if not email:
        return ''
    return (
        '<div class="merit-status-bar">'
        '<div class="badge-circle">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="3" stroke-linecap="round" stroke-linejoin="round" '
        'style="width:16px;height:16px;">'
        '<polyline points="20 6 9 17 4 12"/></svg>'
        '</div>'
        '<div class="body">'
        f'<div class="t">Connected to Merit · '
        f'<span>{site_label}</span></div>'
        f'<div class="s">Logged in as '
        f'<span class="text-mono">{email}</span></div>'
        '</div>'
        '</div>'
    )


def _set_error(pill, action, row, msg):
    if pill:
        pill.content = (
            '<span class="pill s-error">'
            '<span class="dot"></span>Failed</span>'
        )
    if action:
        action.content = (
            f'<div class="right-action">'
            f'<a class="upload-retry-link" title="{msg}">Retry</a></div>'
        )
    if row:
        row.classes(remove="uploading")
        row.classes(add="error")


def _recent_uploads_html(state: AppState) -> str:
    """Render the 'Recently uploaded' panel using the SAME grid as the
    pending panel so columns align vertically.

    Layout (6 columns, matches .upload-row):
       [empty] | Joint | Serial | Inspection ID | Uploaded | View link

    Shows ALL uploaded markers (no cap) — the page itself scrolls if
    the list grows long. Sorted newest-first by marker mtime.
    """
    if not state.project:
        return ''
    markers = []
    out = state.project.output_dir
    if out.exists():
        for d in out.iterdir():
            if not d.is_dir():
                continue
            mfile = d / f"MERIT_{d.name}.json"
            if mfile.exists():
                try:
                    data = json.loads(mfile.read_text(encoding="utf-8"))
                    markers.append((d.name, mfile.stat().st_mtime, data))
                except Exception:
                    pass
    markers.sort(key=lambda x: -x[1])
    # No cap — show every uploaded joint we have a marker for

    if not markers:
        return ''

    rows_html = []
    for short, mtime, data in markers:
        serial = state.project.joint_dict.get(short, "?")
        iid = data.get("inspection_id") or data.get("id") or ""
        ts = datetime.fromtimestamp(mtime).strftime("%b %d · %H:%M")
        url = _merit_inspection_url(state, iid)
        view = _view_link(url) if url else (
            '<span class="text-muted small">—</span>'
        )
        rows_html.append(
            '<div class="upload-row recent">'
            '<div></div>'
            f'<span class="num">{short}</span>'
            f'<span class="ser">{serial}</span>'
            f'<span class="text-mono small text-muted iid-cell" '
            f'title="Inspection ID">{iid or "—"}</span>'
            f'<span class="text-muted small">{ts}</span>'
            f'<div class="right-action">{view}</div>'
            '</div>'
        )

    n = len(markers)
    return (
        '<div class="panel">'
        '<div class="panel-header">'
        '<h2>Recently uploaded</h2>'
        f'<span class="sub">{n} joint{"s" if n != 1 else ""} '
        f'uploaded · newest first</span>'
        '</div>'
        '<div class="upload-header-row">'
        '<div></div>'
        '<div>Joint</div>'
        '<div>Serial number</div>'
        '<div>Inspection ID</div>'
        '<div>Uploaded</div>'
        '<div style="text-align:right;">Action</div>'
        '</div>'
        '<div class="upload-list">'
        + ''.join(rows_html) +
        '</div>'
        '</div>'
    )