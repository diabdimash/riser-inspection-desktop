"""Findings panel for the Review tab.

Shows the editable findings table for the currently-selected photo:

* Header — photo type pill + finding count + Save button (with
  unsaved-edit indicator dot)
* Table — one row per finding, with parsed component name, condition
  badge, raw marking input (live-syncs back to ``ctx["findings_buffer"]``
  via JS bridge), sheet-notes preview, delete-row button. "Add row"
  footer for inserting blank rows.

Public API:

* :func:`build` — create the layout under the current parent and
  store element refs onto ``ctx``.
* :func:`render_for_photo` — populate the panel from an extraction
  (called by photo_panel.render after picking the new active photo).
* :func:`render_findings_table` — re-render just the table from the current
  buffer (called after add / delete).
* :func:`update_header` — re-render just the panel header (call when
  dirty flag flips without table changes).

The current project's :class:`ModelSpec` is read from ``ctx["spec"]``
(set by the wire() handler in handlers.py) so model-specific vocabulary
— FT-H's DPG location, future MR6 component codes — renders correctly
in the parsed-component column and the sheet-notes preview.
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
    """Build the findings panel under the current parent.

    Stores onto ``ctx``: ``findings_panel``, ``findings_title``,
    ``btn_save``, ``findings_body``, ``findings_table_container``.
    """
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
    """Reset the buffer + dirty flag from ``photo``'s extraction and
    re-render the table.

    Called when the active photo changes — the buffer is the source of
    truth during edits, so we sync it from disk state every time we
    enter the photo. We also stash the original Findings on the
    context so :func:`render_findings_table` can prefer them for unedited rows
    (preserves the vision model's structured interpretation).
    """
    # Unsaved edits are held, not thrown away, when the view moves on
    # (another photo, a rotation, a refresh), and come back, still marked
    # unsaved, when this photo is shown again.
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
    """The findings to save from the edited rows: ``(findings, warnings)``.

    A row whose text is unchanged keeps its saved finding, so the vision
    model's structured reading of it is not replaced by a re-parse of the
    text. Rows are matched to saved findings by their text, not their
    position: deleting a row must not shift the others onto the wrong
    finding. A finding the model gave no text for shows as an empty row
    and is kept. Edited rows are parsed with ``parse``; ones that fail are
    reported in the warnings.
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
    """Drop unsaved edits held for a joint whose photos were just read
    again: they describe findings that have been replaced."""
    unsaved = ctx.get("findings_unsaved") or {}
    for key in [k for k in unsaved if k[0] == short]:
        del unsaved[key]


def render_findings_table(ctx: dict) -> None:
    """Render just the findings table, using the current ``findings_buffer``.

    Distinct from ``dashboard.handlers.render_table`` which renders the
    joints overview table — this one renders the editable findings
    list for a single photo.

    Prefers the saved Finding (stashed on ctx by ``render_for_photo``)
    when its ``raw_text`` matches the buffer entry exactly — this
    keeps the vision model's interpretation visible for unedited
    rows. Edited rows fall back to ``parse_finding`` so the user
    sees feedback on their typing.

    Reads the project's spec from ``ctx["spec"]`` (set by the
    handlers' wire(); defaults to HMF if absent).
    """
    ctx["findings_table_container"].clear()

    saved_findings = ctx.get("findings_saved") or []
    spec = ctx.get("spec") or get_spec("HMF")

    # Per-row sheet portions: each row shows the exact line(s) that finding
    # contributes to the sheet (via the same normalizer + renderer the sheet
    # uses). Falls back to describe_finding for RH photos / any error so the
    # table can never break.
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
            # Prefer saved when raw is unchanged from the saved
            # raw_text — preserves the model's structured form.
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
    """Refresh just the findings panel-header (without re-rendering table).

    Used when the dirty flag flips, or when the active photo changes
    but the panel is otherwise unaffected (e.g. when there are no
    findings to render but the header still needs the photo type).
    """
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
    """Show a header-only state with no table rows.

    Called when no joint is selected, or when the selected joint has
    no extracted photos yet.
    """
    ctx["findings_title"].content = findings_header(placeholder=message)
    ctx["findings_table_container"].clear()