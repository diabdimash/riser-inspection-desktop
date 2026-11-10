"""Core data types. Condition lives on clauses; Finding.condition is just the worst of them.

    K-3# Pit SG IW B; 4# MD A,B  ->  two clauses, conditions 3 and 4
    K-2#                          ->  one clause, condition 2, no damage
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DamageClause:
    """One clause of a finding. damage="" means condition-only (e.g. K-2#)."""
    damage: str = ""
    location: Optional[str] = None
    iw_ow: Optional[str] = None
    zones: list = field(default_factory=list)
    condition: Optional[int] = None
    note: str = ""                      # free-text note from <...> brackets


@dataclass
class Finding:
    """One finding for one component. A condition-only finding (K-2#) has one clause with damage=""."""
    component: str = ""
    condition: Optional[int] = None     # derived: max of clause conditions
    clauses: list = field(default_factory=list)
    raw_text: str = ""
    warnings: list = field(default_factory=list)


@dataclass
class Extraction:
    """What the vision model read off one photo."""
    joint_number: Optional[str] = None
    rfid_present: Optional[bool] = None
    photo_type: Optional[str] = None
    # Inspector initials from an INSP-XX paint mark (2-3 letters), None if the
    # photo has none. lib/inspectors.py turns them into a full name.
    signature: Optional[str] = None
    findings: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    raw_json: str = ""


@dataclass
class FillResult:
    """build_fill output: cell coordinate -> value."""
    cell_values: dict
    warnings: list = field(default_factory=list)