"""Bulk operations panel for the Review tab.

Collapsible panel above the photo viewer. Two modes selectable via a
segment switcher at the top:

* **Extract mode** — Stage 1 + Stage 2 of the photo-to-data flow:
  * Stage 1: Auto-rotate selected. Loads each joint's photos and runs
    Tesseract auto-rotation. No vision-model call. After this the user can click
    through joints in the rail to verify rotation, manually fix any
    wrong rotations, then…
  * Stage 2: Extract selected. Runs the vision-model extraction on
    every (already-rotated) photo. Saves results to ``EXTRACT_*.json``.

* **Generate mode** — Stage 3 of the flow:
  * Generate sheets selected. Calls ``generate_joint_sheets`` on each
    selected joint (the same per-joint generate the rail's Generate
    button uses), producing the BOX END / PIN END / MAIN TUBE xlsx
    files. Skips already-uploaded joints (can't overwrite). Joints
    that already have sheets are invisible in this mode's candidate
    list — to regenerate, use the per-joint Regenerate button.

Mode switching preserves each mode's selection state. Switching from
Extract to Generate also auto-pre-selects any joints that were just
extracted (so the common workflow is: extract a batch,
flip to Generate, click Generate sheets).

Already-uploaded joints are skipped automatically by every action.

Public API:

* :func:`build` — create the panel UI under the current parent and
  store element refs onto ``ctx``.
* :func:`render_candidates` — refresh the candidate grid for the
  active mode (called by master refresh).
* :func:`set_mode` — switch between "extract" and "generate" modes
  programmatically (used by the segment-switch click handlers in
  ``handlers.py``).
* :func:`do_bulk_prerotate` / :func:`do_bulk_extract` /
  :func:`do_bulk_generate` — the three async handlers (wired by
  ``handlers.wire``).
"""

import asyncio
import logging
import os
from pathlib import Path
from datetime import datetime

from nicegui import ui

from ...state import AppState, save_extraction, load_extraction, reconcile_photos
from ...services.extraction import extract_one_photo, lazy_load_joint_photos
from ...services.sheets import generate_joint_sheets
from ....extraction import extract_from_image
from . import findings_panel
from ....config import NO_API_KEY, vision_api_key

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Mode-aware helpers
# ─────────────────────────────────────────────────────────────────────

def _active_items(ctx: dict) -> list:
    """Return the checkbox list for whichever mode is currently active."""
    mode = ctx.get("bulk_mode", "extract")
    return ctx[f"bulk_check_items_{mode}"]


# ─────────────────────────────────────────────────────────────────────
# Panel construction
# ─────────────────────────────────────────────────────────────────────

def build(state: AppState, ctx: dict) -> None:
    """Build the bulk panel under the current parent.

    Stores onto ``ctx``:
        bulk_panel, bulk_summary, bulk_summary_title,
        bulk_summary_desc, bulk_count_pill, bulk_body, bulk_grid,
        bulk_mode, bulk_check_items_extract, bulk_check_items_generate,
        bulk_generate_preselect,
        btn_bulk_all, btn_bulk_none,
        seg_extract, seg_generate,
        btn_bulk_prerotate, btn_bulk_extract, btn_bulk_generate,
        bulk_extract_actions, bulk_generate_actions,
        bulk_progress.
    """
    # Per-mode selection state — preserved across mode flips so the
    # user doesn't lose ticks when switching back and forth.
    ctx["bulk_check_items_extract"] = []
    ctx["bulk_check_items_generate"] = []
    # Shorts that should auto-tick when Generate mode next renders.
    # Populated by do_bulk_extract on success, consumed by
    # render_candidates(generate).
    ctx["bulk_generate_preselect"] = set()
    # Joints pre-rotated since the app opened, awaiting extraction.
    # Added by do_bulk_prerotate, consumed/cleared by do_bulk_extract.
    # This is the prerotate->extract handoff bit: it tells extract to use
    # the in-memory photos (preserving manual rotation fixes) instead of
    # reloading from disk. Lives here, not on JointState, so status stays
    # purely cache-driven.
    ctx["prepared_for_extract"] = set()
    # Default mode.
    ctx["bulk_mode"] = "extract"

    bulk_panel = ui.element("div").classes("panel") \
        .style("margin-bottom:8px;")
    ctx["bulk_panel"] = bulk_panel
    with bulk_panel:
        ctx["bulk_summary"] = ui.element("button") \
            .style(
                "width:100%;text-align:left;background:transparent;"
                "border:0;padding:6px 16px;display:flex;"
                "align-items:center;gap:10px;cursor:pointer;"
                "min-height:48px;box-sizing:border-box;"
            )
        with ctx["bulk_summary"]:
            # Title + description are mode-dependent — set_mode() updates
            # their content when the user flips the segment.
            ctx["bulk_summary_html"] = ui.html(
                '<div style="display:flex;align-items:center;'
                'gap:10px;flex:1;min-width:0;">'
                '<svg class="icon chev" viewBox="0 0 24 24" '
                'style="color:var(--muted);transition:transform 0.15s;'
                'flex:0 0 auto;">'
                '<polyline points="9 18 15 12 9 6"/></svg>'
                '<strong style="font-size:13px;flex:0 0 auto;" '
                'id="bulk-summary-title">Bulk operations</strong>'
                '<span class="text-muted small" id="bulk-summary-desc" '
                'style="font-weight:normal;overflow:hidden;'
                'text-overflow:ellipsis;white-space:nowrap;">'
                'Run vision extraction or generate sheets on multiple '
                'joints at once'
                '</span>'
                '</div>'
            )
            ctx["bulk_count_pill"] = ui.html(
                '<span class="pill s-extracted">'
                '<span class="dot"></span>0 candidates</span>'
            )
        ctx["bulk_body"] = ui.element("div") \
            .style("border-top:1px solid var(--border);padding:14px 16px;")
        with ctx["bulk_body"]:
            # Segment switcher — Extract / Generate.
            with ui.element("div") \
                    .style(
                        "display:flex;gap:4px;margin-bottom:12px;"
                        "padding:3px;background:var(--strip);"
                        "border-radius:6px;width:fit-content;"
                    ):
                ctx["seg_extract"] = ui.element("button") \
                    .classes("seg-btn active") \
                    .style(
                        "padding:6px 14px;font-size:12.5px;"
                        "font-weight:500;border:0;border-radius:4px;"
                        "background:var(--card);cursor:pointer;"
                    )
                with ctx["seg_extract"]:
                    ui.html("Extract")
                ctx["seg_generate"] = ui.element("button") \
                    .classes("seg-btn") \
                    .style(
                        "padding:6px 14px;font-size:12.5px;"
                        "font-weight:500;border:0;border-radius:4px;"
                        "background:transparent;cursor:pointer;"
                        "color:var(--muted);"
                    )
                with ctx["seg_generate"]:
                    ui.html("Generate")

            ctx["bulk_grid"] = ui.element("div") \
                .style(
                    "display:grid;grid-template-columns:"
                    "repeat(auto-fill,minmax(240px,1fr));"
                    "gap:6px;max-height:200px;overflow:auto;"
                    "margin-bottom:12px;"
                )
            with ui.element("div") \
                    .style(
                        "display:flex;align-items:center;gap:8px;"
                        "flex-wrap:wrap;"
                    ):
                ctx["btn_bulk_all"] = ui.element("button").classes("btn sm")
                with ctx["btn_bulk_all"]:
                    ui.html("Select all")
                ctx["btn_bulk_none"] = ui.element("button").classes("btn sm")
                with ctx["btn_bulk_none"]:
                    ui.html("Clear")

                # Extract-mode action buttons (shown when mode == extract).
                ctx["bulk_extract_actions"] = ui.element("div") \
                    .style("display:flex;gap:8px;flex-wrap:wrap;")
                with ctx["bulk_extract_actions"]:
                    ctx["btn_bulk_prerotate"] = ui.element("button") \
                        .classes("btn sm") \
                        .props(
                            'title="Auto-rotate via Tesseract — '
                            'review each joint to verify rotation, '
                            'then click Extract selected. No vision-model '
                            'call yet."'
                        )
                    with ctx["btn_bulk_prerotate"]:
                        ui.html("Auto-rotate selected")
                    ctx["btn_bulk_extract"] = ui.element("button") \
                        .classes("btn primary sm")
                    with ctx["btn_bulk_extract"]:
                        ui.html("Extract selected")

                # Generate-mode action buttons (shown when mode == generate).
                ctx["bulk_generate_actions"] = ui.element("div") \
                    .style("display:flex;gap:8px;flex-wrap:wrap;")
                with ctx["bulk_generate_actions"]:
                    ctx["btn_bulk_generate"] = ui.element("button") \
                        .classes("btn primary sm") \
                        .props(
                            'title="Generate BOX END / PIN END / '
                            'MAIN TUBE xlsx files for the selected '
                            'joints. Skips uploaded joints."'
                        )
                    with ctx["btn_bulk_generate"]:
                        ui.html("Generate sheets")

                ctx["bulk_progress"] = ui.html('')
        ctx["bulk_body"].set_visibility(False)

        # Initial mode = extract → hide generate actions.
        ctx["bulk_generate_actions"].set_visibility(False)


def set_mode(ctx: dict, mode: str) -> None:
    """Switch the bulk panel between 'extract' and 'generate' modes.

    Selection state for each mode is preserved on its own list, so
    flipping back doesn't lose ticks. Caller is responsible for
    invoking ``render_candidates`` afterwards (the master refresh in
    handlers.py does this; for direct mode-switch handler use, call
    the rebuild explicitly).
    """
    if mode not in ("extract", "generate"):
        return
    ctx["bulk_mode"] = mode

    # Update segment-button visual state.
    if mode == "extract":
        ctx["seg_extract"].classes(add="active", remove=None)
        ctx["seg_extract"].style(
            "padding:6px 14px;font-size:12.5px;font-weight:500;"
            "border:0;border-radius:4px;background:var(--card);"
            "cursor:pointer;"
        )
        ctx["seg_generate"].classes(remove="active")
        ctx["seg_generate"].style(
            "padding:6px 14px;font-size:12.5px;font-weight:500;"
            "border:0;border-radius:4px;background:transparent;"
            "cursor:pointer;color:var(--muted);"
        )
        ctx["bulk_extract_actions"].set_visibility(True)
        ctx["bulk_generate_actions"].set_visibility(False)
    else:
        ctx["seg_generate"].classes(add="active", remove=None)
        ctx["seg_generate"].style(
            "padding:6px 14px;font-size:12.5px;font-weight:500;"
            "border:0;border-radius:4px;background:var(--card);"
            "cursor:pointer;"
        )
        ctx["seg_extract"].classes(remove="active")
        ctx["seg_extract"].style(
            "padding:6px 14px;font-size:12.5px;font-weight:500;"
            "border:0;border-radius:4px;background:transparent;"
            "cursor:pointer;color:var(--muted);"
        )
        ctx["bulk_extract_actions"].set_visibility(False)
        ctx["bulk_generate_actions"].set_visibility(True)


def toggle(ctx: dict) -> None:
    """Expand/collapse the bulk body."""
    ctx["bulk_open"]["value"] = not ctx["bulk_open"]["value"]
    ctx["bulk_body"].set_visibility(ctx["bulk_open"]["value"])
    ctx["bulk_panel"].classes(
        add="bulk-open" if ctx["bulk_open"]["value"] else None,
        remove="bulk-open" if not ctx["bulk_open"]["value"] else None,
    )


def render_candidates(state: AppState, ctx: dict, joints_sorted: list) -> None:
    """Rebuild the candidate grid + count pill for the active mode.

    ``joints_sorted`` comes from the master refresh which already has
    the project scan results — we re-use those rather than re-scanning.

    Extract-mode candidates: joints with photos that haven't been
    extracted yet. Generate-mode candidates: joints that have been
    extracted, don't have sheets yet, and aren't uploaded (uploaded
    joints have sheets and can't be overwritten).

    If ``ctx['bulk_generate_preselect']`` is non-empty, those shorts
    are auto-ticked when generate mode renders. This implements the
    "after bulk extract, just-extracted joints are pre-selected for
    generate" UX. The set is consumed (emptied) on consumption so
    subsequent renders don't keep re-ticking.
    """
    mode = ctx.get("bulk_mode", "extract")
    ctx["bulk_grid"].clear()

    # Pick the right candidate filter and selection list for this mode.
    if mode == "extract":
        # A joint is an extract candidate when it has photos with work
        # still to do — i.e. at least one photo, not locked by upload,
        # and EITHER never extracted OR has new photos waiting (the
        # incremental case: the pin side was done, the box side just
        # arrived). Partial joints (one side only) are valid candidates;
        # the engine extracts whatever is present and merges later
        # arrivals. NOTE: we deliberately do NOT require all four photos
        # here — that old "is_complete" (== 4 photos) gate is what made
        # partial joints un-extractable.
        candidates = [
            j for j in joints_sorted
            if j.photo_count > 0
            and not state.is_uploaded(j.short_number)
            and (not state.is_extracted(j.short_number)
                 or state.detail_of(j.short_number).get("new_photos", 0) > 0)
        ]
        items_list = ctx["bulk_check_items_extract"]
        empty_message = "No joints with photos waiting to extract."
    else:  # generate
        candidates = [
            j for j in joints_sorted
            if state.is_extracted(j.short_number)
            and not state.is_generated(j.short_number)
            and not state.is_uploaded(j.short_number)
        ]
        items_list = ctx["bulk_check_items_generate"]
        empty_message = (
            "No extracted joints waiting for sheet generation. "
            "Extract some joints first, or use the per-joint "
            "Regenerate button to overwrite existing sheets."
        )

    # Consume the auto-pre-select set on this generate-mode render only.
    preselect = set()
    if mode == "generate" and ctx.get("bulk_generate_preselect"):
        preselect = set(ctx["bulk_generate_preselect"])
        ctx["bulk_generate_preselect"] = set()

    # Reset the active mode's checkbox list and rebuild from current
    # candidates. (We intentionally don't preserve checkbox values
    # across refreshes — the candidate set might have changed under
    # us, and re-ticking a since-removed joint would be misleading.
    # The auto-preselect handles the one case where carryover matters.)
    items_list.clear()

    with ctx["bulk_grid"]:
        for j in candidates:
            serial = state.project.joint_dict.get(j.short_number, "")
            with ui.element("label") \
                    .classes("cbx") \
                    .style(
                        "padding:6px 8px;border:1px solid var(--border);"
                        "border-radius:6px;background:var(--strip);"
                    ):
                initial = j.short_number in preselect
                cb = ui.checkbox(value=initial)
                ui.html(
                    f'<span class="text-mono" '
                    f'style="font-weight:600;min-width:32px;'
                    f'margin-right:10px;">'
                    f'{j.short_number}</span>'
                    f'<span class="text-mono small text-muted" '
                    f'style="flex:1;overflow:hidden;text-overflow:ellipsis;'
                    f'margin-right:8px;">'
                    f'{serial}</span>'
                    f'<span class="small text-muted">{j.photo_count}</span>'
                )
            items_list.append((j.short_number, cb))
        if not candidates:
            ui.html(
                '<div style="grid-column:1/-1;text-align:center;'
                'padding:16px;color:var(--muted);font-size:12.5px;">'
                f'{empty_message}</div>'
            )

    ctx["bulk_count_pill"].content = (
        f'<span style="margin-left:auto;" class="pill s-extracted">'
        f'<span class="dot"></span>{len(candidates)} candidate'
        f'{"s" if len(candidates) != 1 else ""}</span>'
    )


async def do_bulk_prerotate(state: AppState, ctx: dict) -> None:
    """Stage 1 — auto-rotate (Tesseract) without calling the vision model.

    Loads each selected joint's photos with auto-rotation applied so
    the user can scrub through them in the photo viewer to verify
    rotation before triggering the actual vision-model extraction.
    """
    sel = [s for s, cb in ctx["bulk_check_items_extract"] if cb.value]
    if not sel:
        ui.notify("Select joints to auto-rotate", type="warning")
        return
    try:
        loop = asyncio.get_event_loop()
        for i, short in enumerate(sel, 1):
            if state.is_uploaded(short):
                continue
            ctx["bulk_progress"].content = (
                f'<span style="margin-left:auto;font-size:12.5px;'
                f'color:var(--muted);">'
                f'Auto-rotating {short} ({i}/{len(sel)})</span>'
            )
            js = state.get_joint(short)
            joint_dir = state.project.project_root / short
            js.photos = await loop.run_in_executor(
                None, lazy_load_joint_photos, joint_dir
            )
            ctx.setdefault("prepared_for_extract", set()).add(short)

        ctx["bulk_progress"].content = (
            f'<span style="margin-left:auto;font-size:12.5px;'
            f'color:var(--accent);">Auto-rotated {len(sel)} joint'
            f'{"s" if len(sel) != 1 else ""} · review then Extract</span>'
        )
        ui.notify(
            "Auto-rotated · click each joint to verify, fix any "
            "wrong rotations, then click Extract selected",
            type="positive",
        )
        ctx["refresh"]()
        current = ctx["selected"].get("short")
        if current and current in sel:
            ctx["render_active"]()
        elif sel:
            ctx["select_joint_sync"](sel[0])
    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Bulk auto-rotate error")


async def do_bulk_extract(state: AppState, ctx: dict) -> None:
    """Stage 2 — run the vision-model extraction over selected joints.

    If a joint has been pre-rotated already, just runs the vision model step on
    its existing in-memory photos (so manual rotation fixes are kept).
    Otherwise reads from disk + auto-rotates + extracts in one go.

    Uses the project's ``riser_model`` to pick the per-model vision
    prompt — FT-H joints get the FT-H prompt (zones A–D, DPG, etc.)
    instead of the HMF default.
    """
    sel = [s for s, cb in ctx["bulk_check_items_extract"] if cb.value]
    if not sel:
        ui.notify("Select joints to extract", type="warning")
        return
    api_key = vision_api_key()
    if not api_key:
        ui.notify(NO_API_KEY, type="negative")
        return
    model = state.project.riser_model if state.project else "HMF"
    try:
        loop = asyncio.get_event_loop()
        for i, short in enumerate(sel, 1):
            if state.is_uploaded(short):
                ui.notify(f"{short}: already uploaded, skipping",
                          type="info")
                continue

            js = state.get_joint(short)
            already_prepared = (
                js.photos and any(p.get("image") for p in js.photos)
                and short in ctx.get("prepared_for_extract", set())
            )
            if already_prepared:
                # Read only the photos that are new, replaced or failed
                # before, from their auto-rotated copies. Photos already
                # read and unchanged keep their saved findings, including
                # any corrections: re-reading them would overwrite those
                # corrections and pay for the photos again.
                joint_dir = state.project.project_root / short
                saved = await loop.run_in_executor(
                    None, load_extraction, state.project, short
                ) or []
                plan = await loop.run_in_executor(
                    None, reconcile_photos, joint_dir, saved
                )
                wanted = {Path(f).name for f in plan["to_extract"]}
                photos = [p for p in js.photos if p.get("filename") in wanted]
                for pi, p in enumerate(photos):
                    ctx["bulk_progress"].content = (
                        f'<span style="margin-left:auto;'
                        f'font-size:12.5px;color:var(--muted);">'
                        f'Extracting {short} '
                        f'({i}/{len(sel)}) — photo {pi + 1}/'
                        f'{len(photos)}</span>'
                    )
                    if not p.get("image"):
                        continue
                    try:
                        ex = await loop.run_in_executor(
                            None, extract_from_image,
                            p["image"], api_key, model,
                        )
                        p["extraction"] = ex
                        p["type"] = (
                            ex.photo_type or "UNKNOWN"
                        ).upper()
                        p["extracted_at"] = datetime.now().isoformat()
                    except Exception as e:
                        logger.exception(
                            "vision-model extract failed for %s",
                            p.get("filename"),
                        )
                        p["extraction"] = None
                        p["type"] = "ERROR"
                        p["error"] = str(e)
                photos = sorted(
                    plan["keep"] + photos + plan["missing"],
                    key=lambda p: p["filename"],
                )
                js.photos = photos
                ctx.get("prepared_for_extract", set()).discard(short)
                save_extraction(state.project, short, photos)
                findings_panel.forget_unsaved(ctx, short)
                state.invalidate(short)
            else:
                joint_dir = state.project.project_root / short
                # Incremental extraction: load what's already in
                # EXTRACT_<short>.json, reconcile it against the folder,
                # and send ONLY new / replaced / previously-failed photos
                # to vision. Already-good photos (e.g. the pin side from a
                # prior day) are kept as-is — no re-charge, no re-wait.
                # The disk prep (read JSON + stat folder) runs in the
                # executor so the UI stays responsive.
                saved = await loop.run_in_executor(
                    None, load_extraction, state.project, short
                ) or []
                plan = await loop.run_in_executor(
                    None, reconcile_photos, joint_dir, saved
                )
                to_extract = plan["to_extract"]
                kept = plan["keep"]
                missing = plan["missing"]

                if not to_extract:
                    # Everything already extracted and unchanged — nothing
                    # to send to the model. Still re-save so any freshly
                    # detected "missing source" state is recorded.
                    ctx["bulk_progress"].content = (
                        f'<span style="margin-left:auto;font-size:12.5px;'
                        f'color:var(--muted);">'
                        f'{short} ({i}/{len(sel)}) — up to date</span>'
                    )

                newly = []
                for pi, pf in enumerate(to_extract):
                    ctx["bulk_progress"].content = (
                        f'<span style="margin-left:auto;'
                        f'font-size:12.5px;color:var(--muted);">'
                        f'Extracting {short} '
                        f'({i}/{len(sel)}) — new photo {pi + 1}/'
                        f'{len(to_extract)}</span>'
                    )
                    newly.append(
                        await extract_one_photo(pf, api_key, model=model)
                    )

                # Merge: kept (already-good) + newly extracted + missing
                # (source gone, data retained + flagged), ordered by
                # filename for a stable photo sequence.
                photos = sorted(
                    kept + newly + missing,
                    key=lambda p: p["filename"],
                )
                js.photos = photos
                ctx.get("prepared_for_extract", set()).discard(short)
                save_extraction(state.project, short, photos)
                findings_panel.forget_unsaved(ctx, short)
                state.invalidate(short)

        ctx["bulk_progress"].content = (
            f'<span style="margin-left:auto;font-size:12.5px;'
            f'color:var(--ok);">Done · {len(sel)} extracted</span>'
        )
        ui.notify("Bulk extraction complete", type="positive")
        # Auto-include carryover: when the user next flips to Generate
        # mode, these just-extracted joints will be pre-ticked. Quiet
        # behavior — we don't auto-flip the mode; the user stays on
        # Extract until they choose to switch.
        ctx["bulk_generate_preselect"] = set(sel)
        ctx["refresh"]()
        if sel:
            ctx["select_joint_sync"](sel[0])
    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Bulk extract error")


async def do_bulk_generate(state: AppState, ctx: dict) -> None:
    """Stage 3 — generate spreadsheets for selected joints.

    For each selected joint, runs the same per-joint
    :func:`generate_joint_sheets` the rail's Generate button uses.
    Skips uploaded joints with a notification (cannot overwrite once
    uploaded). Joints that already have sheets shouldn't be in the
    candidate list to begin with (filter in :func:`render_candidates`
    excludes them) but we double-check ``is_uploaded`` here in case
    the project state shifted between render and click.

    Generation is CPU-bound (xlsx writing), not network-bound — runs
    in the default executor so the UI stays responsive on large
    batches. One joint at a time; per-joint failures are reported
    but don't abort the batch.
    """
    sel = [s for s, cb in ctx["bulk_check_items_generate"] if cb.value]
    if not sel:
        ui.notify("Select joints to generate", type="warning")
        return

    loop = asyncio.get_event_loop()
    done = 0
    failed = 0
    skipped = 0
    try:
        for i, short in enumerate(sel, 1):
            if state.is_uploaded(short):
                # Defensive — render_candidates should've filtered
                # these out, but state could shift mid-batch.
                ui.notify(f"{short}: already uploaded, skipping",
                          type="info")
                skipped += 1
                continue

            ctx["bulk_progress"].content = (
                f'<span style="margin-left:auto;font-size:12.5px;'
                f'color:var(--muted);">'
                f'Generating {short} ({i}/{len(sel)})</span>'
            )

            try:
                # generate_joint_sheets is synchronous — run it in
                # an executor so the event loop stays free for UI
                # paint updates between joints.
                await loop.run_in_executor(
                    None, generate_joint_sheets, state, short,
                )
                state.invalidate(short)
                done += 1
            except Exception as e:
                # Log + notify, then move on. One bad joint shouldn't
                # tank a 50-joint batch.
                logger.exception("Generate failed for %s", short)
                ui.notify(f"{short}: {e}", type="negative")
                failed += 1

        # Final status line — color depends on outcome mix.
        if failed == 0 and skipped == 0:
            color = "var(--ok)"
            summary = f"Done · {done} generated"
        elif failed > 0:
            color = "var(--bad)"
            summary = (
                f"Done · {done} generated, {failed} failed"
                + (f", {skipped} skipped" if skipped else "")
            )
        else:
            color = "var(--warn-2)"
            summary = f"Done · {done} generated, {skipped} skipped"

        ctx["bulk_progress"].content = (
            f'<span style="margin-left:auto;font-size:12.5px;'
            f'color:{color};">{summary}</span>'
        )

        # Notify with the right severity.
        if failed > 0:
            ui.notify(
                f"Bulk generate finished with {failed} failure(s)",
                type="warning",
            )
        else:
            ui.notify("Bulk generate complete", type="positive")

        ctx["refresh"]()
        # Re-focus on the first successfully-handled joint so the
        # right-hand preview shows its newly-generated sheets.
        if done > 0:
            first_done = next(
                (s for s in sel if not state.is_uploaded(s)), None
            )
            if first_done:
                ctx["select_joint_sync"](first_done)
    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Bulk generate error")