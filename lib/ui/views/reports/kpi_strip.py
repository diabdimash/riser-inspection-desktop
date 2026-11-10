"""KPI strip at the top of the Reports tab. Plain HTML, no state."""


def kpi_strip(report_count: int, last_dt, c4: int, c5: int) -> str:
    """Render the KPI strip. last_dt is None when there are no reports yet,
    and the cond 5 card turns red when c5 > 0."""
    last_str = "—"
    last_sub = "No reports yet"
    if last_dt:
        last_str = last_dt.strftime("%b %d · %H:%M")
        last_sub = last_dt.strftime("daily_%Y-%m-%d")
    bad_card = (' style="background:var(--bad-bg);border-color:var(--bad-bd);"'
                if c5 else '')
    bad_color = ' style="color:var(--bad);"' if c5 else ''
    return (
        '<div class="dash-grid">'
          '<div class="stat">'
            '<div class="lbl">Reports generated</div>'
            f'<div class="num">{report_count}</div>'
            '<div class="sub">in this project</div>'
          '</div>'
          '<div class="stat">'
            '<div class="lbl">Last report</div>'
            f'<div class="num" style="font-size:18px;line-height:1.2;">'
            f'{last_str}</div>'
            f'<div class="sub text-mono" style="font-size:11px;">'
            f'{last_sub}</div>'
          '</div>'
          '<div class="stat acc-ready">'
            '<div class="lbl">Cond 4 alerts</div>'
            f'<div class="num">{c4}</div>'
            '<div class="sub">Re-inspect required</div>'
          '</div>'
          f'<div class="stat"{bad_card}>'
            f'<div class="lbl"{bad_color}>Cond 5 alerts</div>'
            f'<div class="num"{bad_color}>{c5}</div>'
            f'<div class="sub"{bad_color}>Replace immediately</div>'
          '</div>'
        '</div>'
    )
