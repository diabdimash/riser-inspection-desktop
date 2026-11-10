"""Editable findings table widget.

Builds the HTML for the inline-editable findings table used by both
the Single tab (single mode + joint mode) and the Review tab.

Each row exposes:

* **Component**     — derived by parsing the raw text via ``parse_finding``
* **Cond badge**    — colored severity badge (1..5)
* **Raw input**     — text input that emits ``window.__single_find_emit(idx, value)``
                      on every keystroke; the view's ``ui.on("single_finding_edit", …)``
                      handler updates the underlying buffer
* **Sheet notes**   — ``describe_finding()`` rendering of the parsed finding
* **Delete button** — emits ``window.__single_find_del(idx)``

A trailing "Add row" button emits ``window.__single_find_add()``.

Signature
~~~~~~~~~
``editable_findings_table_html(buffer: list[str], saved: list[Finding] | None = None) -> str``

``buffer`` is the source-of-truth list of raw text strings. ``saved``
is an optional parallel list of original Finding objects (e.g. from
the vision model's structured output). When a row's raw text matches
its saved Finding's ``raw_text``, the widget uses the saved Finding
directly — preserving the model's interpretation in cases where
re-parsing the raw text would fail or produce a worse result (e.g.
"#2 - 3# ..." which the model interpreted as H2). When the user
edits a row (raw differs from saved), the widget falls back to
re-parsing so the new text drives the display.

The buffer index = row position; deletes just splice the buffer.

The widget is intentionally view-agnostic: it doesn't know whether the
backing buffer lives on a JointState, an active joint photo, or the
single-mode global state. The view wires the JS event ↔ buffer mutation.
"""

from ...notation import (
    resolve_component, describe_finding, parse_finding,
)
from ...models import get_spec
from ..theme.badges import cond_badge
from ..theme.icons import ICON_PLUS, ICON_X


def editable_findings_table_html(buffer: list, saved: list = None,
                                 spec=None) -> str:
    """Render the editable findings table from ``buffer`` (a list of raw
    marking strings).

    ``saved`` (optional) is a parallel list of original Finding objects.
    When provided, each row prefers the saved Finding for display when
    its raw text matches the saved one's ``raw_text`` (i.e. the user
    hasn't edited that row). Falls back to re-parsing on edit, or
    when ``saved`` isn't provided, or when no saved entry exists for
    a given row index.

    ``spec`` selects the per-model vocabulary for re-parsing and the
    component-name + notes columns. Defaults to HMF.

    Re-rendered on add / delete operations. NOT re-rendered on every
    keystroke — that would steal focus from the input the user is
    typing in. The view-level edit handler mutates the buffer silently
    and only triggers a re-render on add/del/save.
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
            # Prefer the saved Finding when raw is unchanged from
            # what was saved — preserves the vision model's
            # interpretation (e.g. "#2" → H2) that re-parsing
            # raw_text alone would lose.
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
                # describe_finding emits one line per clause separated by
                # \n (matching how the Excel cell renders). HTML collapses
                # \n to whitespace, so convert to <br> for the same visual
                # layout in the UI.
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