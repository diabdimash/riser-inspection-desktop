"""Report writing service — generate the daily Excel report.

The Excel file has two sheets:

* **Summary**  — project header, key metrics block (joint counts,
  cond 4/5 totals), and a FINDINGS BY JOINT block with merged Joint
  cells per group, all on one page so the report reads top-to-bottom.

* **Joints**   — per-joint roll-up: short number, serial, status,
  generated sheets count, worst condition seen.

Returns the path to the written file, or ``None`` if there's nothing
worth reporting on (no joints with output yet).

Pure operation: takes ``AppState``, mutates the filesystem under
``project.reports_dir``, returns the resulting Path. No NiceGUI imports.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..state import AppState

from .collectors import (
    collect_all_findings, collect_alerts, collect_joints,
)

logger = logging.getLogger(__name__)


def write_excel_report(state: AppState) -> Optional[Path]:
    """Generate an .xlsx daily report.

    Sheets:
      1. Summary  — project header, key metrics, and findings grouped
                    by joint (with merged Joint cells per group) all
                    on one page so the report reads top-to-bottom
      2. Joints   — per-joint roll-up: photos received, pin/box side
                    state + inspector per side, plain-English status,
                    worst condition, sheets, upload state

    Returns the path to the written file, or None if there's nothing
    worth reporting on (no joints with output yet)."""
    if not state.project:
        return None

    proj = state.project
    findings_by_joint = collect_all_findings(state)
    joint_rows = collect_joints(state)
    alerts = collect_alerts(state)  # for cond 4/5 counts in the metrics block

    if not joint_rows and not findings_by_joint:
        return None

    proj.reports_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now()
    fname = f"daily_{ts.strftime('%Y-%m-%d_%H%M%S')}.xlsx"
    report_path = proj.reports_dir / fname

    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()

    # ---------- Shared styles ----------
    title_font   = Font(name="Calibri", size=16, bold=True, color="0F172A")
    section_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    section_fill = PatternFill("solid", fgColor="0F172A")
    section_align = Alignment(horizontal="left", vertical="center",
                              indent=1)
    header_font  = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    header_fill  = PatternFill("solid", fgColor="334155")
    header_align = Alignment(horizontal="left", vertical="center")
    label_font   = Font(name="Calibri", size=10, bold=True, color="475569")
    label_align  = Alignment(horizontal="left", vertical="center", indent=1)
    value_align  = Alignment(horizontal="left", vertical="center")

    cell_align   = Alignment(horizontal="left", vertical="top",
                             wrap_text=True)
    center_align = Alignment(horizontal="center", vertical="center")
    joint_align  = Alignment(horizontal="center", vertical="center")
    joint_font   = Font(name="Calibri", size=11, bold=True, color="0F172A")
    joint_fill   = PatternFill("solid", fgColor="F1F5F9")

    thin = Side(border_style="thin", color="E2E8F0")
    cell_border = Border(left=thin, right=thin, top=thin, bottom=thin)

    cond4_fill = PatternFill("solid", fgColor="FFF7ED")
    cond5_fill = PatternFill("solid", fgColor="FEF2F2")
    cond0_fill = PatternFill("solid", fgColor="F1F5F9")

    NCOLS = 5  # the findings table is 5 cols wide; section bars span all 5

    def _section_bar(ws, row, label):
        """Write a dark band that visually separates sections."""
        ws.merge_cells(start_row=row, end_row=row,
                       start_column=1, end_column=NCOLS)
        c = ws.cell(row=row, column=1, value=label)
        c.font = section_font
        c.fill = section_fill
        c.alignment = section_align
        ws.row_dimensions[row].height = 22

    def _set_widths(ws, widths):
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

    # ===========================================================
    # Sheet 1: Summary (project header + metrics + findings)
    # ===========================================================
    ws1 = wb.active
    ws1.title = "Summary"

    # ---- Title row ----
    ws1.merge_cells(start_row=1, end_row=1, start_column=1, end_column=NCOLS)
    title_cell = ws1.cell(row=1, column=1,
                          value="Daily Inspection Report")
    title_cell.font = title_font
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[1].height = 28

    ws1.merge_cells(start_row=2, end_row=2, start_column=1, end_column=NCOLS)
    date_cell = ws1.cell(row=2, column=1,
                         value=ts.strftime("%A, %B %d, %Y · %H:%M"))
    date_cell.font = Font(name="Calibri", size=10, color="64748B",
                          italic=True)
    date_cell.alignment = Alignment(horizontal="left", vertical="center")

    # ---- Project info section ----
    row = 4
    _section_bar(ws1, row, "  PROJECT")
    row += 1
    project_info = [
        ("Project",     proj.project_code or "—"),
        ("Client",      proj.client or "—"),
        ("Rig",         proj.rig or "—"),
        ("Riser model", proj.riser_model or "—"),
        ("Inspectors",
         ", ".join(proj.inspectors) if proj.inspectors else "—"),
    ]
    for k, v in project_info:
        ws1.cell(row=row, column=1, value=k).font = label_font
        ws1.cell(row=row, column=1).alignment = label_align
        # Span the value across cols 2..NCOLS for breathing room
        ws1.merge_cells(start_row=row, end_row=row,
                        start_column=2, end_column=NCOLS)
        vc = ws1.cell(row=row, column=2, value=v)
        vc.alignment = value_align
        row += 1

    # ---- Key metrics section ----
    row += 1
    _section_bar(ws1, row, "  KEY METRICS")
    row += 1
    metrics = [
        ("Joints in dictionary",
         len(proj.joint_dict)),
        ("Joints processed",
         sum(1 for r in joint_rows if r["sheets"] > 0)),
        ("Joints uploaded",
         sum(1 for r in joint_rows if r["status"] == "uploaded")),
        ("Sheets generated",
         sum(r["sheets"] for r in joint_rows)),
        ("Total findings",
         len(findings_by_joint)),
        ("Condition 4 alerts",
         sum(1 for a in alerts if a["condition"] == 4)),
        ("Condition 5 alerts",
         sum(1 for a in alerts if a["condition"] >= 5)),
    ]
    for k, v in metrics:
        ws1.cell(row=row, column=1, value=k).font = label_font
        ws1.cell(row=row, column=1).alignment = label_align
        ws1.merge_cells(start_row=row, end_row=row,
                        start_column=2, end_column=NCOLS)
        vc = ws1.cell(row=row, column=2, value=v)
        vc.alignment = value_align
        if isinstance(v, int):
            vc.number_format = "#,##0"
        row += 1

    # ---- Findings by Joint section ----
    row += 1
    _section_bar(ws1, row, "  FINDINGS BY JOINT")
    row += 1

    # Column header row
    headers = ["Joint", "Component", "Cond", "Note", "Source photo"]
    for col_idx, h in enumerate(headers, 1):
        c = ws1.cell(row=row, column=col_idx, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = header_align
        c.border = cell_border
    row += 1

    # Body rows — group by joint with merged Joint cell per section
    current_joint = None
    joint_start_row = None

    def _close_joint_merge(ws, joint, start_row, end_row):
        if start_row is None or end_row < start_row:
            return
        if end_row > start_row:
            ws.merge_cells(start_row=start_row, end_row=end_row,
                           start_column=1, end_column=1)
        c = ws.cell(row=start_row, column=1)
        c.value = joint
        c.font = joint_font
        c.fill = joint_fill
        c.alignment = joint_align
        c.border = cell_border

    for f in findings_by_joint:
        if f["joint"] != current_joint:
            _close_joint_merge(ws1, current_joint, joint_start_row,
                               row - 1)
            current_joint = f["joint"]
            joint_start_row = row

        ws1.cell(row=row, column=2, value=f["component"]) \
            .alignment = cell_align
        cc = ws1.cell(row=row, column=3, value=f["condition"])
        cc.alignment = center_align
        ws1.cell(row=row, column=4, value=f["note"]) \
            .alignment = cell_align
        ws1.cell(row=row, column=5, value=f.get("photo") or "") \
            .alignment = cell_align

        if f["condition"] >= 5:
            fill = cond5_fill
        elif f["condition"] == 4:
            fill = cond4_fill
        elif f["condition"] == 0:
            fill = cond0_fill
        else:
            fill = None
        for col in (2, 3, 4, 5):
            cc2 = ws1.cell(row=row, column=col)
            cc2.border = cell_border
            if fill:
                cc2.fill = fill
        row += 1

    _close_joint_merge(ws1, current_joint, joint_start_row, row - 1)

    if not findings_by_joint:
        # No findings — leave a blank "(no findings)" row
        ws1.merge_cells(start_row=row, end_row=row,
                        start_column=1, end_column=NCOLS)
        c = ws1.cell(row=row, column=1, value="(no findings)")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.font = Font(italic=True, color="94A3B8")

    _set_widths(ws1, [12, 26, 8, 60, 28])

    # ===========================================================
    # Sheet 2: Joints (per-joint roll-up)
    # ===========================================================
    # Plain-English status labels — the internal keys ("generated",
    # "not_started", …) mean nothing to a reader, so translate them.
    report_status = {
        "uploaded":    "Uploaded to Merit",
        "generated":   "Sheets generated",
        "extracted":   "Extracted — review pending",
        "ready":       "Ready to extract",
        "incomplete":  "Awaiting more photos",
        "not_started": "No photos yet",
    }
    status_fills = {
        "uploaded":   PatternFill("solid", fgColor="DCFCE7"),
        "generated":  PatternFill("solid", fgColor="DBEAFE"),
        "extracted":  PatternFill("solid", fgColor="CFFAFE"),
        "ready":      PatternFill("solid", fgColor="FFEDD5"),
        "incomplete": PatternFill("solid", fgColor="FEF3C7"),
        "not_started": PatternFill("solid", fgColor="F1F5F9"),
    }
    status_fonts = {
        "uploaded":   Font(name="Calibri", size=10, color="166534", bold=True),
        "generated":  Font(name="Calibri", size=10, color="1E40AF", bold=True),
        "extracted":  Font(name="Calibri", size=10, color="155E75", bold=True),
        "ready":      Font(name="Calibri", size=10, color="9A3412", bold=True),
        "incomplete": Font(name="Calibri", size=10, color="92400E", bold=True),
        "not_started": Font(name="Calibri", size=10, color="64748B"),
    }
    green_fill = PatternFill("solid", fgColor="DCFCE7")
    amber_fill = PatternFill("solid", fgColor="FEF3C7")
    grey_fill  = PatternFill("solid", fgColor="F8FAFC")
    green_font = Font(name="Calibri", size=10, color="166534", bold=True)
    amber_font = Font(name="Calibri", size=10, color="92400E")
    grey_font  = Font(name="Calibri", size=10, color="94A3B8")

    PIN_SIDE = ("PIN", "RH PIN")
    BOX_SIDE = ("BOX", "RH BOX")

    def _side_cell(present_set, side_types, who):
        """(text, fill, font) for a side: Complete / N of 2 / Not received,
        suffixed with the inspector(s) who did that side."""
        have = sum(1 for t in side_types if t in present_set)
        suffix = (" · " + ", ".join(who)) if who else ""
        if have == len(side_types):
            return "Complete" + suffix, green_fill, green_font
        if have == 0:
            return "Not received", grey_fill, grey_font
        return f"{have} of {len(side_types)}" + suffix, amber_fill, amber_font

    ws2 = wb.create_sheet("Joints")
    JCOLS = 9

    # Title band
    ws2.merge_cells(start_row=1, end_row=1, start_column=1, end_column=JCOLS)
    tc = ws2.cell(row=1, column=1, value="Joints — Daily Status")
    tc.font = title_font
    tc.alignment = Alignment(horizontal="left", vertical="center")
    ws2.row_dimensions[1].height = 26
    ws2.merge_cells(start_row=2, end_row=2, start_column=1, end_column=JCOLS)
    sc = ws2.cell(row=2, column=1,
                  value=ts.strftime("%A, %B %d, %Y · %H:%M"))
    sc.font = Font(name="Calibri", size=10, color="64748B", italic=True)
    sc.alignment = Alignment(horizontal="left", vertical="center")

    HROW = 4
    j_headers = ["Joint", "Serial number", "Photos received",
                 "Pin side", "Box side", "Status",
                 "Worst condition", "Sheets", "Uploaded"]
    head_center = Alignment(horizontal="center", vertical="center",
                            wrap_text=True)
    for col_idx, h in enumerate(j_headers, 1):
        c = ws2.cell(row=HROW, column=col_idx, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = head_center
        c.border = cell_border
    ws2.row_dimensions[HROW].height = 28

    for i, j in enumerate(joint_rows):
        r = HROW + 1 + i
        pset = {t.upper() for t in j.get("present_types", [])}
        pin_txt, pin_fill, pin_font = _side_cell(pset, PIN_SIDE,
                                                 j.get("pin_by", []))
        box_txt, box_fill, box_font = _side_cell(pset, BOX_SIDE,
                                                 j.get("box_by", []))
        skey = j["status"]
        worst = j["worst"]
        uploaded = skey == "uploaded"

        cells = [
            (1, j["joint"],            center_align, None,       None),
            (2, j["serial"],           cell_align,   None,       None),
            (3, j["photos_received"],  center_align, None,       None),
            (4, pin_txt,               cell_align,   pin_fill,   pin_font),
            (5, box_txt,               cell_align,   box_fill,   box_font),
            (6, report_status.get(skey, skey), cell_align,
                status_fills.get(skey), status_fonts.get(skey)),
            (7, worst if worst else "", center_align, None,      None),
            (8, j["sheets"],           center_align, None,       None),
            (9, "Yes" if uploaded else "—", center_align,
                 green_fill if uploaded else None,
                 green_font if uploaded else grey_font),
        ]
        for col_idx, val, align, fill, font in cells:
            c = ws2.cell(row=r, column=col_idx, value=val)
            c.border = cell_border
            c.alignment = align
            if fill:
                c.fill = fill
            if font:
                c.font = font
        # Worst-condition emphasis (4 = amber, 5+ = red).
        if isinstance(worst, int) and worst >= 5:
            wc = ws2.cell(row=r, column=7)
            wc.fill = cond5_fill
            wc.font = Font(name="Calibri", size=10, color="991B1B",
                           bold=True)
        elif worst == 4:
            wc = ws2.cell(row=r, column=7)
            wc.fill = cond4_fill
            wc.font = Font(name="Calibri", size=10, color="9A3412",
                           bold=True)

    last_row = HROW + len(joint_rows)
    if joint_rows:
        ws2.freeze_panes = f"A{HROW + 1}"
        ws2.auto_filter.ref = \
            f"A{HROW}:{get_column_letter(JCOLS)}{last_row}"
    else:
        ws2.merge_cells(start_row=HROW + 1, end_row=HROW + 1,
                        start_column=1, end_column=JCOLS)
        nc = ws2.cell(row=HROW + 1, column=1, value="(no joints yet)")
        nc.alignment = Alignment(horizontal="center", vertical="center")
        nc.font = Font(italic=True, color="94A3B8")

    # Legend note under the table.
    legend_row = last_row + 2
    ws2.merge_cells(start_row=legend_row, end_row=legend_row,
                    start_column=1, end_column=JCOLS)
    lc = ws2.cell(
        row=legend_row, column=1,
        value=("Pin side = PIN + RH PIN · Box side = BOX + RH BOX.  "
               "“Complete” means both photos of that side are in; the "
               "name after “·” is the inspector who signed that side.  "
               "Photos received counts source images that have arrived, "
               "whether or not they’ve been extracted."))
    lc.font = Font(name="Calibri", size=9, color="64748B", italic=True)
    lc.alignment = Alignment(horizontal="left", vertical="center",
                             wrap_text=True)

    _set_widths(ws2, [10, 20, 15, 22, 22, 26, 14, 8, 10])

    wb.save(str(report_path))
    logger.info("Wrote Excel daily report → %s", report_path)
    return report_path