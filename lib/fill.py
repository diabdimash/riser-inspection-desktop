"""Turns findings into a cell -> value map, using the rules from the notation standard.

  Rule 1  component not mentioned: every cell 5, notes "not inspected"
  Rule 2  mentioned, no damage: every sub-field gets the stated condition
  Rule 3  damage with zones: baseline 2, then each clause bumps its zones
  Rule 4  several clauses: worst condition per cell wins
  Rule 5  no zones: SG -> A,B; TB -> A,B,C; LE -> C; no location -> all zones

Also: LE means zone C and TD means zone A (other zones get a warning), SG/TB on the
pin or TD on the box get dropped, IW/OW only shows up in the notes, and LP, SS and FL
fold into MT. Per-model vocabulary comes from lib/models via config["model"].
"""

from .config import DEFAULT_CONDITION
from .domain import Extraction, Finding, DamageClause, FillResult
from .models import get_spec
from .notation import (
    resolve_component,
    describe_finding,
    render_finding_lines,
    describe_clause,
    _lower_note,
    _cap_first,
)
from .sheet_configs.routing import NA, ALL
from .riser_model import get_riser_model


# Routing goes through get_riser_model (cached), so model names get normalised in one place.

def routing_lookup(model_name, side, is_mt, damage, location):
    return get_riser_model(model_name).route(side, is_mt, damage, location)


def routing_lookup_lp(model_name, side, damage, location=None):
    return get_riser_model(model_name).route_lp(side, damage, location)


def routing_lookup_ss(model_name, side, damage, location=None):
    return get_riser_model(model_name).route_ss(side, damage, location)

import logging
logger = logging.getLogger(__name__)


# fallback when a config has no model or an unknown one (logged, real configs always have one)
_DEFAULT_SPEC = get_spec("HMF")


def _spec_from_config(config: dict):
    """The config's ModelSpec, or HMF with a warning if the model is missing or unknown."""
    model = config.get("model") if isinstance(config, dict) else None
    if not model:
        logger.warning(
            "fill._spec_from_config: config has no 'model' key — "
            "falling back to HMF. Add a model key to suppress."
        )
        return _DEFAULT_SPEC
    spec = get_spec(model)
    if spec is None:
        logger.warning(
            "fill._spec_from_config: config declared unknown model "
            "%r — falling back to HMF.", model
        )
        return _DEFAULT_SPEC
    return spec


SUB_FIELD_KEYS = (
    "wall", "sg_pit", "sg_scor",
    "isf_pit", "isf_scor",
    "ltp_pit", "ltp_scor",
)


# --- Normalising: aliases, LP/SS/FL into MT, wrong-side qualifiers ---

def _classify_lp_clause(clause: DamageClause, side: str, model: str) -> str:
    """"ltp_pit" or "ltp_scor" for an LP clause, from the LP matrix. Defaults to "ltp_scor"."""
    result = routing_lookup_lp(model, side, clause.damage, clause.location)
    if result is None or result == NA:
        return "ltp_scor"
    if isinstance(result, list) and len(result) == 1:
        return result[0]
    return "ltp_scor"


def _normalize_findings(extraction: Extraction, config: dict, warnings: list, spec):
    """Resolve aliases, drop clauses that don't belong on this side, and pull out LP/SS/FL.

    Returns the findings plus transfers and worst condition for LP, SS and FL.
    LP transfers are (ltp_key, zones, cond). SS and FL ones are (cell_keys, clause, cond)
    and always write zone A; the clause is kept so the notes show what was actually written.
    """
    side = config["side"]
    findings = []
    lp_transfers = []
    worst_lp_cond = None
    ss_transfers = []
    worst_ss_cond = None
    fl_transfers = []
    worst_fl_cond = None

    # FT-H Box has no Lifting Tool Profile section, so LP gets dropped there
    mt_comp = config["components"].get("MT", {})
    template_has_lp = "ltp_pit" in mt_comp or "ltp_scor" in mt_comp

    for f in extraction.findings:
        raw_code = f.component or ""
        code = resolve_component(raw_code, spec)

        if code == "LP":
            if not template_has_lp:
                warnings.append(
                    f"LP finding dropped: this template ({config.get('model','?')} "
                    f"{side}) has no Lifting Tool Profile section."
                )
                continue
            lp_cond = f.condition
            if lp_cond is not None:
                if worst_lp_cond is None or lp_cond > worst_lp_cond:
                    worst_lp_cond = lp_cond
            if getattr(f, "_not_installed", False):
                # LP-NA: no LTP cells, but it still goes into the notes
                lp_transfers.append(("__lp_finding__", f, lp_cond))
                continue
            lp_damage_clauses = [c for c in f.clauses if c.damage]
            if lp_damage_clauses:
                for clause in lp_damage_clauses:
                    ltp_key = _classify_lp_clause(clause, side, spec.name)
                    zones = clause.zones if clause.zones else ["A", "B", "C"]
                    clause_cond = clause.condition if clause.condition is not None else lp_cond
                    lp_transfers.append((ltp_key, zones, clause_cond))
            else:
                # condition-only LP: all LTP zones (Rule 2)
                lp_transfers.append(("ltp_pit",  ["A","B","C"], lp_cond))
                lp_transfers.append(("ltp_scor", ["A","B","C"], lp_cond))
            lp_transfers.append(("__lp_finding__", f, lp_cond))
            continue

        if code == "SS":
            # SS (Seal Sub) is FT-H Pin only. It writes MT's wall/isf cells at zone A,
            # with a "Seal Sub" prefix in the notes.
            mt_comp = config["components"].get("MT", {})
            template_supports_ss = (
                spec.name == "FTH"
                and side == "Pin"
                and "wall" in mt_comp
            )
            if not template_supports_ss:
                warnings.append(
                    f"SS finding dropped: this template "
                    f"({config.get('model','?')} {side}) has no Seal Sub "
                    f"section. SS is FT-H Pin only."
                )
                continue

            ss_cond = f.condition
            if ss_cond is not None:
                if worst_ss_cond is None or ss_cond > worst_ss_cond:
                    worst_ss_cond = ss_cond

            # the SS matrix already knows MD DP is the only valid DP pair
            ss_damage_clauses = [c for c in f.clauses if c.damage]
            if ss_damage_clauses:
                for clause in ss_damage_clauses:
                    routed = routing_lookup_ss(
                        spec.name, side, clause.damage, clause.location,
                    )
                    if routed is None:
                        warnings.append(
                            f"SS: ({clause.damage!r}, {clause.location!r}) "
                            f"not in FT-H Pin SS routing matrix; clause "
                            f"dropped."
                        )
                        continue
                    if routed == NA:
                        warnings.append(
                            f"SS: ({clause.damage!r}, {clause.location!r}) "
                            f"is NA on FT-H Pin SS; clause dropped."
                        )
                        continue
                    ss_transfers.append(
                        (tuple(routed), clause, clause.condition)
                    )
            else:
                # condition-only SS (SS-2#): Rule 2, but SS only has wall A
                ss_transfers.append((("wall",), None, ss_cond))

            ss_transfers.append(("__ss_finding__", f, ss_cond))
            continue

        if code == "FL":
            # FL (Flange), both sides and both models. Always MT wall zone A, even on HMF
            # where wall has B/C. The zones written only show up in the notes.
            mt_comp = config["components"].get("MT", {})
            if "wall" not in mt_comp:
                warnings.append(
                    f"FL finding dropped: this template "
                    f"({config.get('model','?')} {side}) has no Main Tube "
                    f"wall section."
                )
                continue

            fl_cond = f.condition
            if fl_cond is not None:
                if worst_fl_cond is None or fl_cond > worst_fl_cond:
                    worst_fl_cond = fl_cond

            fl_damage_clauses = [c for c in f.clauses if c.damage]
            if fl_damage_clauses:
                for clause in fl_damage_clauses:
                    fl_transfers.append((("wall",), clause, clause.condition))
            else:
                # condition-only FL (FL-2#)
                fl_transfers.append((("wall",), None, fl_cond))

            fl_transfers.append(("__fl_finding__", f, fl_cond))
            continue

        # DP is SS-only. Strip it so the clause can still route as no-location.
        for clause in f.clauses:
            if clause.location == "DP":
                warnings.append(
                    f"{code}: DP qualifier is only valid on SS "
                    f"(Seal Sub) findings; ignored on this component."
                )
                clause.location = None

        if code not in config["components"]:
            warnings.append(
                f"Finding for '{raw_code}' has no matching section in this "
                f"template; skipped."
            )
            continue

        # check qualifiers and damage codes against this side
        valid_clauses = []
        for clause in f.clauses:
            if not clause.damage:
                # Condition/note-only clause ("H1-2# <Seal install>"). No cells, but keep it
                # or its note goes missing from the sheet.
                valid_clauses.append(clause)
                continue

            # side-only qualifiers
            if clause.location in spec.box_only_locations and side != "Box":
                warnings.append(
                    f"{code}: {clause.location} qualifier is Box-only; "
                    f"clause dropped on {side} side."
                )
                continue
            if clause.location in spec.pin_only_locations and side != "Pin":
                warnings.append(
                    f"{code}: {clause.location} qualifier is Pin-only; "
                    f"clause dropped on {side} side."
                )
                continue

            # side-only damage codes (just TD for now)
            if clause.damage in spec.pin_only_damage and side != "Pin":
                dname = spec.damage_names.get(clause.damage, clause.damage)
                warnings.append(
                    f"{code}: {clause.damage} ({dname}) is Pin-only; "
                    f"clause dropped on {side} side."
                )
                continue

            # locations with fixed zones (LE -> C, DPG -> A); other zones get a warning
            if clause.location in spec.location_zone_clamps:
                forced = list(spec.location_zone_clamps[clause.location])
                if clause.zones and clause.zones != forced:
                    warnings.append(
                        f"{code}: {clause.location} always implies zone(s) "
                        f"{','.join(forced)}; zones {','.join(clause.zones)} "
                        f"ignored."
                    )
                clause.zones = forced

            # same for damage codes (TD -> A)
            if clause.damage in spec.damage_zone_clamps:
                forced = list(spec.damage_zone_clamps[clause.damage])
                if clause.zones and clause.zones != forced:
                    warnings.append(
                        f"{code}: {clause.damage} always implies zone(s) "
                        f"{','.join(forced)}; zones {','.join(clause.zones)} "
                        f"ignored."
                    )
                clause.zones = forced

            valid_clauses.append(clause)

        normalized = Finding(
            component=code,
            condition=f.condition,
            clauses=valid_clauses,
            raw_text=f.raw_text,
            warnings=list(f.warnings),
        )
        # carry over the markers parse_finding set (RG, bare "MT-", NA)
        if getattr(f, "_is_riser_guard", False):
            normalized._is_riser_guard = True
        if getattr(f, "_empty_mt_marker", False):
            normalized._empty_mt_marker = True
        # without NA the component would come out as condition 2, fit for service
        if getattr(f, "_not_installed", False):
            normalized._not_installed = True
        findings.append(normalized)

    return (findings, lp_transfers, worst_lp_cond, ss_transfers,
            worst_ss_cond, fl_transfers, worst_fl_cond)


def _apply_lp_to_mt(findings: list, lp_transfers: list, worst_lp_cond,
                    config: dict, warnings: list):
    """Fold LP into MT (making an MT if there isn't one).

    LP can bump MT's overall, but MT's own cells keep MT's original condition.
    """
    if not lp_transfers and worst_lp_cond is None:
        return findings

    mt = next((x for x in findings if x.component == "MT"), None)
    if mt is None:
        mt = Finding(component="MT", condition=worst_lp_cond, raw_text="(synthesized from LP)")
        findings.append(mt)
        mt._own_condition = DEFAULT_CONDITION
        # mt._own_condition = worst_lp_cond  # no pre-existing MT; this is MT's condition too
    else:
        # keep MT's own condition before LP bumps the overall
        mt._own_condition = mt.condition
        if worst_lp_cond is not None and (mt.condition is None or worst_lp_cond > mt.condition):
            mt.condition = worst_lp_cond

    mt._lp_transfers = list(lp_transfers)
    # for the notes
    mt._lp_findings = [item[1] for item in lp_transfers if item[0] == "__lp_finding__"]
    return findings


def _apply_ss_to_mt(findings: list, ss_transfers: list, worst_ss_cond,
                    config: dict, warnings: list):
    """Fold SS into MT (making an MT if needed). Worst SS bumps MT's overall.

    SS always writes zone A. The findings go on mt._ss_findings for the notes.
    """
    if not ss_transfers and worst_ss_cond is None:
        return findings

    mt = next((x for x in findings if x.component == "MT"), None)
    if mt is None:
        mt = Finding(component="MT", condition=worst_ss_cond,
                     raw_text="(synthesized from SS)")
        findings.append(mt)
        # MT made only from SS: other cells stay at 2, only the routed ones get the SS condition
        if not hasattr(mt, "_own_condition"):
            mt._own_condition = DEFAULT_CONDITION
    else:
        # unless LP already saved it
        if not hasattr(mt, "_own_condition"):
            mt._own_condition = mt.condition
        if worst_ss_cond is not None and (
            mt.condition is None or worst_ss_cond > mt.condition
        ):
            mt.condition = worst_ss_cond

    mt._ss_transfers = list(ss_transfers)
    mt._ss_findings = [
        item[1] for item in ss_transfers if item[0] == "__ss_finding__"
    ]
    return findings


def _apply_fl_to_mt(findings: list, fl_transfers: list, worst_fl_cond,
                    config: dict, warnings: list):
    """Fold FL into MT (making an MT if needed). Wall zone A only; worst FL bumps MT's overall."""
    if not fl_transfers and worst_fl_cond is None:
        return findings

    mt = next((x for x in findings if x.component == "MT"), None)
    if mt is None:
        mt = Finding(component="MT", condition=worst_fl_cond,
                     raw_text="(synthesized from FL)")
        findings.append(mt)
        if not hasattr(mt, "_own_condition"):
            mt._own_condition = DEFAULT_CONDITION
    else:
        if not hasattr(mt, "_own_condition"):
            mt._own_condition = mt.condition
        if worst_fl_cond is not None and (
            mt.condition is None or worst_fl_cond > mt.condition
        ):
            mt.condition = worst_fl_cond

    mt._fl_transfers = list(fl_transfers)
    mt._fl_findings = [
        item[1] for item in fl_transfers if item[0] == "__fl_finding__"
    ]
    return findings


# --- Rule 1: components never mentioned ---

def _apply_rule_1(mentioned_codes: set, config: dict, cell_values: dict):
    """5s and "not inspected" for components nobody mentioned. RH is skipped, the RFID line covers it."""
    for code, comp in config["components"].items():
        if code in mentioned_codes or code == "RH":
            continue
        if "overall" in comp:
            cell_values[comp["overall"]] = 5
        if "notes" in comp:
            cell_values[comp["notes"]] = "not inspected"
        for key in SUB_FIELD_KEYS:
            if key in comp:
                for cell in comp[key].values():
                    cell_values[cell] = 5


# --- Header / RFID ---

def _fill_meta(extraction: Extraction, config: dict, cell_values: dict):
    """Joint number and RFID into the header, plus the RH notes."""
    if extraction.joint_number:
        cell_values[config["meta"]["serial"]] = extraction.joint_number
    # standard: check mark if present, X if not
    if extraction.rfid_present is True:
        cell_values[config["meta"]["rfid"]] = "\u2713"
    elif extraction.rfid_present is False:
        cell_values[config["meta"]["rfid"]] = "X"

    rh = config["components"].get("RH")
    if rh:
        # overall stays blank, RFID isn't a condition
        if extraction.rfid_present is True:
            cell_values[rh["notes"]] = "RFID present"
        elif extraction.rfid_present is False:
            cell_values[rh["notes"]] = "RFID not present"


# --- Notes text ---

def _describe_ss_clause(clause: DamageClause, spec) -> str:
    """Like describe_clause, except LE on the Seal Sub is called zone D, not C."""
    if clause.location == "LE":
        dname = (spec.damage_names if spec else {}).get(clause.damage, clause.damage)
        text = f"{dname} found in zone D"
        # keep the note, same as describe_clause
        if clause.note:
            text += f" ({_lower_note(clause.note)})"
        return text
    return describe_clause(clause, spec=spec)


def _notes_with_annotations(finding: Finding, side: str = "Box", spec=None) -> str:
    """Notes text for a finding. MT lines get a prefix for the part they cover, worst first:

        Condition 4: Lifting Tool Profile - mechanical damage zone A,C
        Condition 3: Main Pin Connector - corrosion zone C
        Condition 3: Seal Sub - pitting zone D
    """
    is_mt = (finding.component == "MT")
    if not is_mt:
        return describe_finding(finding, spec=spec)

    mt_prefix = "Main Box Connector" if side == "Box" else "Main Pin Connector"
    lp_prefix = "Lifting Tool Profile"
    ss_prefix = "Seal Sub"
    fl_prefix = "Flange"

    # Same renderer as the findings table, lines pooled from MT, LP, SS and FL
    lp_findings = getattr(finding, "_lp_findings", None) or []
    ss_findings = getattr(finding, "_ss_findings", None) or []
    fl_findings = getattr(finding, "_fl_findings", None) or []
    has_mt_damage = any(c.damage for c in finding.clauses)
    has_mt_notes = any((not c.damage and c.note) for c in finding.clauses)

    # plain MT, nothing folded in
    if not has_mt_damage and not lp_findings and not ss_findings and not fl_findings:
        return describe_finding(finding, prefix=mt_prefix, spec=spec)

    # A bare "MT-" plus SS/FL findings: start with a "found fit" line so it's clear
    # the connector itself was inspected. An MT we made up gets no such line.
    inferred_line = None
    if getattr(finding, "_empty_mt_marker", False) and (ss_findings or fl_findings):
        from .notation import _DEFAULT_FIT_PHRASE
        inferred_line = (
            f"Condition {DEFAULT_CONDITION}: {mt_prefix} - {_DEFAULT_FIT_PHRASE}"
        )

    pool = []
    # a bare condition-only MT adds nothing here, the lines above cover it
    if has_mt_damage or has_mt_notes:
        pool += render_finding_lines(finding, prefix=mt_prefix, spec=spec)
    for lp_f in lp_findings:
        pool += render_finding_lines(lp_f, prefix=lp_prefix, spec=spec)
    for ss_f in ss_findings:
        pool += render_finding_lines(
            ss_f, prefix=ss_prefix, spec=spec, clause_renderer=_describe_ss_clause
        )
    for fl_f in fl_findings:
        pool += render_finding_lines(fl_f, prefix=fl_prefix, spec=spec)

    # worst first; stable sort keeps MT, LP, SS order on ties
    pool.sort(key=lambda t: -t[0])
    lines = [text for _cond, text in pool]

    if inferred_line:
        lines.insert(0, inferred_line)

    return "\n".join(lines)


# --- Per-component fill: Rules 2-5 ---

def _summarize_clauses(f) -> str:
    """Short clause summary for warnings, like '[Pit DPG]' or '[condition-only]'."""
    if not f.clauses:
        return "[condition-only]"
    parts = []
    for c in f.clauses:
        bits = [c.damage]
        if c.location:
            bits.append(c.location)
        if c.zones:
            bits.append(",".join(c.zones))
        parts.append(" ".join(bits))
    return "[" + "; ".join(parts) + "]"


def _fill_component(f: Finding, config: dict, cell_values: dict, warnings: list, spec):
    """Fill one component's cells from an already-normalised finding."""
    code = f.component
    comp = config["components"][code]
    side = config["side"]
    is_mt = (code == "MT")
    overall_cell_cond = f.condition if f.condition is not None else DEFAULT_CONDITION

    # condition 0 = missing, so everything is 5
    if f.condition == 0:
        cell_values[comp["overall"]] = 5
        if code != "RH":
            cell_values[comp["notes"]] = "Condition 5: component is missing"
        for key in SUB_FIELD_KEYS:
            if key in comp:
                for cell in comp[key].values():
                    cell_values[cell] = 5
        return

    # NA = not installed: blank cells, just the notes sentence
    if getattr(f, "_not_installed", False):
        if code != "RH":
            cell_values[comp["notes"]] = _notes_with_annotations(f, side, spec=spec)
        return

    # MT's own cells use its condition from before LP/SS/FL bumped it
    own_cond = getattr(f, "_own_condition", None)
    if own_cond is None:
        own_cond = overall_cell_cond

    cell_values[comp["overall"]] = overall_cell_cond
    if code != "RH":
        cell_values[comp["notes"]] = _notes_with_annotations(f, side, spec=spec)

    # baseline 2 everywhere
    for key in SUB_FIELD_KEYS:
        if key in comp:
            for cell in comp[key].values():
                cell_values[cell] = DEFAULT_CONDITION

    # Rule 2: no damage, so every sub-field gets the condition
    damage_clauses = [c for c in f.clauses if c.damage]
    if not damage_clauses:
        for key in SUB_FIELD_KEYS:
            if key in comp:
                for cell in comp[key].values():
                    cell_values[cell] = own_cond
        _apply_lp_transfers(f, comp, cell_values, warnings)
        _apply_ss_transfers(f, comp, cell_values, warnings)
        _apply_fl_transfers(f, comp, cell_values, warnings)
        return

    # Rules 3-5
    for clause in damage_clauses:
        _apply_clause(f, clause, comp, side, is_mt, own_cond, cell_values, warnings, spec)

    _apply_lp_transfers(f, comp, cell_values, warnings)
    _apply_ss_transfers(f, comp, cell_values, warnings)
    _apply_fl_transfers(f, comp, cell_values, warnings)


def _apply_clause(f: Finding, clause: DamageClause, comp: dict,
                  side: str, is_mt: bool, overall_cond: int,
                  cell_values: dict, warnings: list, spec):
    """Write one damage clause into the sub-fields the routing matrix gives.

    Uses the clause's own condition, overall_cond only if it has none.
    Slick is skipped: it only changes the notes, it has no routing.
    """
    if clause.damage == "Slick":
        return

    clause_cond = clause.condition if clause.condition is not None else overall_cond

    target_keys = routing_lookup(spec.name, side, is_mt, clause.damage, clause.location)

    if target_keys is None:
        warnings.append(
            f"{f.component}: no routing entry for damage='{clause.damage}' "
            f"location='{clause.location}'; clause ignored."
        )
        return
    if target_keys == NA:
        warnings.append(
            f"{f.component}: ({clause.damage}, {clause.location}) is NA per "
            f"the matrices; clause ignored."
        )
        return

    # ALL = every sub-field this component has
    if target_keys == ALL:
        target_keys = [
            k for k in comp
            if k not in ("overall", "notes", "name") and isinstance(comp[k], dict)
        ]

    # no zones written: Rule 5
    zones = clause.zones
    if not zones:
        zones = _rule5_fallback_zones(clause, target_keys, side, is_mt, warnings, f.component)
        if not zones:
            return

    # LE is the last wall zone, so C on HMF lines, D on the FT-H box line, A on MT.
    # The LE -> C clamp from normalising is only right for the first case.
    if clause.location == "LE":
        wall = comp.get("wall", {})
        if wall:
            zones = [max(wall.keys())]

    # Only zones the sub-field has (Box sg_pit is just A/B). We track which written
    # zones landed anywhere, so a zone that fits nowhere (B on FT-H MT) gets a warning.
    inspector_wrote_zones = bool(clause.zones)
    zones_used_anywhere = set()
    for tk in target_keys:
        if tk not in comp:
            warnings.append(
                f"{f.component}: sub-field '{tk}' (for damage '{clause.damage}') "
                f"does not exist on this component; skipped."
            )
            continue
        available = comp[tk]
        for z in zones:
            if z not in available:
                continue
            zones_used_anywhere.add(z)
            # worst condition wins
            existing = cell_values.get(available[z], 0)
            cell_values[available[z]] = max(existing, clause_cond)

    # only for zones the inspector wrote, not Rule 5 ones
    if inspector_wrote_zones:
        unused = [z for z in clause.zones if z not in zones_used_anywhere]
        if unused:
            loc_str = f" {clause.location}" if clause.location else ""
            warnings.append(
                f"{f.component}: zone(s) {','.join(unused)} not valid for "
                f"damage '{clause.damage}'{loc_str} on this component; ignored."
            )


def _rule5_fallback_zones(clause: DamageClause, target_keys: list,
                          side: str, is_mt: bool, warnings: list, comp_code: str):
    """Rule 5 zones for a clause without any: SG -> A,B; TB -> A,B,C; LE -> C; else A,B,C."""
    loc = clause.location
    if loc == "LE":
        return ["C"]  # normalising should already have set this
    warnings.append(
        f"{comp_code}: Rule 5 fallback applied for {clause.damage}"
        f"{' '+loc if loc else ''} (no zones given)."
    )
    if loc == "SG":
        return ["A", "B"]         # Box SG only has A,B
    if loc == "TB":
        return ["A", "B", "C"]
    # no location: all zones
    return ["A", "B", "C"]


def _apply_lp_transfers(f: Finding, comp: dict, cell_values: dict, warnings: list):
    """Write MT's stashed LP transfers into the LTP cells."""
    transfers = getattr(f, "_lp_transfers", None)
    if not transfers:
        return
    for ltp_key, zones, lp_cond in transfers:
        if ltp_key == "__lp_finding__":
            continue  # notes only
        if ltp_key not in comp:
            warnings.append(
                f"MT: LTP sub-field '{ltp_key}' not in this template; "
                f"LP finding skipped."
            )
            continue
        if lp_cond is None:
            # no condition read, so don't guess
            warnings.append(
                f"MT: LP marking has no condition; {ltp_key} cells left unchanged."
            )
            continue
        available = comp[ltp_key]
        for z in zones:
            if z in available:
                # worst condition wins
                existing = cell_values.get(available[z], 0)
                cell_values[available[z]] = max(existing, lp_cond)


def _apply_ss_transfers(f: Finding, comp: dict, cell_values: dict, warnings: list):
    """Write MT's stashed SS transfers, always zone A. Routing was already done while normalising."""
    transfers = getattr(f, "_ss_transfers", None)
    if not transfers:
        return
    for entry in transfers:
        first = entry[0]
        if first == "__ss_finding__":
            continue  # notes only
        cell_keys, _clause, ss_cond = entry
        for ck in cell_keys:
            if ck not in comp:
                warnings.append(
                    f"MT: SS routed to sub-field '{ck}' not in this "
                    f"template; SS clause skipped."
                )
                continue
            available = comp[ck]
            # SS only has zone A, whatever the inspector wrote
            if "A" not in available:
                warnings.append(
                    f"MT: sub-field '{ck}' has no zone A in this "
                    f"template; SS clause skipped."
                )
                continue
            existing = cell_values.get(available["A"], 0)
            cell_values[available["A"]] = max(existing, ss_cond or 0)


def _apply_fl_transfers(f: Finding, comp: dict, cell_values: dict, warnings: list):
    """Write MT's stashed FL transfers: wall zone A only, even on HMF."""
    transfers = getattr(f, "_fl_transfers", None)
    if not transfers:
        return
    for entry in transfers:
        first = entry[0]
        if first == "__fl_finding__":
            continue  # notes only
        cell_keys, _clause, fl_cond = entry
        for ck in cell_keys:
            if ck not in comp:
                warnings.append(
                    f"MT: FL routed to sub-field '{ck}' not in this "
                    f"template; FL clause skipped."
                )
                continue
            available = comp[ck]
            if "A" not in available:
                warnings.append(
                    f"MT: sub-field '{ck}' has no zone A in this "
                    f"template; FL clause skipped."
                )
                continue
            existing = cell_values.get(available["A"], 0)
            cell_values[available["A"]] = max(existing, fl_cond or 0)


# --- Public entry point ---

def render_finding_portions(findings, config, spec):
    """For the findings table: each raw marking -> the exact text it puts on the sheet.

    Same normalising and rendering as the sheet, so the rows match it. LP/SS/FL get
    their own entries. Returns ({raw_text: text}, raw_texts dropped on this side).
    """
    ext = Extraction(findings=list(findings))
    w = []
    norm, lpt, wlp, sst, wss, flt, wfl = _normalize_findings(ext, config, w, spec)
    norm = _apply_lp_to_mt(norm, lpt, wlp, config, w)
    norm = _apply_ss_to_mt(norm, sst, wss, config, w)
    norm = _apply_fl_to_mt(norm, flt, wfl, config, w)

    side = config.get("side", "")
    mt_prefix = "Main Box Connector" if side == "Box" else "Main Pin Connector"

    def joined(fnd, **kw):
        return "\n".join(t for _c, t in render_finding_lines(fnd, spec=spec, **kw))

    portion = {}
    kept = set()
    for f in norm:
        rt = f.raw_text or ""
        if f.component == "MT":
            has_dmg = any(c.damage for c in f.clauses)
            lp = getattr(f, "_lp_findings", None) or []
            ss = getattr(f, "_ss_findings", None) or []
            fl = getattr(f, "_fl_findings", None) or []
            if has_dmg:
                portion[rt] = joined(f, prefix=mt_prefix); kept.add(rt)
            elif not lp and not ss and not fl:
                portion[rt] = describe_finding(f, prefix=mt_prefix, spec=spec); kept.add(rt)
            elif getattr(f, "_empty_mt_marker", False) and (ss or fl):
                # bare "MT-" with SS/FL: show the same "found fit" line the sheet starts with
                from .notation import _DEFAULT_FIT_PHRASE
                portion[rt] = (
                    f"Condition {DEFAULT_CONDITION}: {mt_prefix} - {_DEFAULT_FIT_PHRASE}"
                )
                kept.add(rt)
            elif not rt.startswith("(synthesized"):
                # MT with only notes, plus LP/SS/FL: notes on their own lines, like the sheet
                has_note = any((not c.damage and c.note) for c in f.clauses)
                portion[rt] = joined(f, prefix=mt_prefix) if has_note else ""
                kept.add(rt)
            for lpf in lp:
                portion[lpf.raw_text or ""] = joined(
                    lpf, prefix="Lifting Tool Profile")
                kept.add(lpf.raw_text or "")
            for ssf in ss:
                portion[ssf.raw_text or ""] = joined(
                    ssf, prefix="Seal Sub",
                    clause_renderer=_describe_ss_clause)
                kept.add(ssf.raw_text or "")
            for flf in fl:
                portion[flf.raw_text or ""] = joined(flf, prefix="Flange")
                kept.add(flf.raw_text or "")
        else:
            portion[rt] = describe_finding(f, spec=spec); kept.add(rt)

    dropped = set()
    for f in findings:
        rt = f.raw_text or ""
        if rt and rt not in kept:
            dropped.add(rt)
    return portion, dropped


def build_fill(extraction: Extraction, config: dict) -> FillResult:
    """Cell map for a BOX or PIN photo. RH photos use build_rh_side_fill / build_maintube_fill."""
    spec = _spec_from_config(config)
    cell_values = {}
    warnings = list(extraction.warnings or [])

    _fill_meta(extraction, config, cell_values)

    (findings, lp_transfers, worst_lp, ss_transfers, worst_ss,
     fl_transfers, worst_fl) = _normalize_findings(
        extraction, config, warnings, spec
    )
    findings = _apply_lp_to_mt(findings, lp_transfers, worst_lp, config, warnings)
    findings = _apply_ss_to_mt(findings, ss_transfers, worst_ss, config, warnings)
    findings = _apply_fl_to_mt(findings, fl_transfers, worst_fl, config, warnings)

    mentioned_codes = {f.component for f in findings}
    _apply_rule_1(mentioned_codes, config, cell_values)

    # Two rows for the same component can happen (the prompt says not to merge them).
    # The last one wins in _fill_component, so warn about it.
    seen_components = {}
    for f in findings:
        if f.component in seen_components:
            prev = seen_components[f.component]
            warnings.append(
                f"{f.component}: duplicate finding on this photo — "
                f"only the last one is kept "
                f"(kept: condition {f.condition}, "
                f"clauses {_summarize_clauses(f)}; "
                f"dropped: condition {prev.condition}, "
                f"clauses {_summarize_clauses(prev)})"
            )
        seen_components[f.component] = f

    for f in findings:
        _fill_component(f, config, cell_values, warnings, spec)

    for f in findings:
        if f.warnings:
            warnings.extend(f"{f.component}: {w}" for w in f.warnings)

    return FillResult(cell_values=cell_values, warnings=warnings)


# --- RH photos ---
# Each RH photo fills its side sheet's RH row (build_rh_side_fill) and half of the
# MAIN TUBE sheet (build_maintube_fill, which wants both RH photos).


def build_rh_side_fill(extraction, side_config):
    """The side sheet's RH row and RFID from one RH photo.

    The RH sub-components all go into one row: overall is the worst, notes list each.
    BM and EC only go on the MAIN TUBE sheet.
    """
    spec = _spec_from_config(side_config)
    cell_values = {}
    warnings = list(extraction.warnings or [])

    _fill_meta(extraction, side_config, cell_values)

    rh_comp = side_config["components"].get("RH")
    if not rh_comp:
        return FillResult(cell_values=cell_values, warnings=warnings)

    # BM / EC / RG are left out here, they only go on the MAIN TUBE sheet
    rh_aggregated = spec.rh_subcomponents
    side = side_config.get("side", "")

    # Drop wrong-side components (TI/SL on Box, RW on Pin...) with a warning,
    # it usually means a wrong code or the wrong side was photographed.
    all_findings = []
    for f in extraction.findings:
        resolved = resolve_component(f.component or "", spec).upper()
        if resolved not in rh_aggregated:
            continue
        if resolved in spec.box_only_components and side != "Box":
            warnings.append(
                f"{resolved}: this component is Box-only; finding dropped "
                f"on the {side} side."
            )
            continue
        if resolved in spec.pin_only_components and side != "Pin":
            warnings.append(
                f"{resolved}: this component is Pin-only; finding dropped "
                f"on the {side} side."
            )
            continue
        all_findings.append(f)

    if all_findings:
        # worst first; condition 0 (missing) counts as 5
        def _effective_cond(f):
            # NA has no condition, it must not turn into a 5
            if getattr(f, "_not_installed", False):
                return None
            c = f.condition or 0
            return 5 if c == 0 else c

        all_findings.sort(key=lambda f: -(_effective_cond(f) or 0))

        conditions = [c for c in (_effective_cond(f) for f in all_findings)
                      if c is not None]
        worst = max(conditions) if conditions else None
        if worst is not None:
            cell_values[rh_comp["overall"]] = worst

        # one line per component
        whole_joint_names = {
            "BM": "Buoyancy Module",
            "EC": "External Coating",
        }
        all_names = {**spec.rh_subcomponent_names, **whole_joint_names}
        notes_lines = []
        for f in all_findings:
            resolved = resolve_component(f.component, spec)
            # describe_finding handles the RG / Slick prefixes for BM
            if resolved == "BM":
                notes_lines.append(
                    describe_finding(f, prefix="Buoyancy Module", spec=spec)
                )
                continue

            name = all_names.get(resolved, f.component)

            # NA: the "not installed" sentence instead of "Condition ?"
            if getattr(f, "_not_installed", False):
                notes_lines.append(describe_finding(f, prefix=name, spec=spec))
                continue

            if f.condition == 0:
                notes_lines.append(f"Condition 5: {name} - component is missing")
                continue

            cond = f.condition if f.condition is not None else "?"
            damage_clauses = [c for c in f.clauses if c.damage]
            # note-only clauses, common on SL/ARK (SL-4# <NOT ENGAGED>)
            condition_only_clauses = [
                c for c in f.clauses if not c.damage and c.note
            ]

            # "Condition X: Name - description", one line per clause or note, same as MT
            for c in damage_clauses:
                c_cond = c.condition if c.condition is not None else cond
                notes_lines.append(
                    f"Condition {c_cond}: {name} - {describe_clause(c, spec=spec)}"
                )
            for c in condition_only_clauses:
                c_cond = c.condition if c.condition is not None else cond
                notes_lines.append(
                    f"Condition {c_cond}: {name} - {_lower_note(c.note)}"
                )

            if not damage_clauses and not condition_only_clauses:
                # clean 1 or 2: add the "fit for service" phrase, same rule as describe_finding
                if cond in (1, 2) and len(f.clauses) <= 1:
                    from .notation import _DEFAULT_FIT_PHRASE
                    notes_lines.append(
                        f"Condition {cond}: {name} - {_DEFAULT_FIT_PHRASE}"
                    )
                else:
                    notes_lines.append(f"Condition {cond}: {name}")

        if extraction.rfid_present is True:
            notes_lines.append("RFID present")
        elif extraction.rfid_present is False:
            notes_lines.append("RFID not present")

        cell_values[rh_comp["notes"]] = "\n".join(notes_lines)

    return FillResult(cell_values=cell_values, warnings=warnings)


def build_maintube_fill(rh_box_ex, rh_pin_ex, mt_config):
    """The MAIN TUBE sheet from both RH photos. Either extraction can be None."""
    cell_values = {}
    warnings = []

    if mt_config is None:
        return FillResult(cell_values={}, warnings=["No MAIN TUBE config"])

    spec = _spec_from_config(mt_config)
    mt_comps = mt_config["components"]

    # serial and RFID from whichever RH photo has them
    serial = None
    for ex in (rh_box_ex, rh_pin_ex):
        if ex and ex.joint_number:
            serial = ex.joint_number
            break
    if serial:
        cell_values[mt_config["meta"]["serial"]] = serial

    for ex in (rh_box_ex, rh_pin_ex):
        if ex and ex.rfid_present is not None:
            if ex.rfid_present:
                cell_values[mt_config["meta"]["rfid"]] = "\u2713"
            else:
                cell_values[mt_config["meta"]["rfid"]] = "X"
            break

    # RH row is always 0 here, the side sheets carry the RH detail
    rh_mt = mt_comps.get("RH")
    if rh_mt:
        rh_cell = rh_mt.get("condition") or rh_mt.get("overall")
        if rh_cell:
            cell_values[rh_cell] = 0

    # BM row, both sides. A joint has BM or RG, never both, so they share the row.
    bm_mt = mt_comps.get("BM")
    if bm_mt:
        all_conditions = []
        notes_lines = []

        for side_label, ex in [("Box", rh_box_ex), ("Pin", rh_pin_ex)]:
            if ex is None:
                continue
            # resolve aliases so RG counts too
            bm_findings = [
                f for f in ex.findings
                if resolve_component(f.component or "", spec).upper() == "BM"
            ]
            for f in bm_findings:
                eff_cond = 5 if f.condition == 0 else f.condition
                if eff_cond is not None:
                    all_conditions.append(eff_cond)
                # no prefix, the row already says Buoyancy Module
                notes_lines.append(
                    f"{side_label}:\n{describe_finding(f, spec=spec)}"
                )

        if all_conditions:
            cell_values[bm_mt["condition"]] = max(all_conditions)
        if notes_lines:
            cell_values[bm_mt["notes"]] = "\n".join(notes_lines)

    # EC row, both sides
    ec_mt = mt_comps.get("EC")
    if ec_mt:
        all_conditions = []
        notes_lines = []

        for side_label, ex in [("Box", rh_box_ex), ("Pin", rh_pin_ex)]:
            if ex is None:
                continue
            ec_findings = [
                f for f in ex.findings
                if (f.component or "").upper() == "EC"
            ]
            for f in ec_findings:
                eff_cond = 5 if f.condition == 0 else f.condition
                if eff_cond is not None and not getattr(f, "_not_installed", False):
                    all_conditions.append(eff_cond)
                # NA: just the sentence, no condition
                if getattr(f, "_not_installed", False):
                    notes_lines.append(
                        f"{side_label}:\n"
                        f"{describe_finding(f, prefix='External Coating', spec=spec)}"
                    )
                    continue
                if f.condition == 0:
                    notes_lines.append(f"{side_label}:\nCondition 5: External Coating - component is missing")
                    continue
                cond = f.condition if f.condition is not None else "?"
                ec_damage = [c for c in f.clauses if c.damage]
                if ec_damage:
                    descs = [describe_clause(c, spec=spec) for c in ec_damage]
                    notes_lines.append(f"{side_label}:\nCondition {cond}: External Coating - {'; '.join(descs)}")
                else:
                    # clean 1 or 2 gets the "fit for service" phrase
                    if cond in (1, 2) and len(f.clauses) <= 1:
                        from .notation import _DEFAULT_FIT_PHRASE
                        notes_lines.append(
                            f"{side_label}:\nCondition {cond}: External Coating "
                            f"- {_DEFAULT_FIT_PHRASE}"
                        )
                    else:
                        notes_lines.append(
                            f"{side_label}:\nCondition {cond}: External Coating"
                        )

        if all_conditions:
            cell_values[ec_mt["condition"]] = max(all_conditions)
        if notes_lines:
            cell_values[ec_mt["notes"]] = "\n".join(notes_lines)

    return FillResult(cell_values=cell_values, warnings=warnings)


# single mode: one RH photo at a time
def build_rh_fill(extraction, side, side_config, mt_config):
    """One RH photo -> [(config, FillResult, filename)]. The MAIN TUBE part only has that side."""
    results = []

    if side_config:
        side_fill = build_rh_side_fill(extraction, side_config)
        fname = "{joint}_" + side.upper() + ".xlsx"
        results.append((side_config, side_fill, fname))

    # partial MAIN TUBE
    if mt_config:
        if side == "Box":
            mt_fill = build_maintube_fill(extraction, None, mt_config)
        else:
            mt_fill = build_maintube_fill(None, extraction, mt_config)
        mt_fill.warnings.append(
            f"MAIN TUBE filled from {side} RH photo only. "
            f"Run both RH BOX and RH PIN for complete results."
        )
        results.append((mt_config, mt_fill, "{joint}_MAIN_TUBE.xlsx"))

    return results