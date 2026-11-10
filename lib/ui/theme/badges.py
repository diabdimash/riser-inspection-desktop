"""Visual primitives — small HTML builders for badges and dots.

These are the "atoms" of the design system: simple, stateless functions
that return HTML strings. They depend only on CSS classes defined under
``theme/css``. Used everywhere in the app — keep them here so views and
widgets share one canonical visual language.
"""

from .status import STATUS_LABELS


def cond_badge(value) -> str:
    """Render a ``.cond.cN`` condition badge.

    ``value`` accepts int 0..5, or None / empty / ``"—"`` (rendered as c0).
    Out-of-range ints clamp to [0, 5]. Anything else is wrapped in a c0
    badge with the raw text shown.
    """
    if value is None or value == "" or value == "—":
        return '<span class="cond c0">—</span>'
    try:
        n = int(value)
    except Exception:
        return f'<span class="cond c0">{value}</span>'
    n = max(0, min(5, n))
    return f'<span class="cond c{n}">{n if n else "—"}</span>'


def status_pill(status: str) -> str:
    """Render a ``.pill.s-<status>`` joint-status pill."""
    label = STATUS_LABELS.get(status, status or "—")
    safe = (status or "not_started").replace(" ", "_").lower()
    return f'<span class="pill s-{safe}"><span class="dot"></span>{label}</span>'


def status_dot(status: str, title: str = "") -> str:
    """Render a small ``.st-dot.s-<status>`` colored dot — used in the rail.

    ``title`` populates the HTML title attr for hover tooltips.
    """
    safe = (status or "not_started").replace(" ", "_").lower()
    t = f' title="{title}"' if title else ""
    return f'<span class="st-dot s-{safe}"{t}></span>'


# ── Unified status rendering (dashboard pill + rail dot) ────────────
# Both read a view dict from status.joint_status_view, so the dashboard
# and rail always agree.

def stage_pill(view: dict) -> str:
    """Render the stage pill: ``.pill.stage-<stage>`` with the label.
    A fully-ready joint gets the dedicated ``stage-ready_upload`` class
    so "Ready to upload" reads green and distinct from plain "Sheets".
    """
    stage = "ready_upload" if view.get("ready_to_upload") else view.get("stage", "none")
    return (f'<span class="pill stage-{stage}"><span class="dot"></span>'
            f'{view.get("stage_label", "—")}</span>')


def qualifier_chips(view: dict) -> str:
    """Render the qualifier chips (``.qual.q-<kind>``) for a view, or ''."""
    out = []
    for q in view.get("qualifiers", []):
        out.append(f'<span class="qual q-{q["kind"]}">{q["text"]}</span>')
    return "".join(out)


def stage_dot(view: dict) -> str:
    """Render the rail's stage dot, titled with the full status summary."""
    stage = "ready_upload" if view.get("ready_to_upload") else view.get("stage", "none")
    title = view.get("summary", "")
    t = f' title="{title}"' if title else ""
    return f'<span class="st-dot stage-{stage}"{t}></span>'


# Priority for the dashboard's single Attention badge — most actionable
# first. A joint may carry several qualifiers; the cell shows the top one
# (plus a "+N" hint) and the full list in the tooltip, so the Status
# column stays a single clean word instead of a row of pills.
_QUAL_PRIORITY = {"warn": 0, "extract": 1, "review": 2, "pending": 3}


def attention_cell(view: dict) -> str:
    """Render the dashboard Attention cell: a visible chip for every
    qualifier (most-actionable first), or a muted dash when nothing
    needs attention. Showing each chip inline means a glance tells the
    whole story — no opaque ``+N`` to hover over.
    """
    quals = view.get("qualifiers", [])
    if not quals:
        return '<span class="att-none">—</span>'
    ordered = sorted(quals, key=lambda q: _QUAL_PRIORITY.get(q["kind"], 9))
    return "".join(
        f'<span class="qual q-{q["kind"]}">{q["text"]}</span>' for q in ordered
    )


# ── Per-side pipeline badges (dashboard Status cell) ────────────────
# Two letter badges — B (Box) and P (Pin) — coloured by each side's stage
# using the SAME palette as the status pills. The colour tells the whole
# per-side story at a glance; the legend above the table decodes it.
_SIDE_STAGE_HINT = {
    "none":      "no photos yet",
    "ready":     "photos in — not extracted",
    "extracted": "extracted — sheet pending",
    "sheets":    "sheet ready",
    "uploaded":  "uploaded",
}


def side_badges(view: dict) -> str:
    """Render the Box/Pin per-side pipeline badges from ``view["sides"]``."""
    sides = view.get("sides") or {}
    cells = []
    for letter, key, name in (("B", "box", "Box"), ("P", "pin", "Pin")):
        stage = sides.get(key, "none")
        hint = _SIDE_STAGE_HINT.get(stage, stage)
        cells.append(
            f'<span class="side-badge stage-{stage}" '
            f'title="{name} side — {hint}">{letter}</span>'
        )
    return '<span class="side-badges">' + "".join(cells) + "</span>"


# The side/sheet pipeline qualifiers ("Box side pending", "Sheets
# incomplete") are now shown by the B/P badges, so the Attention cell
# carries only the orthogonal signals: work waiting (to extract / to
# review) and data warnings (source missing).
_ACTIVITY_KINDS = ("warn", "extract", "review")
_ACTIVITY_ORDER = {"warn": 0, "extract": 1, "review": 2}


def activity_chips(view: dict) -> str:
    """Render only the actionable / warning qualifier chips for the
    dashboard Attention cell (the side/sheet pipeline ones are covered by
    the B/P badges now). Muted dash when there's nothing pending."""
    quals = [q for q in view.get("qualifiers", [])
             if q["kind"] in _ACTIVITY_KINDS]
    if not quals:
        return '<span class="att-none">—</span>'
    quals.sort(key=lambda q: _ACTIVITY_ORDER.get(q["kind"], 9))
    return "".join(
        f'<span class="qual q-{q["kind"]}">{q["text"]}</span>' for q in quals
    )