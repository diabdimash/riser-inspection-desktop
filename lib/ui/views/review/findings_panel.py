"""Editable findings table for the selected photo on the Review tab.

Edits go into ctx["findings_buffer"] through the JS bridge. The model spec
comes from ctx["spec"] so FT-H names like DPG show up right.
"""

import logging

from nicegui import ui

from ...state import AppState
from ...theme import cond_badge
from ....notation import (resolve_component,
                          describe_finding, parse_finding)
from ....models import get_spec
from ....fill import render_finding_portions
from ....riser_model import get_riser_model
from ...widgets.findings_header import findings_header

logger = logging.getLogger(__name__)


def build(state: AppState, ctx: dict) -> None:
    """Build the findings panel and put its elements on `ctx`."""
    findings_panel = ui.element("div").classes("panel").style(
        "margin-bottom:8px;"
    )
    ctx["findings_panel"] = findings_panel
    with findings_panel:
        with ui.element("div").classes("panel-header"):
            ctx["findings_title"] = ui.html(
                '<h2>Findings</h2>'
                '<span class="sub">No photo selected</span>'
            )
            with ui.element("div").classes("right"):
                ctx["btn_save"] = ui.element("button") \
                    .classes("btn sm primary") \
                    .style("min-width:96px;justify-content:center;")
                with ctx["btn_save"]:
                    ui.html("Save edits")
        ctx["findings_body"] = ui.element("div").classes("tbl-wrap")
        with ctx["findings_body"]:
            ctx["findings_table_container"] = ui.element("div")


def render_for_photo(ctx: dict, photo: dict) -> None:
    """Load the photo's findings into the buffer and redraw the table.

    The saved findings go on ctx too, so unedited rows keep the model's own reading.
    """
    # Keep unsaved edits when moving away and bring them back when this photo shows again.
    unsaved = ctx.setdefault("findings_unsaved", {})
    shown = ctx.get("findings_key")
    if shown is not None and ctx["findings_dirty"]["value"]:
        unsaved[shown] = list(ctx["findings_buffer"])
    key = ((ctx.get("selected") or {}).get("short"), photo.get("filename"))
    ctx["findings_key"] = key

    ex = photo.get("extraction")
    ctx["findings_photo_type"] = photo.get("type")
    ctx["findings_buffer"].clear()
    if ex and ex.findings:
        for f in ex.findings:
            ctx["findings_buffer"].append(f.raw_text or "")
        ctx["findings_saved"] = list(ex.findings)
    else:
        ctx["findings_saved"] = []
    ctx["findings_dirty"]["value"] = False
    if key in unsaved:
        ctx["findings_buffer"][:] = unsaved.pop(key)
        ctx["findings_dirty"]["value"] = True
    update_header(ctx)
    render_findings_table(ctx)


def findings_from_rows(saved_findings, rows, parse) -> tuple:
    """Turn the edited rows into `(findings, warnings)` to save.

    Unchanged rows keep their saved finding. Match by text, not position,
    otherwise deleting a row shifts the rest onto the wrong findings.
    Edited rows go through `parse`, failures end up in warnings.
    """
    unused: dict = {}
    for f in saved_findings or []:
        if f is not None:
            unused.setdefault((f.raw_text or "").strip(), []).append(f)
    findings, warnings = [], []
    for raw in rows:
        raw = (raw or "").strip()
        if unused.get(raw):
            findings.append(unused[raw].pop(0))
            continue
        if not raw:
            continue
        try:
            findings.append(parse(raw))
        except Exception:
            warnings.append(f"Parse error: {raw}")
    return findings, warnings


def forget_unsaved(ctx: dict, short: str) -> None:
    """Drop held unsaved edits for a joint that was just re-extracted."""
    unsaved = ctx.get("findings_unsaved") or {}
    for key in [k for k in unsaved if k[0] == short]:
        del unsaved[key]


def render_findings_table(ctx: dict) -> None:
    """Redraw the findings table from findings_buffer.

    Unedited rows show the saved finding, edited rows are re-parsed so the
    user sees what their typing turns into.
    """
    ctx["findings_table_container"].clear()

    saved_findings = ctx.get("findings_saved") or []
    spec = ctx.get("spec") or get_spec("HMF")

    # Show each row's actual sheet text, using the sheet's own renderer.
    # RH photos or any error fall back to describe_finding.
    portions, dropped_raws = {}, set()
    photo_type = (ctx.get("findings_photo_type") or "").upper()
    side = "Pin" if "PIN" in photo_type else ("Box" if "BOX" in photo_type else None)
    if side and not photo_type.startswith("RH"):
        try:
            cfg = get_riser_model(spec.name).config(side)
            fl = []
            for j, rw in enumerate(ctx["findings_buffer"]):
                if not (rw and rw.strip()):
                    continue
                cand = saved_findings[j] if j < len(saved_findings) else None
                if cand is not None and rw == (cand.raw_text or ""):
                    fl.append(cand)
                else:
                    try:
                        fl.append(parse_finding(rw, spec=spec))
                    except Exception:
                        pass
            portions, dropped_raws = render_finding_portions(fl, cfg, spec)
        except Exception:
            logger.exception("portion render failed; using describe_finding")
            portions, dropped_raws = {}, set()

    rows_html = []
    for i, raw in enumerate(ctx["findings_buffer"]):
        comp_name = '<span class="text-muted">—</span>'
        cond_html = '<span class="cond c0">—</span>'
        notes = ''
        if raw and raw.strip():
            f = None
            # Unchanged text: use the saved finding.
            if i < len(saved_findings):
                cand = saved_findings[i]
                if cand is not None and raw == (cand.raw_text or ""):
                    f = cand
            if f is None:
                try:
                    f = parse_finding(raw, spec=spec)
                except Exception:
                    f = None
            if f is not None:
                comp_name = spec.components.get(
                    resolve_component(f.component, spec), f.component or "?"
                )
                cond_html = cond_badge(f.condition)
                if raw in portions:
                    notes = portions[raw]
                elif raw in dropped_raws:
                    notes = "dropped — not on this side"
                else:
                    notes = describe_finding(f, spec=spec) or ""
                notes = notes.replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
            else:
                comp_name = (
                    '<span class="text-muted" style="font-style:italic;">'
                    'unparseable</span>'
                )

        raw_attr = raw.replace('"', '&quot;').replace("<", "&lt;")
        rows_html.append(
            '<tr>'
            f'<td class="cell-comp">{comp_name}</td>'
            f'<td class="cell-cond">{cond_html}</td>'
            '<td class="cell-edit">'
            f'<input class="findings-input" type="text" '
            f'data-idx="{i}" value="{raw_attr}" '
            f'placeholder="Type marking, e.g. TI-2#" '
            f'oninput="window.__find_emit && window.__find_emit('
            f'{i}, this.value)" />'
            '</td>'
            f'<td class="cell-notes">{notes}</td>'
            '<td class="cell-actions">'
            f'<button class="row-del-btn" type="button" '
            f'onclick="window.__find_del && window.__find_del({i})" '
            'title="Delete row">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            'style="width:13px;height:13px;">'
            '<line x1="18" y1="6" x2="6" y2="18"/>'
            '<line x1="6" y1="6" x2="18" y2="18"/></svg>'
            '</button>'
            '</td>'
            '</tr>'
        )

    add_row = (
        '<tr class="add-row"><td colspan="5">'
        '<button class="row-add-btn" type="button" '
        'onclick="window.__find_add && window.__find_add()">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        'style="width:13px;height:13px;">'
        '<line x1="12" y1="5" x2="12" y2="19"/>'
        '<line x1="5" y1="12" x2="19" y2="12"/></svg>'
        'Add row</button>'
        '</td></tr>'
    )

    empty_msg = ''
    if not ctx["findings_buffer"]:
        empty_msg = (
            '<tr><td colspan="5" '
            'style="padding:18px;text-align:center;color:var(--muted);">'
            'No findings. Click <strong>Add row</strong> below to enter one.'
            '</td></tr>'
        )

    table_html = (
        '<table class="tbl findings-tbl">'
        '<thead><tr>'
        '<th style="width:170px;">Component</th>'
        '<th style="width:60px;text-align:center;">Cond</th>'
        '<th style="width:290px;">Raw marking</th>'
        '<th>Sheet notes</th>'
        '<th style="width:36px;"></th>'
        '</tr></thead>'
        f'<tbody>{empty_msg}{"".join(rows_html)}{add_row}</tbody>'
        '</table>'
    )

    with ctx["findings_table_container"]:
        ui.html(table_html)


def update_header(ctx: dict) -> None:
    """Redraw just the header (type, count, unsaved dot), not the table."""
    state = ctx["state"]
    short = ctx["selected"]["short"]
    if not short or not state.project:
        ctx["findings_title"].content = findings_header(
            placeholder="No photo selected"
        )
        return
    js = state.get_joint(short)
    idx = ctx["photo_idx"]["value"]
    if not js.photos or idx >= len(js.photos):
        ctx["findings_title"].content = findings_header(
            placeholder=f"Joint {short} · not extracted"
        )
        return
    p = js.photos[idx]
    ptype = (p.get("type") or "—").upper()
    ctx["findings_title"].content = findings_header(
        ptype=ptype if ptype != "—" else "",
        count=len(ctx["findings_buffer"]),
        dirty=ctx["findings_dirty"]["value"],
    )


def render_empty(ctx: dict, message: str = "No photo selected") -> None:
    """Header with a message and no table, for when there's nothing extracted to show."""
    ctx["findings_title"].content = findings_header(placeholder=message)
    ctx["findings_table_container"].clear()