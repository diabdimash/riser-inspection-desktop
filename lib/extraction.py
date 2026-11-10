
"""Turns the vision model's answer for a riser photo into an Extraction.

Prompts live in lib/models/{hmf,fth}.py as spec.vision_prompt.
"""

import json
import re

from PIL import Image

from .domain import Extraction, Finding, DamageClause
from .models import get_spec
from .vision import VisionModelExtractor, VisionExtractor
from . import inspectors as inspector_registry


# kept for old imports, new code should pass model= to extract_from_image

EXTRACTION_PROMPT = get_spec("HMF").vision_prompt


# --- JSON -> domain objects ---

def _clause_from_json(raw: dict, spec, warnings: list = None) -> DamageClause:
    """Build a DamageClause from one clause dict in the model's JSON.

    Damage codes get their canonical case ("cor" -> "Cor") since later code
    compares them as strings. If `warnings` is given, we add the same sanity
    warnings the text parser would (e.g. SG without IW/OW).
    """
    from .notation import _damage_canonical
    damage_canonical = _damage_canonical(spec)

    damage = raw.get("damage") or raw.get("type") or ""
    location = raw.get("location")
    iw_ow = raw.get("iw_ow")
    zones = raw.get("zones", []) or []
    condition = raw.get("condition")
    note = raw.get("note", "") or ""

    if location == "":
        location = None
    if iw_ow == "":
        iw_ow = None

    if isinstance(damage, str) and damage:
        damage = damage_canonical.get(damage.upper(), damage)

    # same check as notation._parse_clause, so both paths warn the same way
    if warnings is not None and location == "SG" and not iw_ow:
        warnings.append(
            "SG without IW/OW annotation; routing to all SG zones — "
            "verify against the photo whether inner or outer wall was meant."
        )

    return DamageClause(
        damage=damage,
        location=location,
        iw_ow=iw_ow,
        zones=list(zones),
        condition=condition,
        note=note.strip(),
    )


_SIGNATURE_RE = re.compile(r"^[A-Za-z]{2,3}$")


def _resolve_signature(raw, warnings: list) -> str | None:
    """Return uppercase 2-3 letter initials from "DA" or "INSP-DA", or None.

    Bad formats are dropped with a warning. Unknown initials are kept but
    warned about. The caller warns about a missing signature.
    """
    if raw is None:
        return None
    if not isinstance(raw, str):
        warnings.append(
            f"Inspector signature is not a string: {raw!r}; ignored."
        )
        return None
    candidate = raw.strip()
    if not candidate:
        return None
    if candidate.upper().startswith("INSP-"):
        candidate = candidate[5:].strip()
    if not _SIGNATURE_RE.match(candidate):
        warnings.append(
            f"Inspector signature {raw!r} is not 2-3 letters; ignored."
        )
        return None
    initials = candidate.upper()
    if inspector_registry.lookup(initials) is None:
        warnings.append(
            f"Unknown inspector initials: {initials!r}. Signature kept "
            f"as-is — add the inspector to lib/inspectors.json to "
            f"resolve to a full name."
        )
    return initials


def _parse_finding(raw: dict, spec) -> Finding:
    """Build a Finding from one finding dict in the model's JSON.

    Conditions live on clauses; a clause without one inherits the previous
    clause's, and the finding gets the worst. "RG" becomes "BM" with
    _is_riser_guard set so the comment says "Riser Guard, no buoyancy".
    """
    from .notation import resolve_component
    s = spec

    clauses_raw = raw.get("clauses")
    if clauses_raw is None:
        clauses_raw = raw.get("damage", []) or []

    clause_warnings = []
    clauses = [
        _clause_from_json(c, s, warnings=clause_warnings)
        for c in clauses_raw if c
    ]

    # older answers put condition on the finding, use it as a fallback
    fallback_cond = raw.get("condition")

    # condition-only finding still needs one clause
    if not clauses and fallback_cond is not None:
        clauses = [DamageClause(condition=fallback_cond, damage="")]

    prev_cond = fallback_cond
    for clause in clauses:
        if clause.condition is None:
            clause.condition = prev_cond
        prev_cond = clause.condition

    all_conds = [c.condition for c in clauses if c.condition is not None]
    derived_cond = max(all_conds) if all_conds else fallback_cond

    raw_component = raw.get("component", "") or ""
    is_riser_guard = raw_component.strip().upper() == "RG"
    component = resolve_component(raw_component, s)

    # same check as notation.parse_finding
    finding_warnings = []
    if component and component not in s.components:
        finding_warnings.append(
            f"Unknown component code: {raw_component!r} "
            f"(not in {s.name} vocabulary); finding kept but will not "
            f"route to any cells."
        )

    finding_warnings.extend(clause_warnings)

    finding = Finding(
        component=component,
        condition=derived_cond,
        clauses=clauses,
        raw_text=raw.get("raw_text", ""),
        warnings=finding_warnings,
    )
    if is_riser_guard:
        finding._is_riser_guard = True
    return finding


# --- Main extraction ---

def extract_from_image(
    img: Image.Image,
    api_key: str,
    model: str,
    extractor: VisionExtractor = None,
) -> Extraction:
    """Run the vision model on a riser photo and return an Extraction.

    `model` ("HMF" or "FTH") is required so an FT-H project can't quietly get
    the HMF prompt. An unknown name falls back to HMF with a warning.
    Tests pass a fake `extractor` instead of hitting the network.
    """
    if not model:
        raise ValueError(
            "extract_from_image requires an explicit 'model' argument "
            "(e.g. 'HMF' or 'FTH'); pass the project's riser_model."
        )
    spec = get_spec(model)
    fallback_warnings = []
    if spec is None:
        fallback_warnings.append(
            f"Unknown model {model!r} in extract_from_image; using HMF prompt."
        )
        spec = get_spec("HMF")

    if extractor is None:
        extractor = VisionModelExtractor(api_key)

    text = extractor.extract(img, spec.vision_prompt)
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    data, parse_warnings = _robust_json_parse(text)
    if data is None:
        return Extraction(
            raw_json=text,
            warnings=fallback_warnings + parse_warnings,
        )

    findings = [_parse_finding(f, spec) for f in data.get("findings", [])]
    all_warnings = (
        fallback_warnings
        + (data.get("warnings", []) or [])
        + parse_warnings
    )

    # Signature should be in the top-level "signature" field, but sometimes
    # the model puts INSP-XX in findings. INSP is never a real finding.
    raw_signature = data.get("signature")

    real_findings = []
    inspector_findings = []
    for f in findings:
        if (f.component or "").upper() == "INSP":
            inspector_findings.append(f)
        else:
            real_findings.append(f)
    findings = real_findings

    if inspector_findings:
        # use it if top-level is missing; if both exist and disagree, top-level wins
        from_findings = None
        for f in inspector_findings:
            # "INSP-DA" -> "DA"
            candidate = (f.raw_text or "").strip()
            if candidate.upper().startswith("INSP-"):
                candidate = candidate[5:].strip()
            if candidate:
                from_findings = candidate
                break

        if raw_signature is None and from_findings:
            raw_signature = from_findings
            all_warnings.append(
                "Inspector signature found in findings array (vision "
                "model put it in the wrong field); recovered to the "
                "signature field."
            )
        elif (
            raw_signature is not None
            and from_findings
            and raw_signature.strip().upper() != from_findings.upper()
        ):
            all_warnings.append(
                f"Inspector signature appears twice with different "
                f"values: top-level {raw_signature!r} vs in-findings "
                f"{from_findings!r}; keeping the top-level value."
            )

    signature = _resolve_signature(raw_signature, all_warnings)

    if signature is None:
        all_warnings.append(
            "Photo has no inspector signature (INSP-XX paint-marker "
            "token). Adoption is incremental — older photos won't "
            "have it; add an inspector via the UI selector to attach "
            "one manually."
        )

    # warn about expected components the model didn't report (per model, e.g. FT-H Box has no LP)
    photo_type = (data.get("photo_type") or "").upper()
    expected = set(spec.expected_components.get(photo_type, frozenset()))
    if expected and findings:
        from .notation import resolve_component
        found_comps = set()
        for f in findings:
            resolved = resolve_component(f.component, spec)
            found_comps.add(resolved)
        missing = expected - found_comps
        if missing:
            missing_names = ", ".join(sorted(missing))
            all_warnings.append(
                f"Missing expected components for {photo_type}: {missing_names}. "
                f"Check the photo — the model may have missed them."
            )

    return Extraction(
        joint_number=data.get("joint_number"),
        rfid_present=data.get("rfid_present"),
        photo_type=data.get("photo_type"),
        signature=signature,
        findings=findings,
        warnings=all_warnings,
        raw_json=json.dumps(data, indent=2),
    )


# --- Tolerant JSON parsing (extra prose, trailing junk) ---

def _robust_json_parse(text: str):
    """Parse the model's response tolerantly. Returns (data, warnings)."""
    try:
        return json.loads(text), []
    except json.JSONDecodeError as e:
        first_error = str(e)

    # try decoding from the first '{'
    decoder = json.JSONDecoder()
    first_brace = text.find("{")
    if first_brace == -1:
        return None, [f"No JSON object found: {first_error}"]

    candidate = text[first_brace:]
    try:
        obj, end = decoder.raw_decode(candidate)
        trailing = candidate[end:].strip()
        return obj, [
            f"Extra content after JSON ({len(trailing)} chars); used first object only."
        ]
    except json.JSONDecodeError:
        pass

    # last try: cut at the last '}'
    last_brace = text.rfind("}")
    if last_brace != -1:
        trimmed = text[first_brace:last_brace + 1]
        try:
            return json.loads(trimmed), [
                "Trimmed extra content to extract JSON object."
            ]
        except json.JSONDecodeError:
            pass

    return None, [f"Failed to parse JSON: {first_error}"]