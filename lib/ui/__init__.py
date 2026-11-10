"""NiceGUI app shell: header, project strip, tabs and the folder picker."""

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
    """Build the whole page."""

    # Drop NiceGUI's default row layout so everything stacks full width.
    ui.query('.nicegui-content').classes(
        remove='row q-pa-md gap-4 items-start items-center justify-center'
    ).classes(add='column items-stretch') \
     .style('padding:0;gap:0;width:100%;max-width:none;')
    ui.query('.q-page').style('padding:0;')

    # --- Fonts and CSS ---
    ui.add_head_html(
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?'
        'family=Inter:wght@400;500;600;700&'
        'family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">'
    )
    ui.add_head_html(f"<style>{CSS}</style>")

    # --- Header ---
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
            # Browse opens our folder picker. Icon and label sit in one span
            # because NiceGUI's html wrapper div messes up the layout otherwise.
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
            load_btn = ui.element("button").classes("load-btn load-primary")
            with load_btn:
                ui.html('<span class="lbtn-inner"><span>Load</span></span>')
            # Refresh re-scans every joint, for files changed outside the app.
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

    # --- Project strip ---
    project_strip = ui.element("div").classes("project-strip")
    with project_strip:
        project_info = ui.html(
            'No project loaded — paste a folder path above or click Browse, '
            'then press Load'
        ).classes("project-strip-inner empty")
        # "Synced HH:MM": when we last scanned. Changes made by others on
        # Drive don't show up until Refresh, so the user should see this.
        synced_label = ui.html('<span class="synced-hint"></span>').classes("synced-slot")

    # --- Tab bar ---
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

    # --- Tab panels ---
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

    # So state.refresh_views() can redraw every tab, e.g. after a Merit
    # upload changes a joint's status.
    state.on_refresh(refresh_dash)
    state.on_refresh(refresh_review)
    state.on_refresh(refresh_upload)
    state.on_refresh(refresh_reports)

    buttons["dashboard"].classes(add="active")

    # --- Project info strip ---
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

    # --- Folder picker ---
    async def open_folder_picker():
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

        # Drive letters on Windows, so you can jump between C:, G: etc.
        # (Path.parent stops at the drive root). Empty elsewhere.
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

        # cur is the folder being viewed, selected is what Select returns
        # (a single click on a row selects it without opening it).
        cur = {"path": start_path}
        selected = {"path": start_path}

        with ui.dialog() as dialog:
            with ui.element("div").classes("folder-picker"):
                with ui.element("div").classes("fp-header"):
                    ui.html(
                        '<h3>Select project folder</h3>'
                        '<div class="sub">Pick the folder that contains your '
                        '<span class="mono">_config.xlsx</span> and joint '
                        'subfolders.</div>'
                    )
                # Path bar: nav buttons on one row, the current path on its own row.
                with ui.element("div").classes("fp-pathbar"):
                    with ui.element("div").classes("fp-pathbar-nav"):
                        # Drive buttons only when there are 2+ drives
                        drive_btns: dict[str, "ui.element"] = {}
                        if len(drives) >= 2:
                            with ui.element("div").classes("fp-drives"):
                                for drive in drives:
                                    d_btn = ui.element("button") \
                                        .classes("fp-drive")
                                    with d_btn:
                                        # show "C:" rather than "C:\\"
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
                list_div = ui.element("div").classes("fp-list")
                # Selected path above the buttons so a long path can't push them off screen.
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
            """Add a zero-width space after each separator so long paths wrap
            at separators instead of mid-word (needs word-break: keep-all in CSS)."""
            return s.replace("/", "/\u200b").replace("\\", "\\\u200b")

        def refresh_list():
            cur_path = cur["path"]
            cur_path_str = str(cur_path)
            sel_path_str = str(selected["path"])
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
            # highlight the current drive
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
                    # Time-limited so a stuck Drive folder doesn't freeze the page.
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

                        # accent folder icon for projects, grey for the rest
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
                        # chevron only shows on hover
                        chev_svg = (
                            '<svg class="chev" viewBox="0 0 24 24" '
                            'fill="none" stroke="currentColor" '
                            'stroke-width="2" stroke-linecap="round" '
                            'stroke-linejoin="round" '
                            'style="width:13px;height:13px;">'
                            '<polyline points="9 18 15 12 9 6"/></svg>'
                        )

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
                        # click selects, double click opens (see pick)
                        btn.on("click", lambda e=entry: pick(e))
                except PermissionError:
                    ui.html(
                        '<div class="fp-error">Permission denied.</div>'
                    )
                except Exception as ex:
                    ui.html(
                        f'<div class="fp-error">{ex}</div>'
                    )

        # We detect double clicks ourselves: the first click re-renders the
        # list, so the browser's dblclick never fires on the same node.
        DBLCLICK_MS = 400
        last_pick = {"path": None, "t": 0.0}

        def pick(p: Path):
            """Select a row, or open it on a second click within DBLCLICK_MS."""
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
            """Open a folder and select it too."""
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

    # --- Project loading ---
    def _set_load_busy(busy: bool):
        # .is-loading swaps the button text for a CSS spinner
        if busy:
            load_btn.classes(add="is-loading")
        else:
            load_btn.classes(remove="is-loading")

    async def _prime_with_progress(phase: str = "Scanning joints"):
        """Run state.prime() off the UI thread with a progress notification.

        Returns the notification so the caller can dismiss it after the views rebuild.
        """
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
        # The rebuild blocks the UI thread so the spinner freezes; at least say what's going on.
        notif.message = "Building views…"
        return notif

    def _warn_no_tesseract():
        """Warn if Tesseract is missing, since then photos aren't rotated upright."""
        from ..image_prep import tesseract_found
        if not tesseract_found():
            ui.notify(
                "Tesseract OCR is not installed, so photos will not be turned "
                "upright before they are read. Install it (see README) and "
                "restart the app.",
                type="negative", multi_line=True, timeout=0, close_button=True,
            )

    def _warn_unscanned():
        """List joints Drive didn't answer for, so they don't look empty."""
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
        """Update the "Synced HH:MM" hint and flag unscanned joints."""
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
        # let the browser paint the spinner before the slow load
        await asyncio.sleep(0.05)

        try:
            from ..project import load_project as _lp
            from ..slow_io import DriveTimeout, run_with_timeout
            clean = path.strip().strip('"').strip("'").strip()

            # Off the UI thread with a time limit, so a stuck Drive folder can't hang the page.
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

            # Scan all joints once in the background so the tab refreshes
            # below read from memory instead of hitting Drive per joint.
            _prime_notif = await _prime_with_progress()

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
        """Drop the cache, re-scan every joint and redraw the tabs.

        Only needed for changes made outside the app (a teammate on Drive, a manual move).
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
    """Return [(subfolder, is_project)] sorted by name, for the Browse dialog.

    is_project only checks for _config.xlsx, one quick check per folder, since
    listing every subfolder on Drive is slow. Other config names just miss the tag.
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


# Load timeouts for the folder and the config file (Drive may need to download it).
LOAD_FOLDER_SECS = 30
LOAD_CONFIG_SECS = 60


def _find_config(clean: str) -> Path:
    """Find the config workbook for the typed path.

    Tries the path itself if it's an .xlsx, then _config.xlsx, then a single
    "*config*.xlsx". Raises ValueError with a message for the user.
    """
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
    """Build the UI and start the server."""
    _build_ui()
    ui.run(
        title="Riser Inspection System",
        port=int(os.environ.get("PORT", 7860)),
        reload=False,
        favicon="🔧",
    )