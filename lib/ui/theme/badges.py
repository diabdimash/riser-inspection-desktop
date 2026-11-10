"""Small HTML builders for badges, pills and dots."""

from .status import STATUS_LABELS


def cond_badge(value) -> str:
    """Condition badge (`.cond.cN`).

    Takes 0..5, or None / empty / a dash (shown as c0). Ints outside 0..5
    are clamped; anything else goes in a c0 badge as raw text.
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
    """Joint status pill (`.pill.s-<status>`)."""
    label = STATUS_LABELS.get(status, status or "—")
    safe = (status or "not_started").replace(" ", "_").lower()
    return f'<span class="pill s-{safe}"><span class="dot"></span>{label}</span>'


def status_dot(status: str, title: str = "") -> str:
    """Small status dot for the rail. `title` is the hover tooltip."""
    safe = (status or "not_started").replace(" ", "_").lower()
    t = f' title="{title}"' if title else ""
    return f'<span class="st-dot s-{safe}"{t}></span>'


# Dashboard pill and rail dot both take a joint_status_view dict, so they agree.

def stage_pill(view: dict) -> str:
    """Stage pill. A joint ready to upload gets its own green style."""
    stage = "ready_upload" if view.get("ready_to_upload") else view.get("stage", "none")
    return (f'<span class="pill stage-{stage}"><span class="dot"></span>'
            f'{view.get("stage_label", "—")}</span>')


def qualifier_chips(view: dict) -> str:
    """Qualifier chips for a view, or ''."""
    out = []
    for q in view.get("qualifiers", []):
        out.append(f'<span class="qual q-{q["kind"]}">{q["text"]}</span>')
    return "".join(out)


def stage_dot(view: dict) -> str:
    """Rail stage dot, with the status summary as its tooltip."""
    stage = "ready_upload" if view.get("ready_to_upload") else view.get("stage", "none")
    title = view.get("summary", "")
    t = f' title="{title}"' if title else ""
    return f'<span class="st-dot stage-{stage}"{t}></span>'


# most actionable first
_QUAL_PRIORITY = {"warn": 0, "extract": 1, "review": 2, "pending": 3}


def attention_cell(view: dict) -> str:
    """Dashboard Attention cell: every qualifier chip, or a dash if none."""
    quals = view.get("qualifiers", [])
    if not quals:
        return '<span class="att-none">—</span>'
    ordered = sorted(quals, key=lambda q: _QUAL_PRIORITY.get(q["kind"], 9))
    return "".join(
        f'<span class="qual q-{q["kind"]}">{q["text"]}</span>' for q in ordered
    )


# B and P badges on the dashboard, coloured by each side's stage like the pills.
_SIDE_STAGE_HINT = {
    "none":      "no photos yet",
    "ready":     "photos in — not extracted",
    "extracted": "extracted — sheet pending",
    "sheets":    "sheet ready",
    "uploaded":  "uploaded",
}


def side_badges(view: dict) -> str:
    """Box/Pin badges from view["sides"]."""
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


# The B/P badges already show side and sheet progress, so Attention only
# shows warnings and work waiting (extract / review).
_ACTIVITY_KINDS = ("warn", "extract", "review")
_ACTIVITY_ORDER = {"warn": 0, "extract": 1, "review": 2}


def activity_chips(view: dict) -> str:
    """Warning and to-do chips for the Attention cell, or a dash if none."""
    quals = [q for q in view.get("qualifiers", [])
             if q["kind"] in _ACTIVITY_KINDS]
    if not quals:
        return '<span class="att-none">—</span>'
    quals.sort(key=lambda q: _ACTIVITY_ORDER.get(q["kind"], 9))
    return "".join(
        f'<span class="qual q-{q["kind"]}">{q["text"]}</span>' for q in quals
    )