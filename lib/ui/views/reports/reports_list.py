"""Previous reports list for the Reports tab.

Groups generated report files by date (Today / Yesterday / explicit
date) and renders a row per file with size + open button. The Open
button calls the ``window.__open_report`` JS bridge to trigger a
download via the server (see ``handlers.py``).

Empty state shows a friendly "No reports yet" placeholder.
"""

from collections import defaultdict
from datetime import datetime
from pathlib import Path

from ...theme.icons import ICON_FILE_EMPTY


def reports_list_panel(report_files: list) -> str:
    """Render the panel.

    ``report_files`` is a list of ``Path`` objects (already filtered
    to ``daily*`` files with .xlsx/.md extensions, newest first).
    Empty list → "no reports yet" placeholder.
    """
    if not report_files:
        return (
            '<div class="panel">'
              '<div class="panel-header">'
                '<h2>Previous reports</h2>'
                '<span class="sub">No reports yet</span>'
              '</div>'
              '<div class="alerts-empty">'
                f'{ICON_FILE_EMPTY}'
                '<div class="alerts-empty-title">No reports yet</div>'
                '<div class="alerts-empty-sub">Generate a daily Excel '
                'report to see it here.</div>'
              '</div>'
            '</div>'
        )

    # Group by date
    groups = defaultdict(list)
    for f in report_files:
        dt = datetime.fromtimestamp(f.stat().st_mtime)
        key = dt.strftime("%Y-%m-%d")
        groups[key].append((f, dt))

    sorted_keys = sorted(groups.keys(), reverse=True)
    today = datetime.now().date()
    body = []
    for key in sorted_keys:
        items = groups[key]
        sample_dt = items[0][1]
        d = sample_dt.date()
        if d == today:
            label = "Today, " + sample_dt.strftime('%b %d').replace(' 0', ' ')
        else:
            try:
                delta = (today - d).days
                if delta == 1:
                    label = ("Yesterday, "
                             + sample_dt.strftime('%b %d').replace(' 0', ' '))
                else:
                    label = sample_dt.strftime("%b %d, %Y").replace(" 0", " ")
            except Exception:
                label = key

        rows_html = "".join(
            '<div class="report-row">'
            f'<div class="file-icon">'
            f'{_kind_label(f)}</div>'
            f'<div class="name">{f.name}</div>'
            f'<div class="meta">{dt.strftime("%H:%M")}</div>'
            f'<div class="meta">{f.stat().st_size // 1024} KB</div>'
            '<div style="display:flex;gap:4px;justify-content:flex-end;">'
            f'<button class="btn sm flat" '
            f'onclick="window.__open_report && window.__open_report(\''
            f'{f.name}\')">Open</button>'
            '</div>'
            '</div>'
            for f, dt in items
        )

        body.append(
            '<div class="report-day-group">'
              f'<div class="day-label">{label} '
              f'<span class="meta">· {len(items)} report'
              f'{"s" if len(items) != 1 else ""}</span></div>'
              f'{rows_html}'
            '</div>'
        )

    return (
        '<div class="panel">'
          '<div class="panel-header">'
            '<h2>Previous reports</h2>'
            f'<span class="sub">{len(report_files)} report'
            f'{"s" if len(report_files) != 1 else ""} '
            '· newest first</span>'
          '</div>'
          '<div class="panel-pad">'
            f'{"".join(body)}'
          '</div>'
        '</div>'
    )


def _kind_label(f: Path) -> str:
    """Tiny file-type label shown in the leftmost cell of each report row."""
    ext = f.suffix.lower().lstrip(".")
    if ext == "xlsx":
        return "XLS"
    if ext == "md":
        return "MD"
    return ext.upper()[:4] or "—"
