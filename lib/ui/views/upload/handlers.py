"""Upload event handlers — Merit login + bulk inspection upload.

Both handlers take a ``ctx`` dict that ``view.py`` populates during
layout build. The dict carries:

* ``ctx["state"]``           — the AppState
* ``ctx["merit_email"]``     — login email input
* ``ctx["merit_pass"]``      — login password input
* ``ctx["login_status"]``    — login error text element
* ``ctx["pending_check_items"]`` — list[(short, checkbox)] for the
                                   pending-uploads table
* ``ctx["row_refs"]``        — dict[short → {pill, action, row}] for
                               per-joint live status during upload
* ``ctx["refresh"]``         — refresh callback the view assigns
* ``ctx["set_error"]``       — pure helper from view.py
* ``ctx["read_marker"]``     — pure helper from view.py
* ``ctx["merit_inspection_url"]`` — pure helper
* ``ctx["view_link"]``       — pure helper

``refresh`` stays in ``view.py`` because it owns layout state-flipping
(connected vs disconnected view) and rebuilds the pending list,
which the upload handler also wants to invoke at the end.
"""

import asyncio
import logging

from nicegui import ui

from ...theme import status_pill

logger = logging.getLogger(__name__)


def do_login(ctx: dict):
    """Authenticate with Merit using the email/password fields.

    Synchronous — ``MeritAuth.login`` is a blocking HTTP call but
    quick. Keeping this sync preserves the click handler's NiceGUI
    slot stack so ``ui.notify`` works correctly. (Wrapping it in
    ``asyncio.create_task`` would detach the slot and break notify.)
    """
    state = ctx["state"]
    email = ctx["merit_email"].value
    password = ctx["merit_pass"].value
    if not email or not password:
        ui.notify("Enter credentials", type="warning")
        return
    try:
        from ....merit.auth import MeritAuth
        auth = MeritAuth()
        if auth.login(email, password):
            try:
                auth.email = email
            except Exception:
                pass
            state.merit_auth = auth
            ui.notify("Login successful", type="positive")
            ctx["refresh"]()
        else:
            ctx["login_status"].content = (
                '<div class="merit-login-error">Login failed. '
                'Check your credentials and try again.</div>'
            )
            ui.notify("Login failed", type="negative")
    except Exception as e:
        ctx["login_status"].content = (
            f'<div class="merit-login-error">{e}</div>'
        )
        ui.notify(str(e), type="negative")


async def do_upload(ctx: dict):
    """Upload the selected pending joints to Merit.

    Selection comes from ``ctx["pending_check_items"]`` (set during the
    last ``refresh()``). Per-joint UI updates (pill colour, action cell,
    row class) come from ``ctx["row_refs"]``. Errors set the row to a
    red error state via the shared ``set_error`` helper.
    """
    state = ctx["state"]
    if not state.project:
        ui.notify("Load project first", type="warning")
        return
    if not state.merit_auth:
        ui.notify("Login to Merit first", type="warning")
        return

    selected = [s for s, cb in ctx["pending_check_items"] if cb.value]
    if not selected:
        ui.notify("Select joints to upload", type="warning")
        return
    # One upload at a time: a second click while one is running would
    # create a second inspection in Merit for every joint.
    if ctx.get("uploading"):
        ui.notify("An upload is already running", type="warning")
        return
    ctx["uploading"] = True
    try:
        await _upload_selected(ctx, state, selected)
    finally:
        ctx["uploading"] = False


async def _upload_selected(ctx: dict, state, selected: list):
    """Upload each selected joint, one after another (see do_upload)."""

    from ....merit.client import MeritClient
    from ....merit.payload import build_merit_payload
    from ....status import (
        write_merit_marker, read_merit_marker,
        write_pending_upload, read_pending_upload, clear_pending_upload,
    )
    from ...widgets.sheet_preview import is_findings_stale
    from ....writer import read_filled_sheet
    from ....riser_model import get_riser_model

    site_id = state.project.merit_site_id
    if not site_id:
        ui.notify("No Merit Site ID in config", type="negative")
        return

    set_error = ctx["set_error"]
    read_marker = ctx["read_marker"]
    merit_inspection_url = ctx["merit_inspection_url"]
    view_link = ctx["view_link"]

    try:
        client = MeritClient(state.merit_auth)
        lookup = await asyncio.get_event_loop().run_in_executor(
            None, client.build_riser_lookup, site_id)

        done = 0
        for i, short in enumerate(selected, 1):
            ref = ctx["row_refs"].get(short, {})
            pill = ref.get("pill")
            action = ref.get("action")
            row = ref.get("row")

            if pill:
                pill.content = (
                    '<span class="pill s-uploading">'
                    '<span class="dot"></span>Uploading</span>'
                )
            if row:
                row.classes(remove="success error")
                row.classes(add="uploading")

            # Already uploaded → reuse marker iid for the View link
            if read_merit_marker(state.project.output_dir, short):
                if pill:
                    pill.content = status_pill("uploaded")
                if action:
                    marker = read_marker(state, short)
                    existing_iid = (marker.get("inspection_id")
                                    or marker.get("id") or "")
                    url = merit_inspection_url(state, existing_iid)
                    action.content = (
                        '<div class="right-action">'
                        + (view_link(url) if url
                           else '<span class="text-muted small">'
                                'Already uploaded</span>')
                        + '</div>'
                    )
                if row:
                    row.classes(remove="uploading")
                    row.classes(add="success")
                continue

            # Completeness gate — never push an incomplete joint to Merit.
            # A Merit inspection covers both sides (PIN + RH PIN and
            # BOX + RH BOX); uploading with a side still missing would
            # create a partial record and also fail when reading the
            # absent sheet below. Hold the joint until all four photo
            # types are extracted.
            if not state.is_complete(short):
                miss = ", ".join(sorted(state.missing_sides(short))) or "photos"
                set_error(pill, action, row, f"Incomplete — waiting on {miss}")
                ui.notify(
                    f"{short}: incomplete, waiting on {miss}",
                    type="warning",
                )
                continue

            serial, w = state.project.lookup_serial_or_warn(short)
            if w:
                set_error(pill, action, row, w)
                ui.notify(f"{short}: {w}", type="negative")
                continue

            rid = lookup.get(serial)
            if not rid:
                set_error(pill, action, row, "Serial not in Merit")
                ui.notify(
                    f"{short}: serial not in Merit", type="negative"
                )
                continue

            # An earlier upload created an inspection in Merit and did not
            # finish: uploading again would leave a second one there.
            pending = read_pending_upload(state.project.output_dir, short)
            if pending is not None:
                piid = pending.get("inspection_id") or "?"
                set_error(pill, action, row, "Unfinished earlier upload")
                ui.notify(
                    f"{short}: an earlier upload created inspection {piid} in "
                    f"Merit and did not finish. Check it in Merit, then delete "
                    f"technical/MERIT_{short}.pending.json to upload again.",
                    type="negative", multi_line=True, timeout=0, close_button=True,
                )
                continue

            # The sheets are what is sent: they must be newer than the last
            # saved correction, exist, and hold values.
            if is_findings_stale(state, short):
                set_error(pill, action, row, "Sheets older than the findings")
                ui.notify(
                    f"{short}: findings were changed after the sheets were "
                    f"generated. Regenerate the sheets, then upload.",
                    type="negative",
                )
                continue
            m = state.project.riser_model
            # Locate the xlsx files: new layout (spreadsheets/) first,
            # legacy joint root as fallback so older joints still upload.
            from ....output_paths import spreadsheets_dir, joint_dir as _joint_dir
            new_jdir = spreadsheets_dir(state.project.output_dir, short)
            legacy_jdir = _joint_dir(state.project.output_dir, short)

            def _xlsx(fn):
                p = new_jdir / fn
                if p.exists():
                    return p
                return legacy_jdir / fn

            # One lookup for the model's canonical name and all three
            # sheet configs. The canonical name ("FT-H" → "FTH") is
            # what the merit payload validator expects.
            rm = get_riser_model(m)
            box_cfg = rm.config("Box")
            pin_cfg = rm.config("Pin")
            mt_cfg = rm.config("MainTube")
            filled = {
                "BOX": read_filled_sheet(_xlsx(f"BOX_{short}.xlsx"), box_cfg),
                "PIN": read_filled_sheet(_xlsx(f"PIN_{short}.xlsx"), pin_cfg),
                "MAIN_TUBE": read_filled_sheet(_xlsx(f"MAIN_TUBE_{short}.xlsx"), mt_cfg),
            }
            empty = [t for t, f in filled.items() if f is None or not f.cell_values]
            if empty:
                set_error(pill, action, row, f"Sheet missing or empty: {', '.join(empty)}")
                ui.notify(
                    f"{short}: {', '.join(empty)} sheet missing or empty. "
                    f"Regenerate the sheets, then upload.",
                    type="negative",
                )
                continue

            try:
                tmpl = await asyncio.get_event_loop().run_in_executor(
                    None, client.create_inspection, rid, "standard")
                iid = tmpl["data"]["inspection"]["id"]
                # Recorded before anything else can fail, so an unfinished
                # upload is never retried into a second inspection.
                write_pending_upload(state.project.output_dir, short, iid, rid)
                payload = build_merit_payload(
                    tmpl,
                    filled["BOX"],
                    filled["PIN"],
                    filled["MAIN_TUBE"],
                    box_cfg,
                    pin_cfg,
                    mt_cfg,
                    expected_model=rm.name,
                    expected_inspection_kind="standard",
                )
                await asyncio.get_event_loop().run_in_executor(
                    None, client.save_inspection, payload)
                write_merit_marker(
                    state.project.output_dir, short, iid, rid
                )
                clear_pending_upload(state.project.output_dir, short)
                state.invalidate(short)
                if pill:
                    pill.content = status_pill("uploaded")
                if action:
                    url = merit_inspection_url(state, iid)
                    action.content = (
                        '<div class="right-action">'
                        + (view_link(url) if url
                           else '<span class="text-muted small">Uploaded'
                                '</span>')
                        + '</div>'
                    )
                if row:
                    row.classes(remove="uploading")
                    row.classes(add="success")
                done += 1
                ui.notify(f"Uploaded {short}", type="positive")
            except Exception as e:
                set_error(pill, action, row, str(e)[:80])
                ui.notify(f"{short}: {e}", type="negative")

        ui.notify(
            f"Done · {done}/{len(selected)} uploaded",
            type="positive" if done else "warning"
        )
        # Refresh every tab, not just this one: an upload changes the
        # joint's status, which the dashboard pill/count and the review
        # rail must reflect immediately. Falls back to the upload-only
        # refresh if the cross-view hook isn't wired (older shells).
        rv = getattr(state, "refresh_views", None)
        if rv:
            rv()
        else:
            ctx["refresh"]()

    except Exception as e:
        ui.notify(str(e), type="negative")
        logger.exception("Upload error")