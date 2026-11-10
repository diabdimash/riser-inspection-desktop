"""Review tab event handlers — master orchestration.

Owns the cross-panel handlers that coordinate the rail / photo / findings
/ bulk panels:

* :func:`wire` — main entry. Defines ``refresh``, ``render_active``,
  ``select_joint``, ``select_joint_sync``, ``set_photo_idx``, plus
  per-panel handlers (nav_photo, rotate_current, reextract_current,
  save_edits, do_generate, on_finding_*) and attaches them to UI
  elements. Stores cross-panel callables on ``ctx`` so panels can
  invoke them without circular imports. Returns the ``refresh``
  callback the tab loader calls on project load.

The render flow:

* ``refresh()`` — rebuilds rail + bulk candidates, then either auto-
  selects the first joint or re-renders the currently active one.
* ``render_active()`` — calls ``photo_panel.render`` + (if there's an
  active photo with extraction) ``findings_panel.render_for_photo``,
  then ``render_generate_zone`` to update the generate-CTA / sheet-
  preview swap.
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
    """Encode each photo the way the photo panel shows it, so drawing the
    page finds it ready (pil_to_src keeps the result on the image)."""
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
    """Append newly-arrived source photos that aren't in EXTRACT yet as
    preview-only ``pending`` entries on ``js.photos``.

    This lets the review filmstrip show photos that have arrived but
    haven't been extracted, marked NEW, so a half joint that just got its
    other side doesn't look empty there. These entries carry no
    extraction and are flagged ``pending`` — ``save_extraction`` skips
    them, generation ignores them (no extraction), and a real extraction
    later replaces them with the analysed photos.

    Idempotent: only source files whose names aren't already on
    ``js.photos`` are added, so re-opening a joint won't duplicate them.
    Reads images directly (no Tesseract rotate — that happens at real
    extraction); a file that fails to open is still listed without a
    thumbnail.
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
    """Wire all event handlers and return the ``refresh`` callback.

    ``ctx`` must already have all UI element refs populated from each
    panel's ``build`` call.
    """

    # =================================================================
    # JS bridge handlers — must live here because they emit / receive
    # events across panel boundaries (filmstrip → photo, findings input
    # → buffer, sheet tab → generate zone, rail search → rail filter).
    # =================================================================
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
        # Photo info pill edits — click-to-edit. Each editable pill
        # has a <template> child holding its editor markup. __pi_edit
        # clones the template, mounts it inside the pill, focuses it.
        # Commit handlers (change for select, blur for input, click
        # for buttons) fire photo_meta_edit; the server's re-render
        # replaces the pill back to read-only. Clicking outside the
        # active pill (or blurring the editor) collapses it back to
        # read-only without firing — no commit, no stuck editor.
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
        # Collapse any other pill currently in edit mode first, so we
        # never have two pills open at once.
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
        # Defer the collapse so a blur caused by clicking another
        # control inside the editor (rare but possible) doesn't
        # collapse before the click registers.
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
        # Document-level click listener: any click that lands outside
        # the currently-editing pill collapses it. This covers the
        # RFID buttons case (clicking the surrounding chrome doesn't
        # blur anything), and acts as a backstop for the select/input
        # cases too (in case focus management gets weird).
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

    # =================================================================
    # Master rendering coordination
    # =================================================================

    def render_generate_zone():
        """Show generate CTA + / or sheet preview based on state.

        States:

        * No joint selected → empty CTA placeholder.
        * Sheets exist on disk (uploaded OR generated) → sheet preview
          only. The preview's own header carries the Regenerate button
          (when not uploaded) or the read-only badge (when uploaded).
          The CTA is fully hidden — it would be redundant.
        * Extracted but no sheets → Generate CTA ("first run" copy).
        * Nothing yet                 → Generate CTA disabled with
                                        placeholder copy.
        """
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

        # Sheets exist on disk → show preview ONLY. The Regenerate button
        # (or the read-only badge) lives in the preview's panel-header.
        if state.is_uploaded(short) or state.is_generated(short):
            ctx["generate_cta"].classes(add="hidden")
            ctx["sheet_preview_panel"].classes(remove="hidden")
            ctx["sheet_preview_html"].content = build_sheet_preview_html(
                state, short, ctx["sheet_preview_tab"]["value"],
                is_uploaded=state.is_uploaded(short),
            )
            return

        # Extracted but no sheets yet — first-run CTA.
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
        """Render the entire main column for the current selected joint."""
        from ....models import get_spec

        short = ctx["selected"]["short"]
        # Stash project's spec onto ctx so the findings panel can read
        # it without re-deriving from state on every row.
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

        # Findings — for photos-with-extraction render the table; else
        # show the placeholder header.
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
        """Activate photo at index ``i`` for the current joint."""
        short = ctx["selected"]["short"]
        if not short:
            return
        js = state.get_joint(short)
        if 0 <= i < len(js.photos):
            ctx["photo_idx"]["value"] = i
            render_active()

    def select_joint_sync(short: str):
        """Select a joint after a refresh or a bulk run, loading it in the
        background exactly as a rail click does (see select_joint).

        It used to load the joint's photos right here, on the page's own
        thread: on Google Drive that held up the whole app after every
        project load, sometimes long enough for the browser to report the
        connection lost.
        """
        if not short:
            return
        ui.timer(0, lambda: select_joint(short), once=True)

    async def select_joint(short: str):
        """Async joint selection with loading overlay — for rail clicks."""
        if not short:
            return
        ctx["selected"]["short"] = short
        ctx["photo_idx"]["value"] = 0
        ctx["sheet_preview_tab"]["value"] = ""

        # Update rail UI immediately so the click feels responsive
        for s, item in ctx["rail_items"].items():
            if s == short:
                item.classes(add="active")
                item.classes(add="loading")
            else:
                item.classes(remove="active")
                item.classes(remove="loading")

        ctx["photo_section"].classes(add="loading")

        # Yield so the spinner actually paints before heavy work
        await asyncio.sleep(0.04)

        try:
            # Re-scan THIS joint on open so it reflects current disk state
            # (a teammate touched files on Drive, etc.) for the joint the
            # user is actually looking at. Done OFF the UI thread and
            # atomically (rescan swaps the cache in one step, no empty
            # window), with a timeout so a wedged Drive folder degrades to
            # "use cached data" instead of hanging the open forever.
            try:
                await run_with_timeout(state.rescan, short, timeout=15, what=short)
            except DriveTimeout:
                logger.warning(
                    "Re-scan of joint %s timed out (folder slow on "
                    "Drive); using cached data.", short
                )

            # Every read of the joint's files has a time limit, so a folder
            # Drive won't serve ends in a message, not an endless spinner.
            await run_with_timeout(
                ensure_joint_loaded, state, short, timeout=30, what=short)

            # Lazy load: if the joint isn't extracted and has no
            # in-memory photos yet, read its files + Tesseract-rotate
            # so the user can preview before triggering extraction.
            js = state.get_joint(short)
            if (not js.photos and state.project
                    and not state.is_extracted(short)):
                js.photos = await run_with_timeout(
                    lazy_load_joint_photos, state.project.project_root / short,
                    timeout=90, what=short)

            # Surface newly-arrived but not-yet-extracted source photos
            # as preview entries (marked NEW in the filmstrip). Off the
            # UI thread since it reads images from Drive.
            await run_with_timeout(
                _append_pending_previews, state, short, js,
                timeout=30, what=short)

            # Shrink the photos for display here, in the background: done
            # while drawing the page it held the whole app up for seconds.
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

    # Make these available to other panels via ctx
    ctx["render_active"] = render_active
    ctx["set_photo_idx"] = set_photo_idx
    ctx["select_joint"] = select_joint
    ctx["select_joint_sync"] = select_joint_sync

    # =================================================================
    # Findings event handlers
    # =================================================================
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
        """Apply a Type / Joint# / RFID edit to the active photo's
        extraction, persist to EXTRACT_<short>.json, re-render.

        Payload is JSON ``{"field": "type"|"joint"|"rfid",
        "value": <str>}``. Type writes to both ``photo["type"]`` and
        ``extraction.photo_type`` (sheet generation uses the dict
        copy for grouping). Joint# writes to ``extraction.joint_number``
        only — the folder name is the project's source of truth and
        stays unchanged. RFID decodes "true"/"false"/"unknown" back
        to True/False/None.
        """
        import json as _json

        short = ctx["selected"]["short"]
        if not short:
            return
        # Uploaded joints are read-only — same guard as save_edits /
        # reextract. Should not normally fire (the editable controls
        # aren't rendered for uploaded joints) but defensive in case
        # a stale frame's controls reach here after upload.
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
            # Type can be edited even on a photo with no extraction
            # (e.g. ERROR state); the other fields require an extraction
            # object to mutate.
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
            # Empty value clears the field (user picked "(no signature)"
            # from the dropdown). Non-empty values come from the roster
            # so they're already in registry-canonical form, but we
            # uppercase defensively to match the parser's normalization.
            sig = (value or "").strip().upper() or None
            ex.signature = sig
        else:
            return

        # Auto-rotated photos are not read yet: they hold no findings, and
        # saving them would replace the findings already on disk. The edit
        # stays in memory until Extract reads them.
        if short in ctx.get("prepared_for_extract", set()):
            photo_panel.render(state, ctx)
            return

        # Persist + re-render. Joint # uses oninput (every keystroke),
        # so this fires often — save_extraction is a single JSON write
        # and inexpensive enough for that, and surfacing the staleness
        # signal immediately is the desired UX.
        save_extraction(state.project, short, js.photos)
        state.invalidate(short)
        photo_panel.render(state, ctx)
        # Re-render generate zone too: edits bump EXTRACT mtime, so
        # the sheet preview's staleness state may have flipped.
        render_generate_zone()

    ui.on("finding_edit", on_finding_edit)
    ui.on("finding_del", on_finding_del)
    ui.on("finding_add", on_finding_add)
    ui.on("filmstrip_pick", lambda e: set_photo_idx(int(e.args)))
    ui.on("sheet_tab_change", on_sheet_tab_change)
    ui.on("photo_meta_edit", on_photo_meta_edit)

    # =================================================================
    # Photo navigation + rotation + re-extract
    # =================================================================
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
        # Uploaded joints are read-only — re-extracting would create
        # a desync between EXTRACT_<short>.json and the version in Merit.
        if state.is_uploaded(short):
            ui.notify(
                f"{short} already uploaded. Cannot re-extract.",
                type="negative",
            )
            return
        # NOTE: Re-extract always replaces this photo's extraction with
        # whatever the vision model produces, so any prior findings (saved OR
        # unsaved) for this photo will be discarded. The button label
        # ("Re-extract") makes the intent explicit; we don't add a
        # confirmation dialog here because it'd be noisy for what is
        # already a deliberate destructive action. Clearing the dirty
        # flag below keeps the UI consistent with the wiped buffer.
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
        """Force-re-extract EVERY photo in the current joint, ignoring
        the incremental skip. The deliberate escape hatch for when the
        cached extraction is wrong (or a photo was replaced). It discards
        all saved findings for the joint and re-charges vision on every
        photo, so it confirms first.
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

        # Confirm — destructive (wipes saved findings) and costs vision
        # calls on all photos, including a side that was already done.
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
            # Load every photo fresh (with auto-rotate) then extract all.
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
            # Deferred (slot context after the executor await) — repaint
            # the joint and clear the spinner on both paths.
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
    # Async handler passed DIRECTLY (no asyncio.create_task wrapper).
    # Wrapping in `lambda: asyncio.create_task(...)` detaches the
    # task from the click event's slot stack on newer NiceGUI
    # versions, breaking subsequent ui.notify calls.
    ctx["btn_reextract"].on("click", reextract_current)
    ctx["btn_reextract_all"].on("click", reextract_all_current)

    # =================================================================
    # Save edits
    # =================================================================
    def save_edits():
        from ....notation import parse_finding
        from ....models import get_spec

        short = ctx["selected"]["short"]
        if not short:
            return
        # Uploaded joints are read-only — saving findings would create
        # a desync between EXTRACT_<short>.json and what was uploaded
        # to Merit (and the existing local xlsx files).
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

        # Project's model spec — drives parse_finding so FT-H DPG, zone D,
        # etc. survive a user edit. Falls back to HMF for older projects
        # that haven't set riser_model.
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

    # =================================================================
    # Bulk panel handlers (extraction + generation + auto-rotate)
    # =================================================================
    ctx["bulk_summary"].on("click", lambda: bulk_panel.toggle(ctx))

    # Select all / Clear act on the active mode's list — the helper
    # in bulk_panel reads ctx["bulk_mode"] to pick the right one.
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

    # Segment switcher: clicking Extract / Generate flips the mode,
    # updates the segment-button visuals, swaps the action button row,
    # and triggers a refresh so the candidate grid re-renders for the
    # new mode's filter.
    def _switch_mode(target_mode: str):
        if ctx.get("bulk_mode") == target_mode:
            return
        bulk_panel.set_mode(ctx, target_mode)
        ctx["refresh"]()

    ctx["seg_extract"].on("click", lambda: _switch_mode("extract"))
    ctx["seg_generate"].on("click", lambda: _switch_mode("generate"))

    # Async handlers passed DIRECTLY via small async closures so
    # NiceGUI's coroutine-function detection awaits them inside the
    # click event's slot context. Plain `lambda: do_x(state, ctx)`
    # would return a coroutine OBJECT from a sync lambda, missing
    # the detection.
    async def _on_bulk_prerotate():
        await bulk_panel.do_bulk_prerotate(state, ctx)

    async def _on_bulk_extract():
        await bulk_panel.do_bulk_extract(state, ctx)

    async def _on_bulk_generate():
        await bulk_panel.do_bulk_generate(state, ctx)

    ctx["btn_bulk_prerotate"].on("click", _on_bulk_prerotate)
    ctx["btn_bulk_extract"].on("click", _on_bulk_extract)
    ctx["btn_bulk_generate"].on("click", _on_bulk_generate)

    # =================================================================
    # Generate sheets
    # =================================================================
    async def do_generate():
        short = ctx["selected"]["short"]
        if not short:
            ui.notify("Select a joint", type="warning")
            return
        if state.is_uploaded(short):
            ui.notify(f"{short} already uploaded. Cannot overwrite.",
                      type="negative")
            return

        # Immediate feedback: spinner on the Generate button so the
        # click is acknowledged during the multi-second sheet build
        # (it previously sat idle until the success toast). The short
        # sleep lets the spinner paint before the executor blocks.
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
            # Re-render (rail + active panel) so the new sheets / stale
            # state show. Deferred through ui.timer with a 0s once-only
            # delay — the standard NiceGUI workaround for pushing UI
            # updates after a run_in_executor await, where the original
            # slot context isn't preserved and direct element updates
            # silently fail to propagate to the client.
            ui.timer(0, refresh, once=True)
            # Clear the main Generate CTA's spinner (a real NiceGUI
            # element, cleared server-side).
            ui.timer(
                0,
                lambda: ctx["btn_generate"].classes(remove="is-loading"),
                once=True,
            )
            # Clear the Regenerate button's spinner explicitly. It's raw
            # HTML inside a ui.html block, and its is-loading class is
            # added client-side on click. We can't rely on the re-render
            # to drop it: when the sheets weren't stale, the button's
            # HTML is identical before/after, so NiceGUI sees no content
            # change and never repaints that node — leaving the class
            # stuck. Strip it directly on the client instead.
            ui.timer(
                0,
                lambda: ui.run_javascript(
                    "document.querySelectorAll('.js-regen.is-loading')"
                    ".forEach(b => b.classList.remove('is-loading'))"
                ),
                once=True,
            )

    # Async handler passed directly — see comments above for why we
    # don't wrap in asyncio.create_task.
    ctx["btn_generate"].on("click", do_generate)

    # The Regenerate button rendered inside the sheet preview panel
    # header (when sheets exist and the joint is not uploaded) is HTML,
    # not a NiceGUI button — it dispatches via the window.__regenerate
    # JS bridge declared above. Same handler as Generate, since the
    # underlying op is identical (do_generate already overwrites).
    # The handler is wrapped as an async function so NiceGUI's
    # coroutine-function detection awaits it; a plain lambda returning
    # do_generate() would leak an un-awaited coroutine.
    async def _on_regenerate(e):
        await do_generate()

    ui.on("regenerate_sheets", _on_regenerate)

    # =================================================================
    # Fullscreen — wire after we have selected/photo_idx on ctx
    # =================================================================
    fs_open = fullscreen.wire(state, ctx)
    ctx["btn_expand"].on("click", fs_open)

    # =================================================================
    # Master refresh — rebuild rail + bulk candidates, re-render active
    # =================================================================
    def refresh():
        if not state.project:
            ctx["rail_list"].clear()
            ctx["rail_items"].clear()
            return

        # Joint list for the bulk panel comes from the cache (config
        # UNION on-disk folders, discovered by prime) — NOT a live walk.
        # The rail builds its own list the same way inside render().
        joints_sorted = sorted(
            state.known_joints(),
            key=lambda j: j.short_number,
        )

        rail.render(state, ctx)
        bulk_panel.render_candidates(state, ctx, joints_sorted)

        # Auto-select first joint if none selected
        if not ctx["selected"]["short"] and joints_sorted:
            select_joint_sync(joints_sorted[0].short_number)
        else:
            render_active()

    ctx["refresh"] = refresh
    return refresh