"""Builds the saveInspection payload: Merit's getNewInspection template with our values filled in.

We keep the template's structure and nulls as Merit gave them. Zone names
get translated here only (FT-H Box uses A/B1/B2/C and A/B/C1/C2 in Merit).
We also check the riser type and inspection type first, so a riser tagged
with the wrong model in Merit fails before anything is sent.
"""

import copy
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

MERIT_DATE_TZ = timezone(timedelta(hours=-5))

def _today_midnight_epoch() -> int:
    """Today's midnight in Merit's timezone, in epoch seconds (not ms)."""
    now = datetime.now(MERIT_DATE_TZ)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(midnight.timestamp())

# our model -> Merit's riserType (merton.data.risers.RiserType in view_inspectionedit.js)
RISER_TYPE_FOR_MODEL = {
    "HMF": 0,   # FLANGE
    "FTH": 2,   # FT-H
}

# inspection kind -> Merit's InspectionTypes value (same JS file)
INSPECTION_TYPE_FOR_KIND = {
    "standard": 2,  # Annual
    "annual":   2,  # synonym
    "major":    1,
    "adhoc":    3,
    "ad_hoc":   3,  # synonym
}

# our component codes -> Merit subComponent keys
SIDE_COMPONENT_MAP = {
    "C":  "chokeLine",
    "K":  "killLine",
    "H1": "hydraulicLine1",
    "H2": "hydraulicLine2",
    "B":  "mudBoost",
    "MT": "mainTube",
    "RH": "ariserHardware",
}

MT_COMPONENT_MAP = {
    "RH": "ariserHardware",
    "BM": "buoyancy",
    "EC": "wall",
}

# our sub-field key -> path in the Merit subComponent. Pre-repair only,
# inspectors fill post-repair themselves after the work.
SUBFIELD_MAP = {
    "wall":     ("preRepair",),
    "sg_pit":   ("preRepairSurfaceFinish", "pitting"),
    "sg_scor":  ("preRepairSurfaceFinish", "scoring"),
    "isf_pit":  ("preRepairSurfaceFinish", "pitting"),
    "isf_scor": ("preRepairSurfaceFinish", "scoring"),
    "ltp_pit":  ("liftingToolProfile", "pitting"),
    "ltp_scor": ("liftingToolProfile", "scoring"),
}


class MeritPayloadError(ValueError):
    """Merit's template doesn't match what we expected (wrong riserType or inspection type)."""
    pass


def build_merit_payload(
    template: Dict,
    box_fill=None, pin_fill=None, mt_fill=None,
    box_config: Optional[Dict] = None,
    pin_config: Optional[Dict] = None,
    mt_config: Optional[Dict] = None,
    *,
    expected_model: str,
    expected_inspection_kind: str = "standard",
    inspection_date_epoch: Optional[int] = None,
) -> Dict:
    """Fill Merit's getNewInspection template with our values and return it.

    expected_model has no default because it's there to be checked against
    the template. Raises MeritPayloadError if the riser type or inspection
    type doesn't match.
    """
    if not expected_model:
        raise MeritPayloadError(
            "build_merit_payload requires an explicit 'expected_model' "
            "keyword argument; pass the project's riser_model."
        )
    payload = copy.deepcopy(template)

    # saveInspection only wants {"data": ...}, drop "success" and the rest
    for extra_key in list(payload.keys()):
        if extra_key != "data":
            del payload[extra_key]

    inspection = payload.get("data", {}).get("inspection")

    if not inspection:
        raise MeritPayloadError("Template has no data.inspection")

    # catch a riser tagged with the wrong model in Merit
    expected_riser_type = RISER_TYPE_FOR_MODEL.get(expected_model)
    if expected_riser_type is None:
        raise MeritPayloadError(
            f"Unsupported riser model {expected_model!r}. "
            f"Supported: {sorted(RISER_TYPE_FOR_MODEL)}"
        )

    actual_riser = inspection.get("riser") or {}
    actual_riser_type = actual_riser.get("riserType")
    if actual_riser_type != expected_riser_type:
        type_name_actual = _riser_type_name(actual_riser_type)
        raise MeritPayloadError(
            f"Merit riser has riserType={actual_riser_type} "
            f"({type_name_actual}) but project says {expected_model} "
            f"(riserType={expected_riser_type}). "
            f"Check the riser record in Merit before uploading."
        )

    # and that we got the inspection type we asked for
    expected_insp_type = INSPECTION_TYPE_FOR_KIND.get(expected_inspection_kind)
    if expected_insp_type is None:
        raise MeritPayloadError(
            f"Unsupported inspection kind {expected_inspection_kind!r}. "
            f"Supported: {sorted(set(INSPECTION_TYPE_FOR_KIND))}"
        )

    actual_type_raw = inspection.get("type")
    if isinstance(actual_type_raw, dict):
        actual_insp_type = actual_type_raw.get("id")
    else:
        actual_insp_type = actual_type_raw

    if actual_insp_type != expected_insp_type:
        raise MeritPayloadError(
            f"Merit template inspection type is {actual_insp_type} but "
            f"we asked for {expected_inspection_kind!r} "
            f"(type {expected_insp_type})."
        )

    # tweak the envelope the way Merit's own JS does before saving
    components = inspection.get("components")
    if not components:
        raise MeritPayloadError("Template has no components")

    # the template has no action, the JS adds it
    if not inspection.get("action"):
        inspection["action"] = "create"

    # template gives {"id": 2, "name": "Annual"}, save wants just the id
    if isinstance(inspection.get("type"), dict):
        inspection["type"] = inspection["type"].get("id", expected_insp_type)

    # save rejects isNew
    inspection.pop("isNew", None)

    inspection["dateCreated"] = (
        inspection_date_epoch
        if inspection_date_epoch is not None
        else _today_midnight_epoch()
    )
    # fill Box, Pin and Main Tube
    if box_fill and box_config:
        box_sub = _get_sub_components(components, "box")
        if box_sub:
            _fill_side(box_sub, box_fill, box_config, "Box")

    if pin_fill and pin_config:
        pin_sub = _get_sub_components(components, "pin")
        if pin_sub:
            _fill_side(pin_sub, pin_fill, pin_config, "Pin")

    if mt_fill and mt_config:
        mt_sub = _get_sub_components(components, "mainTube")
        if mt_sub:
            _fill_maintube(mt_sub, mt_fill, mt_config)

    return payload


def _fill_side(merit_subs, fill_result, config, side_label):
    cell_values = fill_result.cell_values if fill_result else {}
    if not cell_values:
        return

    for our_code, comp_data in config.get("components", {}).items():
        merit_key = SIDE_COMPONENT_MAP.get(our_code)
        if not merit_key:
            continue
        merit_sub = merit_subs.get(merit_key)
        if not merit_sub:
            continue

        _set_condition(merit_sub, comp_data, cell_values)
        _set_notes(merit_sub, comp_data, cell_values)

        if our_code == "RH":
            continue

        _set_zone_fields(merit_sub, comp_data, cell_values, config)


def _fill_maintube(merit_subs, fill_result, config):
    cell_values = fill_result.cell_values if fill_result else {}
    if not cell_values:
        return

    for our_code, comp_data in config.get("components", {}).items():
        merit_key = MT_COMPONENT_MAP.get(our_code)
        if not merit_key:
            continue
        merit_sub = merit_subs.get(merit_key)
        if not merit_sub:
            continue

        _set_condition(merit_sub, comp_data, cell_values)
        _set_notes(merit_sub, comp_data, cell_values)


def _set_condition(merit_sub, comp_data, cell_values):
    overall_cell = comp_data.get("overall") or comp_data.get("condition")
    if not overall_cell:
        return
    value = cell_values.get(overall_cell)
    if value is None:
        return
    condition = merit_sub.get("condition")
    if condition is None:
        merit_sub["condition"] = {"id": _to_str(value)}
    else:
        condition["id"] = _to_str(value)


def _set_notes(merit_sub, comp_data, cell_values):
    notes_cell = comp_data.get("notes")
    if not notes_cell:
        return
    value = cell_values.get(notes_cell)
    if value is not None:
        merit_sub["notes"] = str(value)


def _set_zone_fields(merit_sub, comp_data, cell_values, config):
    """Write pre-repair zone readings, renaming zones via config["merit_zone_maps"].

    Only FT-H Box has a map (wall B -> B1, finish C -> C1 etc.). Without one, names stay as they are.
    """
    zone_maps = config.get("merit_zone_maps", {})

    for our_key, merit_path in SUBFIELD_MAP.items():
        zone_dict = comp_data.get(our_key)
        if not zone_dict or not isinstance(zone_dict, dict):
            continue

        target = merit_sub
        for segment in merit_path:
            if target is None or segment not in target:
                target = None
                break
            target = target[segment]

        if target is None:
            continue

        zone_map = zone_maps.get(our_key, {})

        for our_zone, cell in zone_dict.items():
            value = cell_values.get(cell)
            if value is None:
                continue

            merit_zone = zone_map.get(our_zone, our_zone)

            zone_entry = target.get(merit_zone)
            if isinstance(zone_entry, dict):
                zone_entry["id"] = _to_str(value)
            else:
                target[merit_zone] = {"id": _to_str(value)}


def _get_sub_components(components, key):
    comp = components.get(key)
    if not comp:
        return None
    return comp.get("subComponents")


def _to_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(int(value))
    return str(value).strip()


def _riser_type_name(riser_type) -> str:
    """Readable name for a Merit riserType."""
    return {0: "FLANGE/HMF", 1: "MR6", 2: "FT-H"}.get(riser_type, "unknown")