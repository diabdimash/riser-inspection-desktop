"""Parses paint-marker findings (HMF/FTH v0.8 notation) and turns them into plain English.

    <FINDING>      := <COMPONENT>-<FIRST_CLAUSE>[; <CLAUSE>...]
    <FIRST_CLAUSE> := <CONDITION>#
                    | <CONDITION># <DAMAGE> [<LOCATION> [IW|OW]] [<ZONES>] [<note>]
    <CLAUSE>       := [<CONDITION>#] <DAMAGE> [<LOCATION> [IW|OW]] [<ZONES>] [<note>]

A clause without a condition takes the previous one; the finding's condition is the worst.
Per-model vocabulary is in lib/models/{hmf,fth}.py; `spec=None` means HMF.

Special cases: LE always means zone C, TD means zone A on the pin, DPG (FT-H) is
clamped to zone A for now, RFID lines aren't findings, and AS is accepted for LC.
"""

import logging
import re

from lib.domain import Finding, DamageClause
from lib.models import get_spec
from lib.models.base import ModelSpec

logger = logging.getLogger(__name__)


# used when a caller doesn't pass a spec

_DEFAULT_SPEC = get_spec("HMF")


def _resolved_spec(spec):
    """The spec, or HMF if None. Our own code always passes one, so None gets a warning in the log."""
    if spec is None:
        logger.warning(
            "notation._resolved_spec called with spec=None — falling "
            "back to HMF. Pass the project's spec explicitly to suppress."
        )
        return _DEFAULT_SPEC
    return spec


# Per-spec lookups, cached by id(spec). Specs hold dicts so lru_cache won't take them,
# and each spec is a module-level singleton, so the id doesn't change.

_DAMAGE_CANONICAL_CACHE = {}
_LOCATION_CANONICAL_CACHE = {}
_COMPONENT_LOOKUP_CACHE = {}


def _damage_canonical(spec):
    """{UPPER: canonical} for damage codes."""
    key = id(spec)
    cached = _DAMAGE_CANONICAL_CACHE.get(key)
    if cached is None:
        cached = {k.upper(): k for k in spec.damage_codes}
        _DAMAGE_CANONICAL_CACHE[key] = cached
    return cached


def _location_canonical(spec):
    """{UPPER: canonical} for location qualifiers."""
    key = id(spec)
    cached = _LOCATION_CANONICAL_CACHE.get(key)
    if cached is None:
        cached = {k.upper(): k for k in spec.location_qualifiers}
        _LOCATION_CANONICAL_CACHE[key] = cached
    return cached


def _component_lookup(spec):
    """{UPPER: canonical} for components, aliases included ('rg' -> 'BM')."""
    key = id(spec)
    cached = _COMPONENT_LOOKUP_CACHE.get(key)
    if cached is None:
        cached = {}
        for alias, canonical in spec.component_aliases.items():
            cached[alias.upper()] = canonical
        for canonical in spec.components:
            cached.setdefault(canonical.upper(), canonical)
        _COMPONENT_LOOKUP_CACHE[key] = cached
    return cached


# HMF constants other modules still import. New code should read from the spec.

COMPONENT_NAMES = _DEFAULT_SPEC.components
COMPONENT_ALIASES = _DEFAULT_SPEC.component_aliases
RH_SUBCOMPONENTS = set(_DEFAULT_SPEC.rh_subcomponents)
RH_WHOLE_JOINT = set(_DEFAULT_SPEC.rh_whole_joint)
PHOTO_TYPES = {"BOX", "PIN", "RH BOX", "RH PIN"}
VALID_DAMAGE_CODES = set(_DEFAULT_SPEC.damage_codes)
_DAMAGE_CANONICAL = _damage_canonical(_DEFAULT_SPEC)
VALID_LOCATIONS = set(_DEFAULT_SPEC.location_qualifiers)
_LOCATION_CANONICAL = _location_canonical(_DEFAULT_SPEC)
BOX_ONLY_LOCATIONS = set(_DEFAULT_SPEC.box_only_locations)
PIN_ONLY_LOCATIONS = set(_DEFAULT_SPEC.pin_only_locations)
DAMAGE_NAMES = _DEFAULT_SPEC.damage_names
LOCATION_NAMES = _DEFAULT_SPEC.location_names
_COMPONENT_LOOKUP = _component_lookup(_DEFAULT_SPEC)

# write order from the standard, same for HMF and FT-H
COMPONENT_ORDER = ["H1", "H2", "C", "K", "B", "MT", "LP", "RH"]

IW_OW_NAMES = {
    "IW": "inner wall",
    "OW": "outer wall",
}

CONDITION_NAMES = {
    0: "Missing (component not present)",
    1: "None, fit for use",
    2: "Slight, fit for use",
    3: "Moderate, fit for use",
    4: "Significant, repair onboard",
    5: "Severe, fail, shore repair",
}


# --- Public helpers ---

def resolve_component(code, spec=None):
    """Canonical component code, any case ("rg" -> "BM"). Unknown codes come back as-is."""
    if not code:
        return code
    s = _resolved_spec(spec)
    return _component_lookup(s).get(code.upper(), code)


# --- Parsing ---

# COMPONENT-CONDITION, then optionally # and the damage block
_FINDING_RE = re.compile(
    r"^\s*"
    r"([A-Za-z]+\d*)"       # component
    r"\s*-\s*"
    r"(\d|[Nn]/?[Aa])"       # condition digit, or NA / N/A (component not installed)
    r"(?:\s*#\s*(.*))?"      # optional # and damage block
    r"\s*$"
)


# Fancy dashes that autocorrect and the vision model sometimes give us instead of "-".
# We swap them only in the copy we match on, raw_text keeps the original.
_DASH_VARIANTS = "\u2010\u2011\u2012\u2013\u2014\u2212"  # ‐‑‒–—−


def _normalize_dashes(text: str) -> str:
    """Turn any Unicode dash into "-"."""
    for ch in _DASH_VARIANTS:
        if ch in text:
            text = text.replace(ch, "-")
    return text


def parse_finding(line, spec=None):
    """Parse one finding line. A line we can't parse comes back with a warning and no clauses."""
    s = _resolved_spec(spec)
    raw = line.strip()

    normalized = _normalize_dashes(raw)

    # A \n means the painted line wrapped in the photo, inspectors don't write
    # multi-line findings. Before "3#" it's a clause break, so make it "; ".
    # Anything else (like a wrapped zone list) just becomes a space.
    had_newline = "\n" in normalized
    if had_newline:
        normalized = re.sub(
            r"\n\s*(?=\d+#)",  # newline before a clause condition
            "; ",
            normalized,
        )
        normalized = normalized.replace("\n", " ")
    if re.search(r"\s{2,}", normalized):
        normalized = " ".join(normalized.split())

    m = _FINDING_RE.match(normalized)
    if not m:
        # A bare "MT-" / "MT" is kept so the MAINTUBE notes can show the baseline line.
        # Other bare markers are just unparseable.
        bare = re.match(r"^([A-Za-z][A-Za-z0-9]*)\s*-?\s*#?$", normalized)
        if bare and resolve_component(bare.group(1), s) == "MT":
            mt_empty = Finding(component="MT", condition=None, raw_text=raw)
            mt_empty._empty_mt_marker = True
            return mt_empty
        return Finding(
            component="",
            raw_text=raw,
            warnings=[f"Could not parse finding line: {raw!r}"],
        )

    comp_raw, cond_str, damage_block = m.groups()
    # RG resolves to BM (same cells), but the notes should still say "Riser Guard"
    is_riser_guard = comp_raw.strip().upper() == "RG"
    component = resolve_component(comp_raw, s)

    warnings = []
    # unknown component: keep the finding, but it won't land in any cell
    if component and component not in s.components:
        warnings.append(
            f"Unknown component code: {comp_raw!r} "
            f"(not in {s.name} vocabulary); finding kept but will not "
            f"route to any cells."
        )
    if had_newline:
        warnings.append(
            "raw_text contained a line break; collapsed to a single line "
            "for parsing — verify against the photo."
        )
    not_installed = False
    if cond_str and cond_str.upper().replace("/", "") == "NA":
        # NA = not installed: no condition, the notes say "not installed", cell stays blank
        condition = None
        not_installed = True
    else:
        try:
            condition = int(cond_str)
            if not 0 <= condition <= 5:
                warnings.append(f"Condition {condition} out of range 0-5")
        except ValueError:
            condition = None
            warnings.append(f"Bad condition digit: {cond_str!r}")

    clauses = []
    if damage_block:
        semicolon_pieces = damage_block.split(";")
        all_pieces = []
        for piece in semicolon_pieces:
            all_pieces.extend(_split_comma_separated_clauses(piece, warnings, s))

        for clause_text in all_pieces:
            clause_text = clause_text.strip()
            if not clause_text:
                continue
            clause, clause_warnings = _parse_clause(clause_text, s)
            if clause is not None:
                clauses.append(clause)
            warnings.extend(clause_warnings)

    # condition-only finding (K-2#)
    if not clauses:
        clauses = [DamageClause(condition=condition, damage="")]

    # a clause without its own condition takes the previous one
    prev_cond = condition
    for clause in clauses:
        if clause.condition is None:
            clause.condition = prev_cond
        prev_cond = clause.condition

    # worst condition wins
    all_conds = [c.condition for c in clauses if c.condition is not None]
    derived_cond = max(all_conds) if all_conds else condition

    finding = Finding(
        component=component,
        condition=derived_cond,
        clauses=clauses,
        raw_text=raw,
        warnings=warnings,
    )
    finding._not_installed = not_installed
    # set again on every parse, including reloads from disk
    if is_riser_guard:
        finding._is_riser_guard = True
    return finding


# A comma before one of these starts a new clause instead of another zone.
# Built from the spec's damage codes, plus a few common misreads.
_CLAUSE_BOUNDARY_OCR_VARIANTS = {"GJ", "Pt", "G5", "CS"}
_CLAUSE_BOUNDARY_CACHE = {}


def _clause_boundary_upper(spec):
    """Uppercase tokens that start a new clause after a comma."""
    key = id(spec)
    cached = _CLAUSE_BOUNDARY_CACHE.get(key)
    if cached is None:
        cached = (
            {t.upper() for t in spec.damage_codes}
            | _CLAUSE_BOUNDARY_OCR_VARIANTS
        )
        _CLAUSE_BOUNDARY_CACHE[key] = cached
    return cached


# still imported directly in places
_CLAUSE_BOUNDARY_UPPER = _clause_boundary_upper(_DEFAULT_SPEC)


def _split_comma_separated_clauses(piece: str, warnings: list, spec=None) -> list:
    """Split on commas that start a new damage clause, keep zone commas. "GS A,B, MD C" -> ["GS A,B", " MD C"]"""
    s = _resolved_spec(spec)
    boundary = _clause_boundary_upper(s)
    result = []
    current = []
    tokens = piece.replace(",", " , ").split()
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == ",":
            next_tok = tokens[i + 1] if i + 1 < len(tokens) else None
            if next_tok and next_tok.upper() in boundary:
                warnings.append(
                    f"Treated comma before {next_tok!r} as a clause separator."
                )
                if current:
                    result.append(" ".join(current))
                current = []
                i += 1
                continue
            if current:
                current[-1] = current[-1] + ","
            i += 1
            continue
        current.append(tok)
        i += 1
    if current:
        result.append(" ".join(current))
    if not result:
        result = [piece]
    return result


def _parse_clause(text: str, spec=None):
    """Parse "[CONDITION#] DAMAGE [LOCATION [IW|OW]] [ZONES] [<note>]". Returns (clause or None, warnings)."""
    s = _resolved_spec(spec)
    damage_canonical = _damage_canonical(s)
    location_canonical = _location_canonical(s)
    valid_damage = s.damage_codes
    valid_locations = s.location_qualifiers

    warnings = []

    note = ""
    note_match = re.search(r"<([^>]*)>\s*$", text)
    if note_match:
        note = note_match.group(1).strip()
        text = text[:note_match.start()].strip()

    # None means it inherits later in parse_finding
    clause_condition = None

    tokens = text.split()
    if not tokens:
        # note-only clause like "K-2# <handling marks>", keep the note
        if note:
            return (
                DamageClause(
                    damage="", condition=clause_condition,
                    note=note,
                ),
                warnings,
            )
        return None, ["Empty damage clause"]

    # clause condition prefix: "4#", "4#MD", "4 #"
    first = tokens[0]

    m = re.match(r"^(\d)#(.+)$", first)
    if m:
        clause_condition = int(m.group(1))
        tokens[0] = m.group(2)
    elif re.match(r"^\d#$", first):
        clause_condition = int(first[0])
        tokens = tokens[1:]
        if not tokens:
            # "5# <STRIPPED>": a note with its own condition
            if note:
                return (
                    DamageClause(damage="", condition=clause_condition, note=note),
                    warnings,
                )
            return None, [f"Clause condition {clause_condition}# with no damage code"]
    elif len(first) == 1 and first.isdigit() and len(tokens) > 1 and tokens[1] == "#":
        clause_condition = int(first)
        tokens = tokens[2:]
        if not tokens:
            if note:
                return (
                    DamageClause(damage="", condition=clause_condition, note=note),
                    warnings,
                )
            return None, [f"Clause condition {clause_condition}# with no damage code"]

    damage = tokens[0]
    rest = tokens[1:]

    # fix case: PIT -> Pit, cor -> Cor
    damage = damage_canonical.get(damage.upper(), damage)

    # split stuck-together damage+zones: PITA -> PIT A, SCORBC -> SCOR B,C
    if damage not in valid_damage:
        damage_upper = damage.upper()
        # longest codes first (SCOR before S)
        for code_upper in sorted(damage_canonical.keys(), key=len, reverse=True):
            if damage_upper.startswith(code_upper) and len(damage_upper) > len(code_upper):
                suffix = damage_upper[len(code_upper):]
                if all(ch in "ABCD," for ch in suffix):
                    damage = damage_canonical[code_upper]
                    zones_str = ",".join(ch for ch in suffix if ch in "ABCD")
                    rest.insert(0, zones_str)
                    break
        # same for locations: PITSG -> PIT SG, CORLE -> COR LE
        if damage not in valid_damage:
            for code_upper in sorted(damage_canonical.keys(), key=len, reverse=True):
                if damage_upper.startswith(code_upper) and len(damage_upper) > len(code_upper):
                    suffix = damage_upper[len(code_upper):]
                    if suffix in location_canonical:
                        damage = damage_canonical[code_upper]
                        rest.insert(0, location_canonical[suffix])
                        break

    if damage not in valid_damage:
        warnings.append(f"Unknown damage code: {damage!r}")

    location = None
    iw_ow = None
    if rest:
        rest[0] = location_canonical.get(rest[0].upper(), rest[0])
    if rest and rest[0] in valid_locations:
        location = rest.pop(0)
        if rest:
            rest[0] = rest[0].upper()
        if location == "SG" and rest and rest[0] in ("IW", "OW"):
            iw_ow = rest.pop(0)
        elif location == "SG":
            # The standard says SG needs IW or OW. Without it we route to all SG
            # zones, which is usually right but might hide a missed mark.
            warnings.append(
                "SG without IW/OW annotation; routing to all SG zones — "
                "verify against the photo whether inner or outer wall was meant."
            )
        elif rest and rest[0] in ("IW", "OW"):
            stray = rest.pop(0)
            warnings.append(
                f"{stray} annotation only valid after SG, got after {location}; ignored"
            )

    zones = []
    for tok in rest:
        for piece in tok.split(","):
            piece = piece.strip().upper()
            if not piece:
                continue
            for ch in piece:
                if ch in ("A", "B", "C", "D"):
                    zones.append(ch)
                else:
                    warnings.append(f"Unrecognized zone token: {piece!r}")
                    break

    seen = set()
    deduped = []
    for z in zones:
        if z not in seen:
            seen.add(z)
            deduped.append(z)

    return (
        DamageClause(
            damage=damage, location=location, iw_ow=iw_ow,
            zones=deduped, condition=clause_condition, note=note,
        ),
        warnings,
    )


# --- Photo type ---

def parse_photo_type(line: str):
    """'BOX', 'PIN', 'RH BOX', 'RH PIN', 'RH' or None. Takes 'RH-BOX', 'RHBOX' and so on."""
    clean = line.strip().upper()
    clean = clean.replace("-", " ")
    clean = " ".join(clean.split())

    if clean == "BOX":
        return "BOX"
    if clean == "PIN":
        return "PIN"
    if clean in ("RH BOX", "RHBOX"):
        return "RH BOX"
    if clean in ("RH PIN", "RHPIN"):
        return "RH PIN"
    if clean == "RH":
        return "RH"
    return None


# --- RFID ---

_RFID_RE = re.compile(r"^\s*RFID\s*[-:\s]*\s*(.+?)\s*$", re.IGNORECASE)


def parse_rfid(line: str):
    """True if the RFID is there, False if missing, None if it's not an RFID line."""
    m = _RFID_RE.match(line)
    if not m:
        return None
    marker = m.group(1).strip().lower()
    if marker in ("✓", "check", "present", "yes", "y", "ok"):
        return True
    if marker in ("x", "missing", "absent", "none", "no", "n", "0"):
        return False
    return None


# --- Notes text ---

def _join_zones_prose(zones) -> str:
    """'zone B', 'zones B and C', 'zones B, C and D', or ''."""
    zs = list(zones)
    if not zs:
        return ""
    if len(zs) == 1:
        return f"zone {zs[0]}"
    if len(zs) == 2:
        return f"zones {zs[0]} and {zs[1]}"
    return "zones " + ", ".join(zs[:-1]) + f" and {zs[-1]}"


def describe_clause(clause: DamageClause, spec=None) -> str:
    """One clause in plain English: "{damage} found[ on the {location} ({wall})][ in {zones}]".

    Just the damage name if there's no location or zones. Notes go in brackets at the end.
    """
    s = _resolved_spec(spec)
    dname = s.damage_names.get(clause.damage, clause.damage)

    loc_part = ""
    if clause.location:
        lname = s.location_names.get(clause.location, clause.location)
        loc_part = f" on the {lname}"
        if clause.iw_ow:
            iw_name = IW_OW_NAMES.get(clause.iw_ow, clause.iw_ow)
            loc_part += f" ({iw_name})"

    zone_part = ""
    if clause.zones:
        zone_part = f" in {_join_zones_prose(clause.zones)}"

    # no "found" when there's nothing after it
    if loc_part or zone_part:
        text = f"{dname} found{loc_part}{zone_part}"
    else:
        text = dname

    if clause.note:
        text += f" ({_lower_note(clause.note)})"
    return text


# Standard wording added to a clean condition 1 or 2 line (no damage, no notes),
# so the cell doesn't just say "Condition 2". fill.py uses it for MT/RH too.
_DEFAULT_FIT_PHRASE = (
    "This subcomponent was found fit for its intended service "
    "at the time of the inspection."
)


def _lower_note(note: str) -> str:
    """Lower-case a note, they're often typed in caps. _cap_first fixes the line start."""
    return (note or "").strip().lower()


def _cap_first(text: str) -> str:
    """Capitalise the first letter after "Condition X: " on each line. Lines with no colon are left alone."""
    out = []
    for line in text.split("\n"):
        idx = line.find(": ")
        if idx != -1:
            j = idx + 2
            while j < len(line) and not line[j].isalpha():
                j += 1
            if j < len(line) and line[j].islower():
                line = line[:j] + line[j].upper() + line[j + 1:]
        out.append(line)
    return "\n".join(out)


def render_finding_lines(finding: Finding, prefix: str = "", spec=None,
                         clause_renderer=None) -> list:
    """A finding's notes lines as (condition, text), worst first.

    The condition is there so callers can sort lines from several findings in one cell.
    `clause_renderer` swaps out describe_clause (Seal Sub uses its own for the LE -> zone D rule).
    """
    s = _resolved_spec(spec)
    if clause_renderer is None:
        clause_renderer = describe_clause
    cond = finding.condition if finding.condition is not None else "?"
    _ord = cond if isinstance(cond, int) else 0

    # these prefixes override the one passed in
    suppress_slick_clause = False
    if getattr(finding, "_is_riser_guard", False):
        prefix = "Riser Guard, no buoyancy"
    elif any(c.damage == "Slick" for c in finding.clauses):
        prefix = "Slick Joint, no buoyancy"
        suppress_slick_clause = True

    if getattr(finding, "_not_installed", False):
        lead = f"{prefix} - " if prefix else ""
        return [(_ord, _cap_first(
            f"{lead}This component was not installed at the time of the inspection."
        ))]

    if cond == 0:
        if prefix:
            return [(5, _cap_first(f"Condition 5: {prefix} - component is missing"))]
        return [(5, _cap_first("Condition 5: component is missing"))]

    damage_clauses = [c for c in finding.clauses if c.damage]
    if suppress_slick_clause:
        damage_clauses = [c for c in damage_clauses if c.damage != "Slick"]
    # note-only clauses get their own line at their own condition, like damage clauses
    note_only_clauses = [c for c in finding.clauses if not c.damage and c.note]

    # condition only, no damage and no notes
    if not damage_clauses and not note_only_clauses:
        if prefix:
            base = f"Condition {cond}: {prefix}"
        else:
            base = f"Condition {cond}"
        is_clean_baseline = (cond in (1, 2) and len(finding.clauses) <= 1)
        if is_clean_baseline:
            sep = " - " if prefix else ": "
            base += f"{sep}{_DEFAULT_FIT_PHRASE}"
        return [(_ord, _cap_first(base))]

    lines = []
    # one line per damage clause
    for c in sorted(damage_clauses, key=lambda c: -(c.condition or 0)):
        c_cond = c.condition if c.condition is not None else "?"
        if prefix:
            text = f"Condition {c_cond}: {prefix} - {clause_renderer(c, s)}"
        else:
            text = f"Condition {c_cond}: {clause_renderer(c, s)}"
        lines.append([c.condition or 0, text])
    # one line per note-only clause
    for c in note_only_clauses:
        c_cond = c.condition if c.condition is not None else "?"
        note_txt = _lower_note(c.note)
        if prefix:
            text = f"Condition {c_cond}: {prefix} - {note_txt}"
        else:
            text = f"Condition {c_cond}: {note_txt}"
        lines.append([c.condition or 0, text])

    # worst first
    lines.sort(key=lambda t: -t[0])
    return [(cc, _cap_first(tx)) for cc, tx in lines]


def describe_finding(finding: Finding, prefix: str = "", spec=None) -> str:
    """render_finding_lines joined into one notes string."""
    return "\n".join(
        text for _cond, text in render_finding_lines(finding, prefix=prefix, spec=spec)
    )


def _collect_condition_only_notes(finding: Finding) -> str:
    """Notes from note-only clauses (like <ORIENTATION>), joined with "; "."""
    notes = [c.note for c in finding.clauses if not c.damage and c.note]
    return "; ".join(notes)