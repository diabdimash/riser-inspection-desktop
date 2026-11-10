





"""Condition alerts panel for the Reports tab.

Lists every condition-4 / condition-5 finding across all extracted
joints. Each row carries an Open-photo button that opens the
originating photo in a modal (wired via the ``window.__open_alert_photo``
JS bridge — see ``handlers.py``).

Three states:

* ``alerts_panel(alerts)`` — list with rows; if the list is empty
  it switches to a green "All clear" state ("Every extracted finding
  is condition 3 or below").
* ``alerts_panel_empty()`` — the "no project loaded" placeholder
  shown before any project is opened.
"""

from ...theme.icons import ICON_ALERT, ICON_CHECK, ICON_FILE_EMPTY, ICON_CAMERA
from ...theme import cond_badge


def alerts_panel(alerts: list) -> str:
    """Build the alert list panel.

    ``alerts`` is a list of dicts produced by
    :func:`services.collectors.collect_alerts`. Empty list → green
    "all clear" state.
    """
    if not alerts:
        return (
            '<div class="panel alert-panel-clear">'
              '<div class="panel-header">'
                f'<h2 style="color:var(--ok-2);">{ICON_CHECK}'
                '<span style="margin-left:6px;">Condition alerts</span></h2>'
                '<span class="sub" style="color:var(--ok-2);">'
                'No condition 4 or 5 findings</span>'
              '</div>'
              '<div class="alerts-empty">'
                '<div class="alerts-empty-title">All clear</div>'
                '<div class="alerts-empty-sub">Every extracted finding '
                'is condition 3 or below.</div>'
              '</div>'
            '</div>'
        )

    head_row = (
        '<div class="alert-row alert-header">'
        '<div>Joint</div>'
        '<div>Component</div>'
        '<div style="text-align:center;">Cond</div>'
        '<div>Note</div>'
        '<div style="text-align:right;">Photo</div>'
        '</div>'
    )

    body_rows = []
    for a in alerts[:200]:  # generous cap
        joint = a["joint"]
        fname = (a.get("photo") or "").replace("'", "\\'")
        joint_js = joint.replace("'", "\\'")
        has_photo = bool(a.get("photo"))
        cond_html = cond_badge(a["condition"])
        note = (a["note"] or "").replace("<", "&lt;").replace(">", "&gt;")
        note = note.replace("\n", "<br>")

        if has_photo:
            cell_action = (
                f'<button class="alert-photo-btn" '
                f'onclick="window.__open_alert_photo('
                f'\'{joint_js}\', \'{fname}\')" '
                f'title="View source photo">'
                f'{ICON_CAMERA}<span>View</span></button>'
            )
        else:
            cell_action = (
                '<span class="text-muted small" '
                'title="No source photo recorded">—</span>'
            )

        body_rows.append(
            f'<div class="alert-row" data-joint="{joint}">'
            f'<div class="mono">{joint}</div>'
            f'<div>{a["component"]}</div>'
            f'<div style="text-align:center;">{cond_html}</div>'
            f'<div class="cell-notes">{note}</div>'
            f'<div style="text-align:right;">{cell_action}</div>'
            '</div>'
        )

    return (
        '<div class="panel alert-panel">'
          '<div class="panel-header alert-panel-header">'
            f'<h2>{ICON_ALERT}<span style="margin-left:6px;">'
            'Condition alerts</span></h2>'
            f'<span class="findings-count" style="margin-left:auto;">'
            f'{len(alerts)}</span>'
          '</div>'
          f'{head_row}'
          '<div class="alert-list">'
          + ''.join(body_rows) +
          '</div>'
        '</div>'
    )


def alerts_panel_empty(state_loaded: bool = False) -> str:
    """No-project-loaded placeholder for the alerts panel."""
    return (
        '<div class="panel">'
          '<div class="panel-header">'
            f'<h2>{ICON_ALERT}<span style="margin-left:6px;">'
            'Condition alerts</span></h2>'
          '</div>'
          '<div class="alerts-empty">'
            f'{ICON_FILE_EMPTY}'
            '<div class="alerts-empty-title">No project loaded</div>'
            '<div class="alerts-empty-sub">Load a project from the '
            'header to see condition alerts.</div>'
          '</div>'
        '</div>'
    )