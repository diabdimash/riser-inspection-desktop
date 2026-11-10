"""ModelSpec: everything about notation that differs between riser models.

Vocabulary, aliases, side rules, zone clamps, RH parts, expected components
and the vision prompt. notation.py, fill.py and extraction.py take a spec
instead of hardcoding any of it.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelSpec:
    """Per-model vocabulary, rules and prompt. Frozen so threads can share it."""

    name: str
    """Short name used as the model code: 'HMF', 'FTH', 'MR6'."""

    # --- Vocabulary ---

    components: dict = field(default_factory=dict)
    """Canonical component code → human-readable name.
    Example: {'MT': 'Main Tube', 'H1': 'Hydraulic Line 1', ...}"""

    component_aliases: dict = field(default_factory=dict)
    """Inspector shorthand → canonical code. Case-insensitive lookup.
    Example: {'CHOKE': 'C', 'AS': 'LC', 'RG': 'BM'}"""

    damage_codes: frozenset = field(default_factory=frozenset)
    """Canonical damage codes (preserved case as stored).
    Example: {'GS', 'Scor', 'Gal', 'MD', 'Cor', 'Pit', 'TD', 'REPLACE', 'Slick'}"""

    damage_names: dict = field(default_factory=dict)
    """Damage code → readable description.
    Example: {'Pit': 'pitting', 'Cor': 'corrosion', ...}"""

    location_qualifiers: frozenset = field(default_factory=frozenset)
    """Valid location qualifiers. Example: {'SG', 'TB', 'LE'}"""

    location_names: dict = field(default_factory=dict)
    """Location code → readable name. Example: {'SG': 'seal groove', ...}"""

    # --- Side restrictions ---

    box_only_locations: frozenset = field(default_factory=frozenset)
    """Locations valid only on Box photos. Example: {'SG', 'TB'}"""

    pin_only_locations: frozenset = field(default_factory=frozenset)
    """Locations valid only on Pin photos. Example: {'DPG'} on FT-H."""

    pin_only_damage: frozenset = field(default_factory=frozenset)
    """Damage codes valid only on Pin photos. Example: {'TD'}"""

    box_only_components: frozenset = field(default_factory=frozenset)
    """RH sub-components only allowed on RH BOX photos, e.g. {'RW'} (Retaining Washer).
    On the wrong side build_rh_side_fill drops them with a warning."""

    pin_only_components: frozenset = field(default_factory=frozenset)
    """RH sub-components only allowed on RH PIN photos, e.g. {'TI', 'SL'} (Threaded Inserts, Spirolox).
    On the wrong side build_rh_side_fill drops them with a warning."""

    # --- Zone clamping: these tags force the zones whatever was written (LE -> C, TD -> A) ---

    location_zone_clamps: dict = field(default_factory=dict)
    """Location → forced zone list. Example: {'LE': ['C']}"""

    damage_zone_clamps: dict = field(default_factory=dict)
    """Damage code → forced zone list. Example: {'TD': ['A']}"""

    # --- RH composition ---

    rh_subcomponents: frozenset = field(default_factory=frozenset)
    """Components that aggregate into the side sheet's RH row.
    Example: {'TI', 'SL', 'ARK', 'TC', 'LC'}"""

    rh_subcomponent_names: dict = field(default_factory=dict)
    """RH sub-component code → readable name.
    Example: {'TI': 'Threaded Inserts', 'SL': 'Spirolox', ...}"""

    rh_whole_joint: frozenset = field(default_factory=frozenset)
    """Whole-joint RH components (BM, EC, RG). Routed to MAIN TUBE sheet."""

    # --- Expected components per photo type ---

    expected_components: dict = field(default_factory=dict)
    """Photo type → set of components expected on that photo.
    Example: {'BOX': {'H1', 'H2', 'C', 'K', 'B', 'MT', 'LP'}, ...}
    The extraction layer warns if any expected component is missing."""

    # --- Vision prompt ---

    vision_prompt: str = ""
    """The full prompt sent to the vision model for this joint type."""

    def is_valid_zone(self, zone: str) -> bool:
        """Zones A to D."""
        return zone in {"A", "B", "C", "D"}