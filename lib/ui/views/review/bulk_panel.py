"""Bulk panel on the Review tab: auto-rotate, extract and generate many joints at once.

Extract mode does auto-rotate (Tesseract only) then vision extraction.
Generate mode builds sheets for extracted joints that don't have any yet.
Uploaded joints are always skipped.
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


def _active_items(ctx: dict) -> list:
    """Checkbox list for the current mode."""
    mode = ctx.get("bulk_mode", "extract")
    return ctx[f"bulk_check_items_{mode}"]


# --- Build ---

def build(state: AppState, ctx: dict) -> None:
    """Build the bulk panel and put its elements on `ctx`."""
    # One list per mode so ticks survive switching modes.
    ctx["bulk_check_items_extract"] = []
    ctx["bulk_check_items_generate"] = []
    # Joints to pre-tick next time Generate mode renders (set after a bulk extract).
    ctx["bulk_generate_preselect"] = set()
    # Joints auto-rotated and waiting for Extract. Extract then uses the
    # in-memory photos so manual rotation fixes are kept.
    ctx["prepared_for_extract"] = set()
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
            # Extract / Generate switch.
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

                # Extract mode buttons.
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

                # Generate mode buttons.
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

        # Starts in extract mode.
        ctx["bulk_generate_actions"].set_visibility(False)


def set_mode(ctx: dict, mode: str) -> None:
    """Switch between 'extract' and 'generate'. Call render_candidates after."""
    if mode not in ("extract", "generate"):
        return
    ctx["bulk_mode"] = mode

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
    """Open or close the bulk panel."""
    ctx["bulk_open"]["value"] = not ctx["bulk_open"]["value"]
    ctx["bulk_body"].set_visibility(ctx["bulk_open"]["value"])
    ctx["bulk_panel"].classes(
        add="bulk-open" if ctx["bulk_open"]["value"] else None,
        remove="bulk-open" if not ctx["bulk_open"]["value"] else None,
    )


def render_candidates(state: AppState, ctx: dict, joints_sorted: list) -> None:
    """Rebuild the candidate list and count for the current mode.

    Joints in bulk_generate_preselect get pre-ticked once in generate mode,
    then the set is emptied.
    """
    mode = ctx.get("bulk_mode", "extract")
    ctx["bulk_grid"].clear()

    if mode == "extract":
        # Has photos, not uploaded, and never extracted or has new photos.
        # Half joints (one side only) count too, the rest gets merged in later.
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

    preselect = set()
    if mode == "generate" and ctx.get("bulk_generate_preselect"):
        preselect = set(ctx["bulk_generate_preselect"])
        ctx["bulk_generate_preselect"] = set()

    # Ticks don't carry over a refresh, the candidates may have changed.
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
    """Load and auto-rotate the selected joints so rotation can be checked before Extract."""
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
    """Run vision extraction on the selected joints.

    Auto-rotated joints use their in-memory photos so manual rotation fixes
    are kept. Others are loaded from disk. Only new, replaced or failed photos
    are sent.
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
                # Only send new, replaced or failed photos. Re-reading the rest
                # would overwrite their corrected findings and cost money again.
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
                # Compare saved EXTRACT with the folder and only send new, replaced
                # or failed photos. Disk reads go through the executor.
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
                    # Nothing to send, but still save below so missing sources get recorded.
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

                # Kept + new + missing (source gone, data kept), sorted by filename.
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
        # Pre-tick these in Generate mode, but don't switch modes for the user.
        ctx["bulk_generate_preselect"] = set(sel)
        ctx["refresh"]()
        if sel:
            ctx["select_joint_sync"](sel[0])
    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Bulk extract error")


async def do_bulk_generate(state: AppState, ctx: dict) -> None:
    """Generate sheets for the selected joints, one at a time.

    Skips uploaded joints. A failed joint is reported but doesn't stop the batch.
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
                # Already filtered out, but things can change mid-batch.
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
                # In the executor so the UI keeps updating between joints.
                await loop.run_in_executor(
                    None, generate_joint_sheets, state, short,
                )
                state.invalidate(short)
                done += 1
            except Exception as e:
                # One bad joint shouldn't kill the whole batch.
                logger.exception("Generate failed for %s", short)
                ui.notify(f"{short}: {e}", type="negative")
                failed += 1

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

        if failed > 0:
            ui.notify(
                f"Bulk generate finished with {failed} failure(s)",
                type="warning",
            )
        else:
            ui.notify("Bulk generate complete", type="positive")

        ctx["refresh"]()
        # Open the first generated joint so its new sheets show.
        if done > 0:
            first_done = next(
                (s for s in sel if not state.is_uploaded(s)), None
            )
            if first_done:
                ctx["select_joint_sync"](first_done)
    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Bulk generate error")