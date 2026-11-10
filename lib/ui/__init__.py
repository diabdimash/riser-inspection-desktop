"""Riser Inspection System — UI package.

Modular NiceGUI interface, restyled to match the v2 design:
    ui/
      __init__.py    ← this file: shell (header, project strip, tabs)
      state.py       ← shared state management
      theme.py       ← design system CSS + small render helpers
      helpers.py     ← image/excel utilities + finding row builders
      dashboard.py   ← KPIs + progress + joints panel
      review.py      ← rail + stepper + photo + findings + generate
      upload.py      ← Merit login / pending uploads
      reports.py     ← KPIs + alerts + activity + reports list
      single.py      ← one-off photo test
"""

import asyncio
import logging
import os
import time
from pathlib import Path

from nicegui import ui

from ..slow_io import DriveTimeout, call_with_timeout
from .state import AppState
from .theme import CSS, STATUS_LABELS
from .views import (
    build_dashboard, build_review, build_upload,
    build_single, build_reports,
)

logger = logging.getLogger(__name__)
state = AppState()


_TABS = [
    ("dashboard", "Dashboard", False),
    ("review",    "Review",    True),
    ("upload",    "Upload",    True),
    ("reports",   "Reports",   False),
    ("single",    "Single Photo", False),
]


def _build_ui():
    """Assemble the complete UI."""

    # ---- Strip NiceGUI's default flex-row classes from the content
    # container so our header / strip / tabs / page panels stack
    # full-width vertically. -----
    ui.query('.nicegui-content').classes(
        remove='row q-pa-md gap-4 items-start items-center justify-center'
    ).classes(add='column items-stretch') \
     .style('padding:0;gap:0;width:100%;max-width:none;')
    ui.query('.q-page').style('padding:0;')

    # ---- Head: fonts + global CSS ----
    ui.add_head_html(
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?'
        'family=Inter:wght@400;500;600;700&'
        'family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">'
    )
    ui.add_head_html(f"<style>{CSS}</style>")

    # ---- Header ----
    with ui.element("header").classes("app-header"):
        ui.html(
            '<div class="brand">'
            '<span class="mark"></span>'
            'Riser Inspection System'
            '</div>'
        )
        ui.element("div").classes("header-spacer")

        with ui.element("div").classes("header-loader"):
            ui.html('<span class="label">Project folder</span>')
            path_input = ui.input(placeholder=r"G:\My Drive\Project_Folder") \
                .props("borderless dense dark")
            # Browse button — opens server-side folder picker.
            # The whole content (icon + label) is wrapped in ONE
            # inline-flex span. Using a single self-contained span
            # avoids relying on display:contents flattening of
            # NiceGUI's <div class="nicegui-html"> wrapper, which
            # has been unreliable across versions.
            browse_btn = ui.element("button").classes("load-btn")
            with browse_btn:
                ui.html(
                    '<span class="lbtn-inner">'
                    '<svg viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" '
                    'stroke-linecap="round" stroke-linejoin="round" '
                    'style="width:13px;height:13px;flex:0 0 auto;">'
                    '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
                    '</svg>'
                    '<span>Browse</span>'
                    '</span>'
                )
            # Load button — primary action
            load_btn = ui.element("button").classes("load-btn load-primary")
            with load_btn:
                ui.html('<span class="lbtn-inner"><span>Load</span></span>')
            # Refresh button — re-scan disk status for all joints
            # (the cache's manual escape hatch for files changed
            # outside the app). No-ops when no project is loaded.
            refresh_btn = ui.element("button").classes("load-btn")
            with refresh_btn:
                ui.html(
                    '<span class="lbtn-inner">'
                    '<svg viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" '
                    'stroke-linecap="round" stroke-linejoin="round" '
                    'style="width:13px;height:13px;flex:0 0 auto;">'
                    '<polyline points="23 4 23 10 17 10"/>'
                    '<polyline points="1 20 1 14 7 14"/>'
                    '<path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 '
                    '4.36A9 9 0 0 0 20.49 15"/></svg>'
                    '<span>Refresh</span>'
                    '</span>'
                )

    # ---- Project strip ----
    project_strip = ui.element("div").classes("project-strip")
    with project_strip:
        project_info = ui.html(
            'No project loaded — paste a folder path above or click Browse, '
            'then press Load'
        ).classes("project-strip-inner empty")
        # "Synced HH:MM" hint — when the status cache was last warmed.
        # The overview (counts, pills, rail) is read from that cache,
        # so this tells the user how fresh it is and that Refresh
        # re-scans. External changes (teammates on Drive) aren't
        # auto-detected; this keeps that honest. Pinned to the strip's
        # right end, out of the layout, so it never moves anything else.
        synced_label = ui.html('<span class="synced-hint"></span>').classes("synced-slot")

    # ---- Tab bar ----
    panels: dict = {}
    buttons: dict = {}
    counts: dict = {}

    def switch(key: str):
        for k, p in panels.items():
            if k == key:
                p.classes(remove="hidden")
            else:
                p.classes(add="hidden")
        for k, b in buttons.items():
            if k == key:
                b.classes(add="active")
            else:
                b.classes(remove="active")

    with ui.element("nav").classes("tabbar"):
        with ui.element("div").classes("tabbar-inner"):
            for key, label, has_count in _TABS:
                btn = ui.element("button").classes("tab")
                with btn:
                    ui.html(f"<span>{label}</span>")
                    if has_count:
                        counts[key] = ui.html('<span class="count">0</span>')
                btn.on("click", lambda k=key: switch(k))
                buttons[key] = btn

    def set_tab_count(key: str, n: int):
        if key in counts:
            counts[key].content = f'<span class="count">{n}</span>'

    state.register_tab_count_setter(set_tab_count)

    # ---- Tab panels ----
    panel_dash = ui.element("main").classes("page")
    with panel_dash:
        refresh_dash = build_dashboard(state)
    panels["dashboard"] = panel_dash

    panel_review = ui.element("main").classes("page wide hidden")
    with panel_review:
        refresh_review = build_review(state)
    panels["review"] = panel_review

    panel_upload = ui.element("main").classes("page hidden")
    with panel_upload:
        refresh_upload = build_upload(state)
    panels["upload"] = panel_upload

    panel_reports = ui.element("main").classes("page hidden")
    with panel_reports:
        refresh_reports = build_reports(state)
    panels["reports"] = panel_reports

    panel_single = ui.element("main").classes("page hidden")
    with panel_single:
        build_single()
    panels["single"] = panel_single

    # Register each tab's refresh so state.refresh_views() (a real
    # method now, not a monkeypatched attribute) can bring every tab's
    # cached rendering up to date. Used by cross-tab actions — e.g. a
    # Merit upload changes a joint's status the dashboard pill AND the
    # review rail must reflect immediately, not on the next manual
    # Refresh.
    state.on_refresh(refresh_dash)
    state.on_refresh(refresh_review)
    state.on_refresh(refresh_upload)
    state.on_refresh(refresh_reports)

    buttons["dashboard"].classes(add="active")

    # =================================================================
    # Project info strip rendering (single-line, centered)
    # =================================================================
    def render_project_info():
        if not state.project:
            project_info.classes(add="empty")
            project_info.content = (
                'No project loaded — paste a folder path above or click '
                'Browse, then press Load'
            )
            return

        p = state.project
        items = []

        def item(k, v, mono=False):
            v = v or "—"
            v_cls = "proj-v mono" if mono else "proj-v"
            items.append(
                f'<div class="proj-item">'
                f'<span class="proj-k">{k}</span>'
                f'<span class="{v_cls}">{v}</span>'
                f'</div>'
            )

        item("Project", p.project_code, mono=True)
        item("Model", p.riser_model)
        item("Client", p.client)
        item("Rig", p.rig)
        if p.inspectors:
            item("Inspectors", ", ".join(p.inspectors))
        item("Joints", str(len(p.joint_dict)))

        project_info.classes(remove="empty")
        project_info.content = "".join(items)

    # =================================================================
    # Folder picker dialog
    # =================================================================
    async def open_folder_picker():
        # Resolve start path
        start = (path_input.value or "").strip().strip('"').strip("'")
        if start:
            try:
                p = Path(start).expanduser()
                if p.exists() and p.is_dir():
                    start_path = p
                elif p.parent.exists():
                    start_path = p.parent
                else:
                    start_path = Path.home()
            except Exception:
                start_path = Path.home()
        else:
            start_path = Path.home()

        # Detect available drive letters on Windows so the user can
        # jump between C: / D: / G: etc. without having to navigate
        # up to a virtual "Computer" root (Path.parent stops at the
        # drive root). Empty list on Mac/Linux — drives strip hides.
        drives: list[Path] = []
        if os.name == "nt":
            for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                root = Path(f"{letter}:\\")
                try:
                    if root.exists():
                        drives.append(root)
                except OSError:
                    # exists() can raise on disconnected mapped drives
                    pass

        # Two paths tracked separately:
        #   cur["path"]      — the folder currently being viewed
        #                      (changes on Up/Home/double-click/drive)
        #   selected["path"] — the folder that will be returned when
        #                      Select is clicked. Defaults to cur,
        #                      but a single-click on a row in the
        #                      list sets it to that row's folder
        #                      (same OS file picker convention).
        cur = {"path": start_path}
        selected = {"path": start_path}

        with ui.dialog() as dialog:
            with ui.element("div").classes("folder-picker"):
                # header
                with ui.element("div").classes("fp-header"):
                    ui.html(
                        '<h3>Select project folder</h3>'
                        '<div class="sub">Pick the folder that contains your '
                        '<span class="mono">_config.xlsx</span> and joint '
                        'subfolders.</div>'
                    )
                # Path bar — two rows:
                #   1. nav controls (drive chips + Up + Home)
                #   2. the current path (full width of its own row,
                #      so long paths get more breathing room)
                with ui.element("div").classes("fp-pathbar"):
                    with ui.element("div").classes("fp-pathbar-nav"):
                        # Drive strip — only on Windows, only when 2+ drives
                        drive_btns: dict[str, "ui.element"] = {}
                        if len(drives) >= 2:
                            with ui.element("div").classes("fp-drives"):
                                for drive in drives:
                                    d_btn = ui.element("button") \
                                        .classes("fp-drive")
                                    with d_btn:
                                        # "C:" not "C:\\" — cleaner label
                                        ui.html(drive.drive or str(drive),
                                                tag='span')
                                    d_btn.on(
                                        "click",
                                        lambda d=drive: navigate(d),
                                    )
                                    drive_btns[str(drive).rstrip("\\")] = d_btn
                        up_btn = ui.element("button").classes("btn sm")
                        with up_btn:
                            ui.html(
                                '<span style="display:inline-flex;align-items:center;'
                                'gap:6px;line-height:1;">'
                                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                                'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                                'style="width:13px;height:13px;">'
                                '<polyline points="18 15 12 9 6 15"/></svg>'
                                'Up'
                                '</span>'
                            )
                        home_btn = ui.element("button").classes("btn sm")
                        with home_btn:
                            ui.html(
                                '<span style="display:inline-flex;align-items:center;'
                                'gap:6px;line-height:1;">'
                                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                                'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                                'style="width:13px;height:13px;">'
                                '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
                                '<polyline points="9 22 9 12 15 12 15 22"/></svg>'
                                'Home'
                                '</span>'
                            )
                    path_text = ui.html('')
                # list
                list_div = ui.element("div").classes("fp-list")
                # Footer — stacks vertically: selected path on top
                # (full width, ellipsis-truncated), action buttons on
                # the bottom right. Decoupling these means long paths
                # never push the buttons off-screen.
                with ui.element("div").classes("fp-footer"):
                    sel_html = ui.html('')
                    with ui.element("div").classes("fp-actions"):
                        cancel_btn = ui.element("button").classes("btn")
                        with cancel_btn:
                            ui.html("Cancel", tag='span')
                        select_btn = ui.element("button").classes("btn primary")
                        with select_btn:
                            ui.html("Select this folder", tag='span')

        def _wrap_at_separators(s: str) -> str:
            """Insert U+200B (zero-width space) after each path
            separator so the browser only line-breaks at separators,
            never mid-segment. Combined with `word-break: keep-all;
            overflow-wrap: normal` on the target element, this
            guarantees lines like:
                G:\\Shared drives\\
                5.1 - Field Operations\\
                1. Project Folder Structure
            instead of mid-word breaks like ``Field Op / erations``."""
            return s.replace("/", "/\u200b").replace("\\", "\\\u200b")

        def refresh_list():
            cur_path = cur["path"]
            cur_path_str = str(cur_path)
            sel_path_str = str(selected["path"])
            # Both the path bar (current folder being viewed) and the
            # footer (currently SELECTED folder — may differ if user
            # single-clicked a row) get the full path. We insert
            # zero-width spaces after each separator so the path
            # only wraps at separators when the line is too long.
            cur_wrapped = _wrap_at_separators(cur_path_str)
            sel_wrapped = _wrap_at_separators(sel_path_str)
            path_text.content = (
                f'<div class="path-text" title="{cur_path_str}">'
                f'{cur_wrapped}</div>'
            )
            sel_html.content = (
                '<div class="selected-path">'
                '<span class="k">Selected</span>'
                f'<span class="v" title="{sel_path_str}">{sel_wrapped}</span>'
                '</div>'
            )
            # Mark the active drive button so the user can see at a
            # glance which drive they're on.
            if drive_btns:
                cur_drive = (cur_path.drive or "").rstrip("\\").rstrip(":")
                for key, db in drive_btns.items():
                    key_letter = key.rstrip(":")
                    if key_letter.upper() == cur_drive.upper():
                        db.classes(add="active")
                    else:
                        db.classes(remove="active")
            list_div.clear()
            with list_div:
                try:
                    # Read in the background with a time limit: a folder on
                    # Google Drive that does not answer must not freeze the
                    # page (see _list_subfolders).
                    try:
                        folders = call_with_timeout(
                            _list_subfolders, cur_path,
                            timeout=BROWSE_SECS, what=cur_path_str)
                    except DriveTimeout:
                        ui.html(
                            '<div class="fp-error">This folder did not answer '
                            'in time. If it is on Google Drive, check that '
                            'Drive is running, then open it again.</div>'
                        )
                        return
                    if not folders:
                        ui.html(
                            '<div class="fp-empty">'
                            'This folder has no subfolders.</div>'
                        )
                    for entry, has_config in folders:

                        # Filled folder glyph reads better than the
                        # outline at 16px — accent fill for projects,
                        # muted gray for plain folders.
                        if has_config:
                            icon_svg = (
                                '<svg viewBox="0 0 24 24" '
                                'fill="var(--accent)" '
                                'stroke="var(--accent)" stroke-width="1" '
                                'stroke-linejoin="round" '
                                'style="width:16px;height:16px;">'
                                '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
                                '</svg>'
                            )
                        else:
                            icon_svg = (
                                '<svg viewBox="0 0 24 24" '
                                'fill="var(--muted-3)" '
                                'stroke="var(--muted-2)" stroke-width="1" '
                                'stroke-linejoin="round" '
                                'style="width:16px;height:16px;">'
                                '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
                                '</svg>'
                            )
                        tag_html = (
                            '<span class="project-tag">PROJECT</span>'
                            if has_config else ''
                        )
                        # Hover-revealed chevron — no chrome by default,
                        # subtle ">" only when the user is over the row.
                        chev_svg = (
                            '<svg class="chev" viewBox="0 0 24 24" '
                            'fill="none" stroke="currentColor" '
                            'stroke-width="2" stroke-linecap="round" '
                            'stroke-linejoin="round" '
                            'style="width:13px;height:13px;">'
                            '<polyline points="9 18 15 12 9 6"/></svg>'
                        )

                        # Mark this row as the selected one if its
                        # path matches the tracked selection. CSS
                        # styles .fp-entry.selected with an accent
                        # background so the user can see what will
                        # be returned when they click Select.
                        row_classes = "fp-entry"
                        if entry == selected["path"]:
                            row_classes += " selected"
                        btn = ui.element("button").classes(row_classes)
                        with btn:
                            ui.html(
                                '<span class="fp-entry-inner">'
                                f'<span class="ico">{icon_svg}</span>'
                                f'<span class="name">{entry.name}</span>'
                                f'{tag_html}'
                                f'{chev_svg}'
                                '</span>'
                            )
                        # Single-click selects, "double-click" (two
                        # clicks on the same row within 400 ms)
                        # navigates. We detect dbl-click manually
                        # because re-rendering the row on the first
                        # click destroys the DOM node, breaking the
                        # browser's native dblclick event coalescing.
                        btn.on("click", lambda e=entry: pick(e))
                except PermissionError:
                    ui.html(
                        '<div class="fp-error">Permission denied.</div>'
                    )
                except Exception as ex:
                    ui.html(
                        f'<div class="fp-error">{ex}</div>'
                    )

        # Manual double-click detection — record (path, timestamp)
        # of the last single-click. If the next click hits the same
        # path within DBLCLICK_MS milliseconds, treat as a double-
        # click and navigate; otherwise just update the selection.
        # This works around NiceGUI's flaky native dblclick event
        # (re-rendering on the first click destroys the DOM node
        # the second click would have landed on).
        DBLCLICK_MS = 400
        last_pick = {"path": None, "t": 0.0}

        def pick(p: Path):
            """Single-click handler. Updates the selection. If this
            is the second click on the same row within DBLCLICK_MS,
            also navigates into the folder."""
            now = time.monotonic() * 1000  # ms
            is_dbl = (
                last_pick["path"] == p
                and (now - last_pick["t"]) <= DBLCLICK_MS
            )
            last_pick["path"] = p
            last_pick["t"] = now
            if is_dbl:
                navigate(p)
            else:
                selected["path"] = p
                refresh_list()

        def navigate(p: Path):
            """Double-click / Up / Home / drive button handler — change
            the folder being viewed. Selection resets to the new
            current folder so Select returns this directory if the
            user doesn't pick a row inside it."""
            cur["path"] = p
            selected["path"] = p
            refresh_list()

        def go_up():
            parent = cur["path"].parent
            if parent != cur["path"]:
                navigate(parent)

        up_btn.on("click", lambda: go_up())
        home_btn.on("click", lambda: navigate(Path.home()))
        cancel_btn.on("click", lambda: dialog.submit(None))
        select_btn.on("click", lambda: dialog.submit(str(selected["path"])))

        refresh_list()
        dialog.open()
        result = await dialog
        if result:
            path_input.value = result

    browse_btn.on("click", open_folder_picker)

    # =================================================================
    # Project loading (async with spinner)
    # =================================================================
    def _set_load_busy(busy: bool):
        # CSS class approach — much more reliable than clearing/recreating
        # inner content. The .is-loading rule overlays a spinner via ::after
        # and hides the original button text.
        if busy:
            load_btn.classes(add="is-loading")
        else:
            load_btn.classes(remove="is-loading")

    async def _prime_with_progress(phase: str = "Scanning joints"):
        """Run the background prime() pass with a live progress
        notification, so Load/Refresh visibly shows it's working (and how
        far along) on large projects over Google Drive instead of looking
        hung. Returns the notification so the caller can update/dismiss it
        after the (on-thread) view rebuild that follows."""
        loop = asyncio.get_event_loop()
        notif = ui.notification(f"{phase}…", spinner=True, timeout=None,
                                position="bottom-right")

        def _tick():
            total, done = state._prime_total, state._prime_done
            notif.message = (f"{phase}… {done}/{total}"
                             if total else f"{phase}…")

        timer = ui.timer(0.25, _tick)
        try:
            await loop.run_in_executor(None, state.prime)
        finally:
            timer.cancel()
        # The tab rebuild that follows runs on the UI thread (it has to
        # build elements), so its spinner can't animate — but the label
        # tells the user what's happening between scan and done.
        notif.message = "Building views…"
        return notif

    def _warn_no_tesseract():
        """Without Tesseract photos are not turned upright before they are
        read, and sideways markings are misread: say so plainly."""
        from ..image_prep import tesseract_found
        if not tesseract_found():
            ui.notify(
                "Tesseract OCR is not installed, so photos will not be turned "
                "upright before they are read. Install it (see README) and "
                "restart the app.",
                type="negative", multi_line=True, timeout=0, close_button=True,
            )

    def _warn_unscanned():
        """Say which joints Drive did not answer for, so they are not
        mistaken for joints with no photos."""
        missed = list(getattr(state, "_unscanned", []) or [])
        if not missed:
            return
        shown = ", ".join(map(str, missed[:10])) + (" …" if len(missed) > 10 else "")
        ui.notify(
            f"{len(missed)} joint folder(s) did not answer in time and show "
            f"as empty for now: {shown}. Press Refresh to try again.",
            type="warning", multi_line=True, timeout=0, close_button=True,
        )

    def _update_synced():
        """Refresh the 'Synced HH:MM' hint from the last prime, and flag
        any joints that couldn't be scanned (slow/mid-sync Drive folders)
        so they don't silently read as empty."""
        ts = getattr(state, "_primed_at", None)
        if not ts:
            synced_label.content = '<span class="synced-hint"></span>'
            return
        t = ts.strftime("%H:%M")
        n = len(getattr(state, "_unscanned", []) or [])
        if n:
            joints = ", ".join(map(str, state._unscanned[:8]))
            more = "…" if n > 8 else ""
            synced_label.content = (
                f'<span class="synced-hint warn" title="Could not scan '
                f'{n} folder(s) — slow or mid-sync on Drive ({joints}{more}). '
                f'Refresh to retry.">Synced {t} · {n} unscanned</span>'
            )
        else:
            synced_label.content = f'<span class="synced-hint">Synced {t}</span>'

    async def on_load_async():
        path = path_input.value
        if not path or not path.strip():
            ui.notify("Enter project folder path", type="warning")
            return

        _set_load_busy(True)
        # Small real sleep so the browser actually paints the spinner before
        # we start the (possibly several-second) load_project call.
        await asyncio.sleep(0.05)

        try:
            from ..project import load_project as _lp
            from ..slow_io import DriveTimeout, run_with_timeout
            clean = path.strip().strip('"').strip("'").strip()

            # Off the UI thread and time-limited: a folder on Google Drive
            # that does not answer must not freeze the page or spin forever.
            try:
                config_path = await run_with_timeout(
                    _find_config, clean, timeout=LOAD_FOLDER_SECS, what=clean)
                project = await run_with_timeout(
                    _lp, str(config_path), timeout=LOAD_CONFIG_SECS,
                    what=str(config_path))
            except ValueError as e:
                ui.notify(str(e), type="negative")
                return
            except DriveTimeout as e:
                ui.notify(
                    f"No answer from {e} in time. If the project is on Google "
                    f"Drive, check that Drive is running and online, then "
                    f"press Load again.",
                    type="negative", multi_line=True, timeout=0,
                    close_button=True,
                )
                return
            state.project = project
            state.joints = {}
            state.invalidate_all()

            # Warm the per-joint status cache in one background pass so
            # the tab refreshes below read RAM instead of walking the
            # (slow, on Google Drive) folder tree per joint. The event
            # loop stays free during this await — the Load spinner keeps
            # animating and the UI stays responsive instead of freezing.
            _prime_notif = await _prime_with_progress()

            # Render strip + refresh tabs (now cache-hot, so fast)
            render_project_info()
            refresh_dash()
            refresh_review()
            refresh_upload()
            refresh_reports()
            _prime_notif.dismiss()
            _update_synced()
            ui.notify("Project loaded", type="positive")
            _warn_unscanned()
            _warn_no_tesseract()

        except Exception as e:
            ui.notify(f"Error: {e}", type="negative")
            logger.exception("Project load error")
        finally:
            _set_load_busy(False)

    async def on_refresh_async():
        """Manual re-sync — drop the status cache, re-scan every joint
        in the background, and repaint the tabs. This is the escape
        hatch for files changed OUTSIDE the app (a teammate on Drive,
        a manual file move); everything the app itself does already
        invalidates precisely.
        """
        if not state.project:
            ui.notify("No project loaded", type="warning")
            return
        refresh_btn.classes(add="is-loading")
        await asyncio.sleep(0.05)
        _prime_notif = None
        try:
            state.invalidate_all()
            _prime_notif = await _prime_with_progress()
            render_project_info()
            refresh_dash()
            refresh_review()
            refresh_upload()
            refresh_reports()
            _update_synced()
            ui.notify("Refreshed from disk", type="positive")
            _warn_unscanned()
        except Exception as e:
            ui.notify(f"Refresh error: {e}", type="negative")
            logger.exception("Refresh error")
        finally:
            if _prime_notif:
                _prime_notif.dismiss()
            refresh_btn.classes(remove="is-loading")

    refresh_btn.on("click", on_refresh_async)

    load_btn.on("click", on_load_async)


# How long the Browse dialog waits for a folder listing.
BROWSE_SECS = 15


def _list_subfolders(path: Path) -> list:
    """``[(subfolder, is_project)]`` for the Browse dialog, sorted by name.

    A subfolder is marked as a project when it holds a ``_config.xlsx``.
    That is one quick check per subfolder: opening every subfolder to look
    through its files, as this used to, meant hundreds of Drive reads to
    show one project folder, and a single joint folder Drive would not
    serve froze the page. A project whose config has another name is
    still opened the same way; it only lacks the PROJECT tag here.
    """
    entries = sorted(path.iterdir(), key=lambda p: p.name.lower())
    out = []
    for e in entries:
        if e.name.startswith(".") or not e.is_dir():
            continue
        try:
            is_project = (e / "_config.xlsx").is_file()
        except OSError:
            is_project = False
        out.append((e, is_project))
    return out


# How long Load waits for the project folder, and for its config file
# (which Google Drive may have to download first).
LOAD_FOLDER_SECS = 30
LOAD_CONFIG_SECS = 60


def _find_config(clean: str) -> Path:
    """The project's config workbook, from the path typed into the bar:
    the folder's _config.xlsx, its only "*config*.xlsx", or the workbook
    itself. Raises ValueError with what to tell the user."""
    folder = Path(clean)
    if folder.suffix.lower() == ".xlsx" and folder.exists():
        return folder
    if not folder.exists():
        raise ValueError(f"Folder not found: {folder}")
    config_path = folder / "_config.xlsx"
    if config_path.exists():
        return config_path
    candidates = [f for f in folder.iterdir()
                  if f.suffix.lower() == ".xlsx"
                  and "config" in f.name.lower()
                  and not f.name.startswith("~")]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise ValueError(f"No config file in {folder}")
    raise ValueError("Multiple config files found")


def start_app():
    """Entry point — build UI and start server."""
    _build_ui()
    ui.run(
        title="Riser Inspection System",
        port=int(os.environ.get("PORT", 7860)),
        reload=False,
        favicon="🔧",
    )