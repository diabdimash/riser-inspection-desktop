"""How a joint's status is shown on the dashboard and the review rail."""

# labels for the status_of() keys
STATUS_LABELS = {
    "not_started": "Not started",
    "incomplete": "Incomplete",
    "ready": "Ready",
    "extracted": "Extracted",
    "generated": "Sheets ready",
    "uploaded": "Uploaded",
}


# Dashboard and rail both use this so they always agree. A joint has a
# stage (the furthest step reached) plus qualifier chips on top: a side
# pending, photos to extract or review, a missing source file.

_PIN_SIDE = ("PIN", "RH PIN")
_BOX_SIDE = ("BOX", "RH BOX")

# status_of() key to stage. "incomplete" counts as ready: a 2-photo pin
# side is fine to extract.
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

# sort order for the dashboard Status column
STAGE_ORDER = {"none": 0, "ready": 1, "extracted": 2, "sheets": 3,
               "uploaded": 4}

# sheets a joint needs before upload
_REQUIRED_SHEETS = ("BOX", "PIN", "MAIN_TUBE")


def ready_to_upload(detail: dict) -> bool:
    """All four photo types extracted, all three sheets made, not uploaded yet.

    detail is a state.detail_of() record. Dashboard, upload tab and the
    daily export all use this, so keep it the only definition.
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


# Each side goes through the same stages as the joint. MAIN_TUBE comes
# from both RH photos, so it counts for both sides.
_SIDE_PHOTOS = {"box": ("BOX", "RH BOX"), "pin": ("PIN", "RH PIN")}
_SIDE_SHEETS = {"box": ("BOX", "MAIN_TUBE"), "pin": ("PIN", "MAIN_TUBE")}


def side_stages(detail: dict) -> dict:
    """{"box": stage, "pin": stage} for the dashboard B/P badges.

    We only know a photo's side after extraction, so before that both
    sides just show ready if there are any photos.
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
            return "ready" if any(t in present for t in types) else "none"
        # not extracted yet, so we can't tell sides apart
        return "ready" if photo_count > 0 else "none"

    return {"box": _one("box"), "pin": _one("pin")}


def joint_status_view(status: str, detail: dict) -> dict:
    """Stage, label, qualifier chips and summary for one joint.

    status comes from state.status_of(), detail from state.detail_of().
    Qualifiers are {text, kind} with kind pending, extract, review or warn.
    """
    detail = detail or {}
    stage = _STAGE_OF.get(status, "none")
    present = {str(t).upper() for t in (detail.get("present_types") or [])}
    pin = all(t in present for t in _PIN_SIDE)
    box = all(t in present for t in _BOX_SIDE)

    quals = []
    # Sides are only known after extraction. Uploaded joints are always complete.
    if stage in ("extracted", "sheets") and present and not (pin and box):
        if pin and not box:
            quals.append({"text": "Box side pending", "kind": "pending"})
        elif box and not pin:
            quals.append({"text": "Pin side pending", "kind": "pending"})
        else:
            quals.append({"text": "Sides incomplete", "kind": "pending"})

    # say why a joint with some sheets isn't ready to upload yet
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