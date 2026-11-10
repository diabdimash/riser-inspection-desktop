"""Status labels for joints.

The dict keys mirror the status strings produced by ``state.status_of(short)``;
the values are the human labels rendered in pills, the rail, and the stepper.
"""

STATUS_LABELS = {
    "not_started": "Not started",
    "incomplete": "Incomplete",
    "ready": "Ready",
    "extracted": "Extracted",
    "generated": "Sheets ready",
    "uploaded": "Uploaded",
}


# ── Unified joint status model ──────────────────────────────────────
#
# One source of truth for how a joint's state is shown on BOTH the
# dashboard and the review rail, so the two can never drift apart.
#
# Two independent axes:
#   * STAGE — how far through the pipeline (No photos → Ready to extract
#     → Extracted → Sheets ready → Uploaded). Always the furthest point
#     reached with whatever data exists.
#   * QUALIFIERS — small chips layered on top: what's missing (a side
#     pending), or what's new (photos to extract / to review), or a
#     warning (source file vanished). Never replace the stage.

_PIN_SIDE = ("PIN", "RH PIN")
_BOX_SIDE = ("BOX", "RH BOX")

# raw status_of() key → stage key. "ready" and "incomplete" both fold
# into "ready" — the old 4-photo threshold is meaningless for partial
# joints (a 2-photo pin side is legitimately ready to extract).
_STAGE_OF = {
    "uploaded": "uploaded",
    "generated": "sheets",
    "extracted": "extracted",
    "ready": "ready",
    "incomplete": "ready",
    "not_started": "none",
}

STAGE_LABEL = {
    "none": "Empty",
    "ready": "Ready",
    "extracted": "Extracted",
    "sheets": "Sheets",
    "uploaded": "Uploaded",
}

# Sort/precedence order for the dashboard Status column.
STAGE_ORDER = {"none": 0, "ready": 1, "extracted": 2, "sheets": 3,
               "uploaded": 4}

# The three deliverable sheets a joint needs before upload.
_REQUIRED_SHEETS = ("BOX", "PIN", "MAIN_TUBE")


def ready_to_upload(detail: dict) -> bool:
    """The single, shared definition of "ready to upload".

    True only when a joint is fully ready for Merit: all four photo
    types extracted (pin + box sides), all three sheets generated
    (BOX, PIN, MAIN_TUBE), and not already uploaded. The dashboard
    count/pill, the upload tab, and the daily-status export all call
    this so they can never drift apart.

    ``detail`` is the cached ``state.detail_of(short)`` record; it must
    carry ``present_types`` and ``sheets`` (both populated by
    ``scan_joint_detail``). Pure — no I/O.
    """
    detail = detail or {}
    if detail.get("uploaded"):
        return False
    present = {str(t).upper() for t in (detail.get("present_types") or [])}
    all_photos = (all(t in present for t in _PIN_SIDE)
                  and all(t in present for t in _BOX_SIDE))
    sheets = {str(s).upper() for s in (detail.get("sheets") or [])}
    all_sheets = all(s in sheets for s in _REQUIRED_SHEETS)
    return all_photos and all_sheets


# Per-side pipeline. Each side (Box / Pin) runs the SAME pipeline as the
# whole joint (none -> ready -> extracted -> sheets -> uploaded), judged
# from that side's own photos and sheets. MAIN_TUBE is built from both RH
# photos, so it counts toward BOTH sides reaching the "sheets" stage.
_SIDE_PHOTOS = {"box": ("BOX", "RH BOX"), "pin": ("PIN", "RH PIN")}
_SIDE_SHEETS = {"box": ("BOX", "MAIN_TUBE"), "pin": ("PIN", "MAIN_TUBE")}


def side_stages(detail: dict) -> dict:
    """Per-side stage for the dashboard B/P badges.

    Returns ``{"box": stage, "pin": stage}`` using the same vocabulary as
    the joint stage (none / ready / extracted / sheets / uploaded), so the
    badges can reuse the status palette.

    * MAIN_TUBE counts toward both sides' "sheets" stage.
    * A photo's side is only known once vision assigns its type, so before
      extraction both sides report the joint's coarse state (``ready`` when
      any photos are on disk) instead of a false per-side guess.
    """
    uploaded = bool(detail.get("uploaded"))
    extracted = bool(detail.get("extracted"))
    present = {str(t).upper() for t in (detail.get("present_types") or [])}
    sheets = {str(s).upper() for s in (detail.get("sheets") or [])}
    photo_count = int(detail.get("photo_count") or 0)

    def _one(side: str) -> str:
        if uploaded:
            return "uploaded"
        if all(s in sheets for s in _SIDE_SHEETS[side]):
            return "sheets"
        types = _SIDE_PHOTOS[side]
        if extracted:
            if all(t in present for t in types):
                return "extracted"
            # some, but not all, of this side's photos extracted
            return "ready" if any(t in present for t in types) else "none"
        # pre-extraction: sides not yet attributable
        return "ready" if photo_count > 0 else "none"

    return {"box": _one("box"), "pin": _one("pin")}


def joint_status_view(status: str, detail: dict) -> dict:
    """Compute the unified status view for one joint.

    ``status`` is the raw ``state.status_of(short)`` key; ``detail`` is
    the cached ``state.detail_of(short)`` record. Pure — no I/O, no
    AppState — so it's trivially testable and identical wherever it's
    used.

    Returns a dict with: ``stage`` (key), ``stage_label``,
    ``stage_order``, ``qualifiers`` (list of ``{text, kind}`` where kind
    is pending|extract|review|warn), ``needs_attention`` (bool), and
    ``summary`` (one-line label+chips, for rail tooltips).
    """
    detail = detail or {}
    stage = _STAGE_OF.get(status, "none")
    present = {str(t).upper() for t in (detail.get("present_types") or [])}
    pin = all(t in present for t in _PIN_SIDE)
    box = all(t in present for t in _BOX_SIDE)

    quals = []
    # Completeness — only meaningful once something is extracted (a
    # photo's side is known only after vision). Uploaded joints are
    # complete by definition (the upload gate blocks partials).
    if stage in ("extracted", "sheets") and present and not (pin and box):
        if pin and not box:
            quals.append({"text": "Box side pending", "kind": "pending"})
        elif box and not pin:
            quals.append({"text": "Pin side pending", "kind": "pending"})
        else:
            quals.append({"text": "Sides incomplete", "kind": "pending"})

    # Sheet completeness — once sheets exist, surface when not all three
    # (BOX/PIN/MAIN_TUBE) are present so a generated-but-partial joint
    # explains why it isn't "Ready to upload" yet.
    n_sheets = len([s for s in (detail.get("sheets") or [])])
    if stage == "sheets" and n_sheets < 3:
        quals.append(
            {"text": f"Sheets incomplete ({n_sheets}/3)", "kind": "pending"}
        )

    n_extract = int(detail.get("new_photos") or 0)
    if n_extract:
        quals.append({"text": f"{n_extract} to extract", "kind": "extract"})

    n_review = int(detail.get("review_new") or 0)
    if n_review:
        quals.append({"text": f"{n_review} to review", "kind": "review"})

    if int(detail.get("missing_sources") or 0):
        quals.append({"text": "source missing", "kind": "warn"})

    rtu = ready_to_upload(detail)
    label = STAGE_LABEL[stage]
    # When a joint clears the full bar, say so plainly in the pill
    # instead of the generic "Sheets".
    if rtu:
        label = "Ready to upload"
    summary = label + ("".join(" · " + q["text"] for q in quals))
    return {
        "stage": stage,
        "stage_label": label,
        "stage_order": STAGE_ORDER[stage],
        "qualifiers": quals,
        "sides": side_stages(detail),
        "ready_to_upload": rtu,
        "needs_attention": bool(quals),
        "summary": summary,
    }