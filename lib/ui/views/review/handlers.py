"""Review tab handlers that tie the rail, photo, findings and bulk panels together.

Shared callbacks (refresh, render_active, select_joint...) go on `ctx` so
panels can call each other without circular imports.
"""

import asyncio
import logging
import os
from datetime import datetime

from nicegui import ui

from ...state import AppState, save_extraction, ensure_joint_loaded
from ...services.extraction import lazy_load_joint_photos
from ...services.sheets import generate_joint_sheets
from ...services.photo_io import rotate_image
from ....slow_io import DriveTimeout, run_with_timeout
from ...services.excel_preview import get_excel_preview
from ...widgets.stepper import stepper_html as build_stepper_html
from ...widgets.sheet_preview import sheet_preview_html as build_sheet_preview_html
from ....extraction import extract_from_image
from ....config import NO_API_KEY, vision_api_key

from . import rail, photo_panel, findings_panel, bulk_panel, fullscreen

logger = logging.getLogger(__name__)

_PREVIEW_IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")


def _prepare_for_display(photos: list) -> None:
    """Pre-encode photos for the photo panel (pil_to_src caches the result on the image)."""
    from ...services.photo_io import pil_to_src
    from ....slow_io import parallel_map

    def encode(p):
        if p.get("image") is not None:
            try:
                pil_to_src(p["image"])
            except Exception:
                pass  # drawn as before, or shown as missing

    parallel_map(encode, photos)


def _append_pending_previews(state: AppState, short: str, js) -> None:
    """Add new source photos that aren't extracted yet as `pending` entries (shown as NEW).

    save_extraction skips pending entries and generation ignores them. Files
    already on js.photos are skipped, so reopening a joint won't duplicate them.
    """
    if not state.project:
        return
    src_dir = state.project.project_root / short
    have = {p.get("filename") for p in js.photos}
    try:
        names = sorted(
            n for n in os.listdir(src_dir)
            if n.lower().endswith(_PREVIEW_IMG_EXTS) and n not in have
        )
    except (FileNotFoundError, NotADirectoryError):
        return
    if not names:
        return
    from PIL import Image
    for n in names:
        img = None
        try:
            im = Image.open(str(src_dir / n))
            im.load()
            img = im.copy()
        except Exception:
            img = None
        js.photos.append({
            "filename": n, "type": "NEW", "extraction": None,
            "error": None, "image": img, "warnings": [], "pending": True,
        })


def wire(state: AppState, ctx: dict):
    """Wire up all the handlers and return `refresh`. Panels must be built first."""

    # --- JS bridge (these events cross panel boundaries) ---
    ui.add_body_html(
        '<script>'
        'window.__find_emit = function(i, v) {'
        '  if (window.emitEvent) { window.emitEvent("finding_edit", '
        '    JSON.stringify({i: i, v: v}));'
        '  }'
        '};'
        'window.__find_del = function(i) {'
        '  if (window.emitEvent) { window.emitEvent("finding_del", i); }'
        '};'
        'window.__find_add = function() {'
        '  if (window.emitEvent) { window.emitEvent("finding_add"); }'
        '};'
        'window.__strip_pick = function(i) {'
        '  if (window.emitEvent) { window.emitEvent("filmstrip_pick", i); }'
        '};'
        'window.__sheet_tab = function(s) {'
        '  if (window.emitEvent) { window.emitEvent("sheet_tab_change", s); }'
        '};'
        'window.__regenerate = function() {'
        '  if (window.emitEvent) { window.emitEvent("regenerate_sheets"); }'
        '};'
        # Info pill click-to-edit: __pi_edit mounts the pill's <template> editor,
        # commits fire photo_meta_edit, clicking away just collapses it.
        'window.__pi_emit = function(field, value) {'
        '  if (window.emitEvent) { window.emitEvent("photo_meta_edit", '
        '    JSON.stringify({field: field, value: value}));'
        '  }'
        '};'
        'window.__pi_collapse = function(pill) {'
        '  if (!pill || !pill.classList.contains("editing")) return;'
        '  pill.classList.remove("editing");'
        '  var ed = pill.querySelector('
        '    ":scope > select, :scope > input, :scope > .rfid-tog-group");'
        '  if (ed) ed.remove();'
        '};'
        'window.__pi_edit = function(pill) {'
        '  if (pill.classList.contains("editing")) return;'
        # Close any other open pill first.
        '  document.querySelectorAll(".info-pill-editable.editing")'
        '    .forEach(function(p) { window.__pi_collapse(p); });'
        '  var tpl = pill.querySelector(":scope > template");'
        '  if (!tpl) return;'
        '  pill.classList.add("editing");'
        '  var ed = tpl.content.firstElementChild.cloneNode(true);'
        '  pill.appendChild(ed);'
        '  var f = ed.querySelector("select, input");'
        '  if (f) {'
        '    f.focus(); if (f.select) f.select();'
        '    f.addEventListener("blur", function() {'
        # Delay so a click on another control in the editor still registers.
        '      setTimeout(function() {'
        '        if (document.activeElement !== f &&'
        '            !pill.contains(document.activeElement)) {'
        '          window.__pi_collapse(pill);'
        '        }'
        '      }, 120);'
        '    });'
        '  }'
        '};'
        'window.__pi_commit_type = function(sel) {'
        '  window.__pi_emit("type", sel.value);'
        '};'
        'window.__pi_commit_joint = function(inp) {'
        '  if (inp.dataset.cancel === "1") return;'
        '  window.__pi_emit("joint", inp.value);'
        '};'
        'window.__pi_commit_rfid = function(btn, value) {'
        '  window.__pi_emit("rfid", value);'
        '};'
        'window.__pi_commit_signature = function(sel) {'
        '  window.__pi_emit("signature", sel.value);'
        '};'
        'window.__pi_input_keydown = function(e, inp) {'
        '  if (e.key === "Enter") { e.preventDefault(); inp.blur(); }'
        '  else if (e.key === "Escape") {'
        '    inp.dataset.cancel = "1"; inp.blur();'
        '  }'
        '};'
        # Click outside an open pill closes it. Needed for the RFID buttons,
        # which never blur.
        'document.addEventListener("mousedown", function(e) {'
        '  document.querySelectorAll(".info-pill-editable.editing")'
        '    .forEach(function(pill) {'
        '      if (!pill.contains(e.target)) {'
        '        window.__pi_collapse(pill);'
        '      }'
        '    });'
        '});'
        'window.__rail_search = function(v) {'
        '  if (window.emitEvent) { window.emitEvent("rail_search", v); }'
        '};'
        '</script>'
    )

    # --- Rendering ---

    def render_generate_zone():
        """Show the Generate CTA, or the sheet preview once sheets exist on disk."""
        short = ctx["selected"]["short"]
        if not short:
            ctx["generate_cta"].classes(remove="hidden")
            ctx["sheet_preview_panel"].classes(add="hidden")
            ctx["cta_inner"].content = (
                '<h3>Select a joint to begin</h3>'
                '<p>Pick a joint from the left rail to review photos and '
                'generate sheets.</p>'
            )
            ctx["cta_footer"].content = ''
            ctx["btn_generate"].style("display:none;")
            return

        # Sheets exist: preview only. Its header has Regenerate or the read-only badge.
        if state.is_uploaded(short) or state.is_generated(short):
            ctx["generate_cta"].classes(add="hidden")
            ctx["sheet_preview_panel"].classes(remove="hidden")
            ctx["sheet_preview_html"].content = build_sheet_preview_html(
                state, short, ctx["sheet_preview_tab"]["value"],
                is_uploaded=state.is_uploaded(short),
            )
            return

        # No sheets yet: first-run CTA.
        ctx["generate_cta"].classes(remove="hidden")
        ctx["sheet_preview_panel"].classes(add="hidden")
        ctx["generate_cta"].classes(add="ready")
        ctx["cta_inner"].content = (
            '<h3>Ready to generate sheets</h3>'
            '<p>This will create Excel sheets for BOX, PIN and MAIN_TUBE '
            'based on the findings above.</p>'
        )
        ctx["btn_generate"].style("display:inline-flex;")
        ctx["cta_footer"].content = (
            f'<div class="text-muted small mt-12">'
            f'3 sheets will be written to '
            f'<span class="text-mono">'
            f'{state.project.output_dir / short}/</span></div>'
        )

    def render_active():
        """Render the whole main column for the selected joint."""
        from ....models import get_spec

        short = ctx["selected"]["short"]
        # Findings panel reads the spec from ctx.
        ctx["spec"] = get_spec(state.project.riser_model) if state.project else None

        if not short or not state.project:
            ctx["stepper_el"].content = build_stepper_html(None, "not_started")
            photo_panel.render(state, ctx)
            findings_panel.render_empty(ctx, "No photo selected")
            render_generate_zone()
            return

        status = state.status_of(short)
        ctx["stepper_el"].content = build_stepper_html(short, status, state)

        photo_panel.render(state, ctx)

        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if js.photos and idx < len(js.photos):
            active = js.photos[idx]
            if active.get("pending"):
                findings_panel.render_empty(
                    ctx,
                    "Not extracted yet — run Extract to analyze this photo.",
                )
            else:
                findings_panel.render_for_photo(ctx, active)
        else:
            findings_panel.render_empty(
                ctx, f"Joint {short} · not extracted"
            )

        render_generate_zone()

    def set_photo_idx(i: int):
        """Show photo `i` of the current joint."""
        short = ctx["selected"]["short"]
        if not short:
            return
        js = state.get_joint(short)
        if 0 <= i < len(js.photos):
            ctx["photo_idx"]["value"] = i
            render_active()

    def select_joint_sync(short: str):
        """Select a joint and load it in the background, same as clicking it."""
        if not short:
            return
        ui.timer(0, lambda: select_joint(short), once=True)

    async def select_joint(short: str):
        """Select a joint from a rail click, with a loading spinner."""
        if not short:
            return
        ctx["selected"]["short"] = short
        ctx["photo_idx"]["value"] = 0
        ctx["sheet_preview_tab"]["value"] = ""

        # Update the rail right away so the click feels instant.
        for s, item in ctx["rail_items"].items():
            if s == short:
                item.classes(add="active")
                item.classes(add="loading")
            else:
                item.classes(remove="active")
                item.classes(remove="loading")

        ctx["photo_section"].classes(add="loading")

        # Let the spinner paint before the heavy work.
        await asyncio.sleep(0.04)

        try:
            # Re-scan this joint in case files changed on Drive. Off the UI
            # thread with a timeout, so a stuck folder just means cached data.
            try:
                await run_with_timeout(state.rescan, short, timeout=15, what=short)
            except DriveTimeout:
                logger.warning(
                    "Re-scan of joint %s timed out (folder slow on "
                    "Drive); using cached data.", short
                )

            # Every read has a timeout so a slow Drive folder shows a message
            # instead of spinning forever.
            await run_with_timeout(
                ensure_joint_loaded, state, short, timeout=30, what=short)

            # Not extracted yet: load and auto-rotate the photos so they can be previewed.
            js = state.get_joint(short)
            if (not js.photos and state.project
                    and not state.is_extracted(short)):
                js.photos = await run_with_timeout(
                    lazy_load_joint_photos, state.project.project_root / short,
                    timeout=90, what=short)

            # New photos not extracted yet show up as NEW.
            await run_with_timeout(
                _append_pending_previews, state, short, js,
                timeout=30, what=short)

            # Encode for display here in the background, doing it while drawing froze the app.
            await run_with_timeout(
                _prepare_for_display, js.photos, timeout=60, what=short)

            render_active()
        except DriveTimeout:
            logger.warning("Opening joint %s timed out", short)
            ui.notify(
                f"{short}: its photos did not load in time. If the project "
                f"is on Google Drive, check that Drive is running and online, "
                f"then click the joint again.",
                type="warning", multi_line=True,
            )
            render_active()
        except Exception as e:
            logger.exception("Joint load failed")
            ui.notify(f"Failed to load joint: {e}", type="negative")
        finally:
            ctx["photo_section"].classes(remove="loading")
            for s, item in ctx["rail_items"].items():
                item.classes(remove="loading")

    # Shared with the other panels.
    ctx["render_active"] = render_active
    ctx["set_photo_idx"] = set_photo_idx
    ctx["select_joint"] = select_joint
    ctx["select_joint_sync"] = select_joint_sync

    # --- Findings events ---
    def on_finding_edit(e):
        try:
            import json as _json
            data = _json.loads(e.args) if isinstance(e.args, str) else e.args
            idx = int(data["i"])
            val = data["v"]
            buf = ctx["findings_buffer"]
            if 0 <= idx < len(buf) and buf[idx] != val:
                buf[idx] = val
                if not ctx["findings_dirty"]["value"]:
                    ctx["findings_dirty"]["value"] = True
                    findings_panel.update_header(ctx)
        except Exception:
            pass

    def on_finding_del(e):
        try:
            idx = int(e.args)
        except Exception:
            return
        buf = ctx["findings_buffer"]
        if 0 <= idx < len(buf):
            del buf[idx]
            ctx["findings_dirty"]["value"] = True
            findings_panel.render_findings_table(ctx)
            findings_panel.update_header(ctx)

    def on_finding_add(e=None):
        ctx["findings_buffer"].append("")
        ctx["findings_dirty"]["value"] = True
        findings_panel.render_findings_table(ctx)
        findings_panel.update_header(ctx)

    def on_sheet_tab_change(e):
        ctx["sheet_preview_tab"]["value"] = (
            str(e.args) if e.args else ""
        )
        render_generate_zone()

    def on_photo_meta_edit(e):
        """Save a Type / Joint# / RFID / signature edit on the active photo and re-render.

        Type goes on both photo["type"] (sheets group by it) and the extraction.
        Joint# only changes the extraction, the folder name stays as is.
        """
        import json as _json

        short = ctx["selected"]["short"]
        if not short:
            return
        # Uploaded joints are read-only. Editors aren't shown for them, this is just a backstop.
        if state.is_uploaded(short):
            ui.notify(
                f"{short} already uploaded. Cannot edit photo metadata.",
                type="negative",
            )
            return

        try:
            payload = _json.loads(e.args) if isinstance(e.args, str) \
                else (e.args or {})
        except Exception:
            return
        field = payload.get("field")
        value = payload.get("value")
        if not field:
            return

        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if idx >= len(js.photos):
            return
        p = js.photos[idx]
        ex = p.get("extraction")
        if ex is None and field != "type":
            # Type can be set on an ERROR photo too, the rest need an extraction.
            return

        if field == "type":
            new_type = (value or "").strip().upper()
            if new_type not in ("BOX", "PIN", "RH BOX", "RH PIN"):
                return
            p["type"] = new_type
            if ex is not None:
                ex.photo_type = new_type
        elif field == "joint":
            ex.joint_number = (value or "").strip() or None
        elif field == "rfid":
            v = (value or "").strip().lower()
            ex.rfid_present = (
                True if v == "true"
                else False if v == "false"
                else None
            )
        elif field == "signature":
            # Empty means "(no signature)". Uppercase to match the parser.
            sig = (value or "").strip().upper() or None
            ex.signature = sig
        else:
            return

        # Auto-rotated photos have no findings yet, saving now would wipe the ones
        # on disk. Keep the edit in memory until Extract runs.
        if short in ctx.get("prepared_for_extract", set()):
            photo_panel.render(state, ctx)
            return

        # Joint # saves on every keystroke, fine since it's one small JSON write.
        save_extraction(state.project, short, js.photos)
        state.invalidate(short)
        photo_panel.render(state, ctx)
        # The save bumps EXTRACT's mtime, so the sheets may now be stale.
        render_generate_zone()

    ui.on("finding_edit", on_finding_edit)
    ui.on("finding_del", on_finding_del)
    ui.on("finding_add", on_finding_add)
    ui.on("filmstrip_pick", lambda e: set_photo_idx(int(e.args)))
    ui.on("sheet_tab_change", on_sheet_tab_change)
    ui.on("photo_meta_edit", on_photo_meta_edit)

    # --- Photo nav, rotate, re-extract ---
    def nav_photo(delta: int):
        short = ctx["selected"]["short"]
        if not short:
            return
        js = state.get_joint(short)
        if not js.photos:
            return
        ctx["photo_idx"]["value"] = (
            (ctx["photo_idx"]["value"] + delta) % len(js.photos)
        )
        render_active()

    def rotate_current(degrees: int):
        short = ctx["selected"]["short"]
        if not short:
            return
        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if idx >= len(js.photos):
            return
        p = js.photos[idx]
        if p.get("image"):
            p["image"] = rotate_image(p["image"], degrees)
            render_active()
            ui.notify(f"Rotated {degrees}°", type="info")

    async def reextract_current():
        short = ctx["selected"]["short"]
        if not short:
            return
        # Uploaded: re-extracting would make EXTRACT differ from what's in Merit.
        if state.is_uploaded(short):
            ui.notify(
                f"{short} already uploaded. Cannot re-extract.",
                type="negative",
            )
            return
        # This throws away the photo's findings, saved or not. No confirm dialog
        # on purpose, the button says what it does.
        ctx["findings_dirty"]["value"] = False
        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if idx >= len(js.photos):
            return
        api_key = vision_api_key()
        if not api_key:
            ui.notify(NO_API_KEY, type="negative")
            return
        p = js.photos[idx]
        if not p.get("image"):
            ui.notify("No image to extract", type="warning")
            return

        ui.notify(f"Re-extracting {p['filename']}…", type="info")
        try:
            model = state.project.riser_model if state.project else "HMF"
            ex = await asyncio.get_event_loop().run_in_executor(
                None, extract_from_image, p["image"], api_key, model,
            )
            p["extraction"] = ex
            p["type"] = (ex.photo_type or "UNKNOWN").upper()
            p["error"] = None
            p["extracted_at"] = datetime.now().isoformat()
            save_extraction(state.project, short, js.photos)
            state.invalidate(short)
            render_active()
            ui.notify("Re-extracted successfully", type="positive")
        except Exception as e:
            ui.notify(f"Re-extraction failed: {e}", type="negative")

    async def reextract_all_current():
        """Re-extract every photo in the joint, even ones already done.

        Wipes the joint's saved findings and pays for vision on every photo,
        so it asks first.
        """
        short = ctx["selected"]["short"]
        if not short:
            return
        if state.is_uploaded(short):
            ui.notify(
                f"{short} already uploaded. Cannot re-extract.",
                type="negative",
            )
            return
        api_key = vision_api_key()
        if not api_key:
            ui.notify(NO_API_KEY, type="negative")
            return

        with ui.dialog() as confirm, ui.element("div").classes(
                "panel confirm-card"):
            ui.html(
                f'<div class="confirm-title">Re-extract all photos for '
                f'{short}?</div>'
                '<div class="confirm-body">This discards every saved '
                'finding for this joint and re-runs vision on all of its '
                'photos — including any side already done. Use it only '
                'when the current extraction is wrong.</div>'
            )
            with ui.element("div").classes("confirm-actions"):
                c_cancel = ui.element("button").classes("btn sm")
                with c_cancel:
                    ui.html("Cancel")
                c_ok = ui.element("button").classes("btn sm positive")
                with c_ok:
                    ui.html("Re-extract all")
        c_cancel.on("click", lambda: confirm.submit(False))
        c_ok.on("click", lambda: confirm.submit(True))
        confirm.open()
        if not await confirm:
            return

        model = state.project.riser_model if state.project else "HMF"
        js = state.get_joint(short)
        joint_dir = state.project.project_root / short
        ctx["findings_dirty"]["value"] = False
        findings_panel.forget_unsaved(ctx, short)
        ctx["btn_reextract_all"].classes(add="is-loading")
        await asyncio.sleep(0.03)
        try:
            loop = asyncio.get_event_loop()
            # Reload all photos fresh (auto-rotated), then extract each.
            photos = await loop.run_in_executor(
                None, lazy_load_joint_photos, joint_dir
            )
            for p in photos:
                if not p.get("image"):
                    continue
                try:
                    ex = await loop.run_in_executor(
                        None, extract_from_image, p["image"], api_key, model,
                    )
                    p["extraction"] = ex
                    p["type"] = (ex.photo_type or "UNKNOWN").upper()
                    p["error"] = None
                    p["extracted_at"] = datetime.now().isoformat()
                except Exception as e:
                    logger.exception(
                        "Re-extract failed for %s", p.get("filename"))
                    p["extraction"] = None
                    p["type"] = "ERROR"
                    p["error"] = str(e)
            js.photos = photos
            save_extraction(state.project, short, photos)
            state.invalidate(short)
            ui.notify(
                f"Re-extracted all {len(photos)} photo"
                f"{'' if len(photos) == 1 else 's'}",
                type="positive",
            )
        except Exception as e:
            ui.notify(f"Re-extract failed: {e}", type="negative")
            logger.exception("Re-extract all error")
        finally:
            # Via ui.timer, since we lost the slot context after the executor await.
            ui.timer(0, render_active, once=True)
            ui.timer(
                0,
                lambda: ctx["btn_reextract_all"].classes(remove="is-loading"),
                once=True,
            )

    ctx["btn_prev"].on("click", lambda: nav_photo(-1))
    ctx["btn_next"].on("click", lambda: nav_photo(+1))
    ctx["btn_rot_left"].on("click", lambda: rotate_current(270))
    ctx["btn_rot_right"].on("click", lambda: rotate_current(90))
    # Pass async handlers directly. Wrapping them in asyncio.create_task loses
    # the slot context and ui.notify stops working.
    ctx["btn_reextract"].on("click", reextract_current)
    ctx["btn_reextract_all"].on("click", reextract_all_current)

    # --- Save edits ---
    def save_edits():
        from ....notation import parse_finding
        from ....models import get_spec

        short = ctx["selected"]["short"]
        if not short:
            return
        # Uploaded: saving would make EXTRACT differ from Merit and the local xlsx.
        if state.is_uploaded(short):
            ui.notify(
                f"{short} already uploaded. Findings cannot be edited.",
                type="negative",
            )
            return
        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if idx >= len(js.photos):
            return
        ex = js.photos[idx].get("extraction")
        if not ex:
            return

        # Parse with the project's model spec so FT-H things like DPG and zone D survive edits.
        spec = get_spec(state.project.riser_model) if state.project else None

        new_findings, warnings = findings_panel.findings_from_rows(
            ex.findings, ctx["findings_buffer"],
            lambda raw: parse_finding(raw, spec=spec),
        )

        ex.findings = new_findings
        save_extraction(state.project, short, js.photos)
        state.invalidate(short)
        ctx["findings_dirty"]["value"] = False
        render_active()
        msg = f"Saved {len(new_findings)} findings"
        if warnings:
            msg += f" ({len(warnings)} warnings)"
        ui.notify(msg, type="positive")

    ctx["btn_save"].on("click", save_edits)

    # --- Bulk panel ---
    ctx["bulk_summary"].on("click", lambda: bulk_panel.toggle(ctx))

    # Select all / Clear work on the current mode's list.
    ctx["btn_bulk_all"].on(
        "click",
        lambda: [
            setattr(cb, 'value', True)
            for _, cb in bulk_panel._active_items(ctx)
        ],
    )
    ctx["btn_bulk_none"].on(
        "click",
        lambda: [
            setattr(cb, 'value', False)
            for _, cb in bulk_panel._active_items(ctx)
        ],
    )

    # Extract / Generate switch: change mode, then refresh so the list re-filters.
    def _switch_mode(target_mode: str):
        if ctx.get("bulk_mode") == target_mode:
            return
        bulk_panel.set_mode(ctx, target_mode)
        ctx["refresh"]()

    ctx["seg_extract"].on("click", lambda: _switch_mode("extract"))
    ctx["seg_generate"].on("click", lambda: _switch_mode("generate"))

    # Real async functions, not lambdas: NiceGUI only awaits a handler if it's
    # a coroutine function.
    async def _on_bulk_prerotate():
        await bulk_panel.do_bulk_prerotate(state, ctx)

    async def _on_bulk_extract():
        await bulk_panel.do_bulk_extract(state, ctx)

    async def _on_bulk_generate():
        await bulk_panel.do_bulk_generate(state, ctx)

    ctx["btn_bulk_prerotate"].on("click", _on_bulk_prerotate)
    ctx["btn_bulk_extract"].on("click", _on_bulk_extract)
    ctx["btn_bulk_generate"].on("click", _on_bulk_generate)

    # --- Generate sheets ---
    async def do_generate():
        short = ctx["selected"]["short"]
        if not short:
            ui.notify("Select a joint", type="warning")
            return
        if state.is_uploaded(short):
            ui.notify(f"{short} already uploaded. Cannot overwrite.",
                      type="negative")
            return

        # Spinner while the sheets build. The sleep lets it paint first.
        ctx["btn_generate"].classes(add="is-loading")
        await asyncio.sleep(0.03)
        try:
            msg = await asyncio.get_event_loop().run_in_executor(
                None, generate_joint_sheets, state, short,
            )
            state.invalidate(short)
            ui.notify(msg, type="positive")
        except Exception as e:
            ui.notify(str(e), type="negative")
            logger.exception("Generate error")
        finally:
            # Via ui.timer: after an executor await NiceGUI loses the slot context
            # and direct updates don't reach the browser.
            ui.timer(0, refresh, once=True)
            ui.timer(
                0,
                lambda: ctx["btn_generate"].classes(remove="is-loading"),
                once=True,
            )
            # Regenerate is raw HTML that gets is-loading on the client. If its HTML
            # didn't change NiceGUI won't repaint it, so strip the class in JS.
            ui.timer(
                0,
                lambda: ui.run_javascript(
                    "document.querySelectorAll('.js-regen.is-loading')"
                    ".forEach(b => b.classList.remove('is-loading'))"
                ),
                once=True,
            )

    ctx["btn_generate"].on("click", do_generate)

    # Regenerate in the sheet preview is plain HTML and comes in through the
    # window.__regenerate bridge. Same job as Generate.
    async def _on_regenerate(e):
        await do_generate()

    ui.on("regenerate_sheets", _on_regenerate)

    # --- Fullscreen ---
    fs_open = fullscreen.wire(state, ctx)
    ctx["btn_expand"].on("click", fs_open)

    # --- Refresh ---
    def refresh():
        if not state.project:
            ctx["rail_list"].clear()
            ctx["rail_items"].clear()
            return

        # From the cache, not a live folder walk (slow on Drive).
        joints_sorted = sorted(
            state.known_joints(),
            key=lambda j: j.short_number,
        )

        rail.render(state, ctx)
        bulk_panel.render_candidates(state, ctx, joints_sorted)

        # Nothing selected yet: pick the first joint.
        if not ctx["selected"]["short"] and joints_sorted:
            select_joint_sync(joints_sorted[0].short_number)
        else:
            render_active()

    ctx["refresh"] = refresh
    return refresh