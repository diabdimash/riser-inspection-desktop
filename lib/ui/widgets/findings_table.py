"""Editable findings table, used by the Review and Single tabs.

Each row has the component, condition badge, raw text input, sheet notes
and a delete button. Typing calls window.__single_find_emit(idx, value),
delete calls __single_find_del(idx), Add row calls __single_find_add().
The view hooks those up to whatever buffer it keeps.
"""

from ...notation import (
    resolve_component, describe_finding, parse_finding,
)
from ...models import get_spec
from ..theme.badges import cond_badge
from ..theme.icons import ICON_PLUS, ICON_X


def editable_findings_table_html(buffer: list, saved: list = None,
                                 spec=None) -> str:
    """Table HTML for `buffer`, a list of raw marking strings.

    A row whose text still matches its `saved` Finding shows that Finding,
    edited rows get re-parsed with `spec` (HMF by default). Only re-render on
    add / delete / save: re-rendering on each keystroke steals focus.
    """
    if spec is None:
        spec = get_spec("HMF")
    rows_html = []
    for i, raw in enumerate(buffer):
        comp_name = '<span class="text-muted">—</span>'
        cond_html = '<span class="cond c0">—</span>'
        notes = ''
        if raw and raw.strip():
            f = None
            # unedited row: keep the model's reading (e.g. "#2" as H2),
            # re-parsing the text would lose it
            if saved is not None and i < len(saved):
                saved_f = saved[i]
                if saved_f is not None and raw == saved_f.raw_text:
                    f = saved_f
            if f is None:
                try:
                    f = parse_finding(raw, spec=spec)
                except Exception:
                    f = None
            if f is not None:
                comp_name = spec.components.get(
                    resolve_component(f.component, spec),
                    f.component or "?"
                )
                cond_html = cond_badge(f.condition)
                notes = (describe_finding(f, spec=spec) or "")
                notes = notes.replace("<", "&lt;").replace(">", "&gt;")
                # one line per clause, like the Excel cell
                notes = notes.replace("\n", "<br>")
            else:
                comp_name = (
                    '<span class="text-muted" '
                    'style="font-style:italic;">unparseable</span>'
                )
        raw_attr = (
            (raw or "").replace("&", "&amp;")
            .replace('"', "&quot;").replace("<", "&lt;")
        )
        rows_html.append(
            '<tr>'
            f'<td class="cell-comp">{comp_name}</td>'
            f'<td class="cell-cond">{cond_html}</td>'
            '<td class="cell-edit">'
            '<input class="findings-input" type="text" '
            f'data-idx="{i}" value="{raw_attr}" '
            'placeholder="Type marking, e.g. TI-2#" '
            'oninput="window.__single_find_emit && '
            f'window.__single_find_emit({i}, this.value)" />'
            '</td>'
            f'<td class="cell-notes">{notes}</td>'
            '<td class="cell-actions">'
            '<button class="row-del-btn" type="button" '
            f'onclick="window.__single_find_del && '
            f'window.__single_find_del({i})" '
            f'title="Delete row">{ICON_X}</button>'
            '</td>'
            '</tr>'
        )
    empty_msg = ''
    if not rows_html:
        empty_msg = (
            '<tr><td colspan="5" '
            'style="padding:18px;text-align:center;'
            'color:var(--muted);">'
            'No findings. Click <strong>Add row</strong> below '
            'to enter one.</td></tr>'
        )
    add_row = (
        '<tr class="add-row"><td colspan="5">'
        '<button class="row-add-btn" type="button" '
        'onclick="window.__single_find_add && '
        'window.__single_find_add()">'
        f'{ICON_PLUS}<span>Add row</span></button></td></tr>'
    )
    return (
        '<div class="tbl-wrap single-findings-table">'
        '<table class="tbl findings-tbl">'
        '<thead><tr>'
        '<th style="width:170px;">Component</th>'
        '<th style="width:60px;text-align:center;">Cond</th>'
        '<th style="width:240px;">Raw marking</th>'
        '<th>Sheet notes</th>'
        '<th style="width:36px;"></th>'
        '</tr></thead>'
        f'<tbody>{empty_msg}{"".join(rows_html)}{add_row}</tbody>'
        '</table>'
        '</div>'
    )