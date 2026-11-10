












"""Recent activity panel for the Reports tab.

Builds a feed of the project's last few significant events (extract /
generate / upload / report) inferred from filesystem mtimes. Up to 10
events shown, newest first.

Data discovery is filesystem-based (not state-based) so the feed
stays accurate after a fresh app start with no joints loaded into
memory yet — any project's history is readable from disk.
"""

import json
from datetime import datetime

from ...state import AppState
from ...theme.icons import ICON_FILE_EMPTY


def activity_panel(state: AppState) -> str:
    """Build the activity feed panel from the project's filesystem."""
    if not state.project:
        return activity_panel_empty()

    events = []
    out = state.project.output_dir
    if out.exists():
        from ....output_paths import (
            extract_json_read_path, merit_json_read_path, xlsx_files,
        )
        for d in out.iterdir():
            if not d.is_dir():
                continue
            short = d.name
            mfile = merit_json_read_path(out, short)
            if mfile.exists():
                events.append((mfile.stat().st_mtime,
                               f'Uploaded joint <span class="text-mono">'
                               f'{short}</span> to Merit'))
            xlsxs = xlsx_files(out, short)
            if xlsxs:
                t = max(f.stat().st_mtime for f in xlsxs)
                events.append((t, f'Generated {len(xlsxs)} sheet(s) for '
                                  f'joint <span class="text-mono">'
                                  f'{short}</span>'))
            ex = extract_json_read_path(out, short)
            if ex.exists():
                try:
                    data = json.loads(ex.read_text(encoding="utf-8"))
                    max_c = 0
                    sigs = []  # distinct, in first-seen order
                    for p in data.get("photos", []):
                        ex_data = p.get("extraction") or {}
                        for f in ex_data.get("findings", []):
                            try:
                                max_c = max(max_c,
                                            int(f.get("condition") or 0))
                            except Exception:
                                pass
                        sig = ex_data.get("signature")
                        if sig and sig not in sigs:
                            sigs.append(sig)
                    extra = ''
                    if max_c >= 5:
                        extra = (' · <span style="color:var(--bad);'
                                 'font-weight:500;">cond 5 detected</span>')
                    elif max_c == 4:
                        extra = (' · <span style="color:var(--warn-2);'
                                 'font-weight:500;">cond 4 detected</span>')
                    # "by DA" tag — small muted suffix after the cond
                    # annotation. Multiple inspectors join with commas.
                    # Suppressed entirely on legacy joints without
                    # signatures so the activity feed stays uncluttered.
                    if sigs:
                        extra += (
                            f' · <span class="text-muted">by '
                            f'{", ".join(sigs)}</span>'
                        )
                    events.append((ex.stat().st_mtime,
                                   f'Extracted joint <span class="text-mono">'
                                   f'{short}</span>{extra}'))
                except Exception:
                    events.append((ex.stat().st_mtime,
                                   f'Extracted joint <span class="text-mono">'
                                   f'{short}</span>'))

    rdir = state.project.reports_dir
    if rdir.exists():
        for f in rdir.iterdir():
            if (f.is_file() and f.name.lower().startswith("daily")
                    and f.suffix.lower() in (".xlsx", ".md")):
                events.append((f.stat().st_mtime,
                               'Daily report generated · '
                               f'<span class="text-mono">{f.name}</span>'))

    events.sort(key=lambda x: -x[0])
    events = events[:30]

    if not events:
        return activity_panel_empty()

    rows_html = "".join(
        '<div class="activity-row">'
        f'<div class="t">'
        f'{datetime.fromtimestamp(t).strftime("%H:%M")}</div>'
        f'<div class="m">{msg}</div>'
        '</div>'
        for t, msg in events
    )
    return (
        '<div class="panel">'
          '<div class="panel-header">'
            '<h2>Recent activity</h2>'
            f'<span class="sub">{len(events)} event'
            f'{"s" if len(events) != 1 else ""}</span>'
          '</div>'
          f'<div class="activity-list">{rows_html}</div>'
        '</div>'
    )


def activity_panel_empty() -> str:
    """No-activity placeholder for the activity panel."""
    return (
        '<div class="panel">'
          '<div class="panel-header"><h2>Recent activity</h2></div>'
          '<div class="alerts-empty">'
            f'{ICON_FILE_EMPTY}'
            '<div class="alerts-empty-title">No activity yet</div>'
          '</div>'
        '</div>'
    )