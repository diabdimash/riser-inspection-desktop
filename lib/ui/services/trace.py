



"""Per-joint trace log, written as markdown (technical/) and HTML (spreadsheets/).

Both have the same content. The HTML is for inspectors and opens in any
browser; the markdown is for us to grep and diff.
"""

import html as _html
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ...domain import Extraction, FillResult
from ...models import get_spec
from ...notation import describe_finding, resolve_component

logger = logging.getLogger(__name__)


class PhotoResult:
    """Trace data for one photo."""
    __slots__ = (
        "filename", "photo_type", "rotation_degrees",
        "extraction", "fill_result", "warnings",
    )

    def __init__(self, filename: str):
        self.filename = filename
        self.photo_type: Optional[str] = None
        self.rotation_degrees: int = 0
        self.extraction: Optional[Extraction] = None
        self.fill_result: Optional[FillResult] = None
        self.warnings: List[str] = []


class JointResult:
    """Trace data for one joint (4 photos, 3 sheets)."""
    __slots__ = (
        "short_number", "serial_number", "riser_model",
        "photos", "output_files", "trace_file",
        "worst_condition", "total_warnings", "errors",
        "processed_at",
    )

    def __init__(self, short_number: str):
        self.short_number = short_number
        self.serial_number: Optional[str] = None
        self.riser_model: str = ""
        self.photos: List[PhotoResult] = []
        self.output_files: List[Path] = []
        self.trace_file: Optional[Path] = None
        self.worst_condition: int = 0
        self.total_warnings: int = 0
        self.errors: List[str] = []
        self.processed_at: Optional[datetime] = None


# --- Rows shared by both writers ---

def _aggregate_inspectors(photos) -> list:
    """Inspected-by list for the joint, one entry per signature, in photo order.

    Initials not in the inspector registry are kept and marked (unknown).
    Empty if nobody signed.
    """
    from ... import inspectors as _insp_reg
    seen = {}
    for pr in photos:
        ex = getattr(pr, "extraction", None)
        sig = getattr(ex, "signature", None) if ex else None
        if not sig or sig in seen:
            continue
        ent = _insp_reg.lookup(sig)
        seen[sig] = f"{sig} — {ent.name}" if ent else f"{sig} (unknown)"
    return list(seen.values())


def _collect_rows(result, extractions_by_type):
    """Rows both renderers use.

    Returns {"photos": [...], "findings_by_type": {type: {rows, extraction_warnings}}}.
    """
    spec = get_spec(result.riser_model)

    photos = []
    for i, pr in enumerate(result.photos, 1):
        ptype = pr.photo_type or "UNKNOWN"
        rot = f"{pr.rotation_degrees}°" if pr.rotation_degrees else "none"
        warns = "; ".join(pr.warnings) if pr.warnings else ""
        # initials plus name if we know them
        sig = None
        if pr.extraction is not None:
            sig = getattr(pr.extraction, "signature", None)
        from ... import inspectors as _insp_reg
        if sig:
            _ent = _insp_reg.lookup(sig)
            sig_display = f"{sig} — {_ent.name}" if _ent else f"{sig} (unknown)"
        else:
            sig_display = "—"
        photos.append({
            "n": i,
            "file": pr.filename,
            "type": ptype,
            "rotation": rot,
            "signature": sig_display,
            "warnings": warns,
        })

    findings_by_type = {}
    for ptype in ("BOX", "PIN", "RH BOX", "RH PIN"):
        if ptype not in extractions_by_type:
            continue
        pr, ex = extractions_by_type[ptype]
        rows = []
        for f in ex.findings:
            comp = resolve_component(f.component, spec)
            comp_name = (spec.components if spec else {}).get(comp, comp)
            cond = f.condition if f.condition is not None else "?"
            raw = f.raw_text or ""
            notes = describe_finding(f, spec=spec).replace("\n", " / ")
            warns = "; ".join(f.warnings) if f.warnings else ""
            rows.append({
                "component": comp_name,
                "condition": cond,
                "raw": raw,
                "notes": notes,
                "warnings": warns,
            })
        findings_by_type[ptype] = {
            "rows": rows,
            "extraction_warnings": list(ex.warnings) if ex.warnings else [],
        }

    return {"photos": photos, "findings_by_type": findings_by_type}


# --- Markdown ---

def _render_markdown(result, rows, fill_warnings, sheets_written):
    """Trace as markdown text."""
    lines = []
    ts = (result.processed_at.strftime("%Y-%m-%d %H:%M:%S")
          if result.processed_at else "?")

    lines.append(f"# Inspection Trace: Joint {result.short_number}")
    lines.append(f"Serial: {result.serial_number or 'NOT FOUND'}")
    lines.append(f"Model: {result.riser_model}")
    # skip the line if nobody signed
    insps = _aggregate_inspectors(result.photos)
    if insps:
        lines.append(f"Inspected by: {', '.join(insps)}")
    lines.append(f"Processed: {ts}")
    lines.append("")

    if result.errors:
        lines.append("## ERRORS")
        for err in result.errors:
            lines.append(f"- {err}")
        lines.append("")

    lines.append("## Photos")
    lines.append("| # | File | Detected type | Rotation | Inspector | Warnings |")
    lines.append("|---|------|--------------|----------|-----------|----------|")
    for p in rows["photos"]:
        lines.append(
            f"| {p['n']} | {p['file']} | {p['type']} | "
            f"{p['rotation']} | {p['signature']} | {p['warnings']} |"
        )
    lines.append("")

    for ptype in ("BOX", "PIN", "RH BOX", "RH PIN"):
        if ptype not in rows["findings_by_type"]:
            continue
        section = rows["findings_by_type"][ptype]
        lines.append(f"## {ptype} Findings")
        if not section["rows"]:
            lines.append("_No findings extracted._")
            lines.append("")
            continue

        lines.append("| Component | Condition | Raw marking | Sheet notes | Warnings |")
        lines.append("|-----------|-----------|-------------|-------------|----------|")
        for r in section["rows"]:
            lines.append(
                f"| {r['component']} | {r['condition']} | {r['raw']} | "
                f"{r['notes']} | {r['warnings']} |"
            )

        if section["extraction_warnings"]:
            lines.append("")
            lines.append(
                f"**Extraction warnings:** "
                f"{'; '.join(section['extraction_warnings'])}"
            )
        lines.append("")

    if fill_warnings:
        lines.append("## Fill Warnings")
        for w in fill_warnings:
            lines.append(f"- {w}")
        lines.append("")

    lines.append("## Output Files")
    if sheets_written:
        for sheet_type, path, cell_count in sheets_written:
            lines.append(f"- {path.name} ({cell_count} cells written)")
    else:
        lines.append("_No sheets generated._")
    lines.append("")

    return "\n".join(lines)


# --- HTML ---

# Inline CSS so the file opens straight from Drive with nothing else needed.
# Condition colours: green 1-2, amber 3, red 4-5.
_HTML_CSS = """\
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
               'Helvetica Neue', Arial, sans-serif;
  font-size: 14px;
  line-height: 1.5;
  color: #1f2937;
  background: #f9fafb;
  margin: 0;
  padding: 24px;
}
.wrap { max-width: 1100px; margin: 0 auto;
  background: #fff; padding: 28px 36px; border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06); }
h1 { font-size: 22px; margin: 0 0 4px; color: #111827; }
h2 { font-size: 16px; margin: 28px 0 10px;
     padding-bottom: 6px; border-bottom: 1px solid #e5e7eb;
     color: #111827; }
.meta { color: #6b7280; font-size: 13px; margin-bottom: 4px; }
.meta b { color: #374151; font-weight: 600; }
table { width: 100%; border-collapse: collapse; margin: 6px 0 0;
        font-size: 13px; }
th, td { padding: 8px 10px; text-align: left;
         border-bottom: 1px solid #e5e7eb; vertical-align: top; }
th { background: #f3f4f6; font-weight: 600;
     color: #374151; font-size: 12px; text-transform: uppercase;
     letter-spacing: .02em; }
tr:last-child td { border-bottom: 0; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas,
                    monospace; font-size: 12px; }
.cond { display: inline-block; min-width: 22px; padding: 1px 7px;
        border-radius: 10px; font-weight: 600; text-align: center;
        font-size: 12px; }
.cond-1, .cond-2 { background: #d1fae5; color: #065f46; }
.cond-3            { background: #fef3c7; color: #92400e; }
.cond-4, .cond-5 { background: #fee2e2; color: #991b1b; }
.cond-na          { background: #e5e7eb; color: #4b5563; }
.error-box { background: #fef2f2; border: 1px solid #fecaca;
             border-radius: 4px; padding: 10px 14px; margin: 8px 0; }
.error-box li { color: #991b1b; }
.warn-cell { color: #92400e; }
ul { margin: 6px 0; padding-left: 22px; }
li { margin: 2px 0; }
.empty { color: #9ca3af; font-style: italic; }
.notes-cell { color: #4b5563; }
"""


def _cond_class(condition):
    """CSS class for a condition cell."""
    try:
        c = int(condition)
    except (ValueError, TypeError):
        return "cond-na"
    return f"cond-{max(1, min(5, c))}"


def _esc(s):
    """HTML-escape a value; None gives an empty string."""
    if s is None:
        return ""
    return _html.escape(str(s))


def _render_html(result, rows, fill_warnings, sheets_written):
    """Trace as a standalone HTML page."""
    ts = (result.processed_at.strftime("%Y-%m-%d %H:%M:%S")
          if result.processed_at else "?")
    short = _esc(result.short_number)

    out = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en">')
    out.append("<head>")
    out.append('<meta charset="utf-8">')
    out.append(f"<title>Inspection Trace — Joint {short}</title>")
    out.append(f"<style>{_HTML_CSS}</style>")
    out.append("</head><body><div class='wrap'>")

    out.append(f"<h1>Inspection Trace — Joint {short}</h1>")
    out.append(
        f"<div class='meta'><b>Serial:</b> "
        f"{_esc(result.serial_number or 'NOT FOUND')}</div>"
    )
    out.append(
        f"<div class='meta'><b>Model:</b> {_esc(result.riser_model)}</div>"
    )
    insps = _aggregate_inspectors(result.photos)
    if insps:
        out.append(
            f"<div class='meta'><b>Inspected by:</b> "
            f"{_esc(', '.join(insps))}</div>"
        )
    out.append(f"<div class='meta'><b>Processed:</b> {_esc(ts)}</div>")

    if result.errors:
        out.append("<h2>Errors</h2>")
        out.append("<div class='error-box'><ul>")
        for err in result.errors:
            out.append(f"<li>{_esc(err)}</li>")
        out.append("</ul></div>")

    out.append("<h2>Photos</h2>")
    out.append("<table>")
    out.append("<thead><tr>"
               "<th>#</th><th>File</th><th>Detected type</th>"
               "<th>Rotation</th><th>Inspector</th><th>Warnings</th>"
               "</tr></thead><tbody>")
    for p in rows["photos"]:
        out.append(
            f"<tr><td>{p['n']}</td>"
            f"<td class='mono'>{_esc(p['file'])}</td>"
            f"<td>{_esc(p['type'])}</td>"
            f"<td>{_esc(p['rotation'])}</td>"
            f"<td>{_esc(p['signature'])}</td>"
            f"<td class='warn-cell'>{_esc(p['warnings'])}</td></tr>"
        )
    out.append("</tbody></table>")

    for ptype in ("BOX", "PIN", "RH BOX", "RH PIN"):
        if ptype not in rows["findings_by_type"]:
            continue
        section = rows["findings_by_type"][ptype]
        out.append(f"<h2>{_esc(ptype)} Findings</h2>")
        if not section["rows"]:
            out.append("<p class='empty'>No findings extracted.</p>")
            continue
        out.append("<table>")
        out.append("<thead><tr>"
                   "<th>Component</th><th>Condition</th>"
                   "<th>Raw marking</th><th>Sheet notes</th>"
                   "<th>Warnings</th></tr></thead><tbody>")
        for r in section["rows"]:
            cond_cls = _cond_class(r["condition"])
            out.append(
                f"<tr>"
                f"<td>{_esc(r['component'])}</td>"
                f"<td><span class='cond {cond_cls}'>"
                f"{_esc(r['condition'])}</span></td>"
                f"<td class='mono'>{_esc(r['raw'])}</td>"
                f"<td class='notes-cell'>{_esc(r['notes'])}</td>"
                f"<td class='warn-cell'>{_esc(r['warnings'])}</td>"
                f"</tr>"
            )
        out.append("</tbody></table>")

        if section["extraction_warnings"]:
            out.append("<p><b>Extraction warnings:</b> ")
            out.append(_esc("; ".join(section["extraction_warnings"])))
            out.append("</p>")

    if fill_warnings:
        out.append("<h2>Fill Warnings</h2><ul>")
        for w in fill_warnings:
            out.append(f"<li class='warn-cell'>{_esc(w)}</li>")
        out.append("</ul>")

    out.append("<h2>Output Files</h2>")
    if sheets_written:
        out.append("<ul>")
        for _sheet_type, path, cell_count in sheets_written:
            out.append(
                f"<li class='mono'>{_esc(path.name)} "
                f"<span style='color:#6b7280;'>"
                f"({cell_count} cells written)</span></li>"
            )
        out.append("</ul>")
    else:
        out.append("<p class='empty'>No sheets generated.</p>")

    out.append("</div></body></html>")
    return "\n".join(out)


def write_trace(
    result: JointResult,
    *,
    md_output_path: Path,
    html_output_path: Path,
    extractions_by_type: dict,
    box_fill=None, pin_fill=None, mt_fill=None,
    sheets_written: list = None,
) -> Path:
    """Write the markdown and HTML trace files and return the markdown path.

    Keyword-only so the two paths can't get swapped by accident. Names use
    the joint's riser model spec.
    """
    sheets_written = sheets_written or []

    rows = _collect_rows(result, extractions_by_type)

    fill_warnings = []
    for fill_label, fill_obj in [
        ("BOX", box_fill), ("PIN", pin_fill), ("MAIN TUBE", mt_fill),
    ]:
        if fill_obj and fill_obj.warnings:
            for w in fill_obj.warnings:
                fill_warnings.append(f"{fill_label}: {w}")

    md_text = _render_markdown(result, rows, fill_warnings, sheets_written)
    html_text = _render_html(result, rows, fill_warnings, sheets_written)

    md_output_path.write_text(md_text, encoding="utf-8")
    html_output_path.write_text(html_text, encoding="utf-8")

    return md_output_path