"""FT-H spec (Flange Trans-Hub joints). Mostly HMF grammar, except:

Box lines have 4 zones (A-D) on Wall and Seal Groove, Pin lines keep 3,
MT has only zone A, Box has no LP, and DPG is a Pin qualifier. Vocabulary
comes from shared.py; only the prompt builds on hmf.py. DPG is a placeholder
(Pin-only, forced to zone A) until we get the real spec.
"""

from . import shared
from . import hmf as _hmf
from .base import ModelSpec


# --- Vision prompt (FT-H) ---
# HMF prompt plus FT-H notes at the end, so they win over anything above

_FTH_DELTA = """
FT-H MODEL — DIFFERENCES FROM THE HMF NOTATION ABOVE:

  ZONES on FT-H Box line components:
    Box line components (C, H1, H2, K, B) have FOUR zones on Wall
    Conditions and Seal Groove sub-fields: A, B, C, D. The sheet labels
    them differently (Wall: A/B1/B2/C; SG: A/B/C1/C2), but the inspector
    writes A, B, C, D in order. Recognize "D" as a valid zone letter.

  ZONES on FT-H Pin line components:
    Unchanged from HMF — A, B, C only.

  ZONES on FT-H Main Tube (both sides):
    Only zone A is recorded. Inspectors typically omit the zone letter
    on MT findings; if they write zones B/C/D the system will warn that
    those zones don't exist on FT-H MT.

  LIFTING TOOL PROFILE (LP):
    LP findings only appear on PIN photos for FT-H. There is no LP
    section on the FT-H Box Main Tube. If you see what looks like an LP
    finding on a Box photo, transcribe it anyway and let the routing
    layer drop it with a warning — don't suppress findings yourself.

  DPG (Dowel Pin Groove) — Pin-side location qualifier:
    DPG is analogous to LE. It is valid only on PIN photos. When DPG
    appears, treat its routing similarly to LE for now (zone A).
    Example: MT-3# Pit DPG A
    Preserve DPG in the location field of the clause.

  SS (Seal Sub) — PIN-only pseudo-component:
    SS is a sub-component of the Main Tube on the PIN side ONLY. It's
    a sister to LP: inspectors write SS findings on their own line, and
    they contribute to the same Main Tube sheet as MT and LP findings.
    Read SS markers exactly as written — the routing layer handles
    placement.
    Examples:
      SS-3# Pit            -> Seal Sub, condition 3, pitting (no zone/loc)
      SS-3# Pit LE         -> SS pitting at the SS lead edge
      SS-3# Pit SG B       -> SS pitting on seal groove, zone B
      SS-4# MD DP          -> SS mechanical damage at the dowel pin
      SS-2# <handling>     -> SS condition only, with note
    Do NOT confuse SS with SL (Spirolox) — SL is an RH photo
    sub-component; SS only appears on PIN photos.

  DP (Dowel Pin) — PIN-side SS-only location qualifier:
    DP is a NEW location qualifier valid ONLY when paired with SS
    findings on the Pin side. Do not confuse DP with DPG:
      DPG = Dowel Pin GROOVE — valid on MT findings (e.g. MT-3# Pit DPG)
      DP  = Dowel Pin        — valid ONLY on SS findings (e.g. SS-4# MD DP)
    If you see DP on any component other than SS (e.g. MT-3# Pit DP or
    K-3# Cor DP), the inspector probably meant DPG — transcribe DP
    verbatim and the system will warn at routing time.

The other HMF rules (grammar, damage codes, RFID, SL/ARK, BM/RG/Slick)
apply unchanged to FT-H.
"""


_FTH_EXTRACTION_PROMPT = _hmf._HMF_EXTRACTION_PROMPT + _FTH_DELTA


# --- Components ---
# copied so FT-H additions don't leak into the shared dicts

_FTH_COMPONENTS = dict(shared.BASE_COMPONENTS)
# SS: Pin-only, like LP. Fills the same MT cells, with a "Seal Sub" prefix in notes.
_FTH_COMPONENTS["SS"] = "Seal Sub"

_FTH_COMPONENT_ALIASES = dict(shared.BASE_COMPONENT_ALIASES)


# --- Damage codes ---

_FTH_DAMAGE_CODES = shared.DAMAGE_CODES
_FTH_DAMAGE_NAMES = shared.DAMAGE_NAMES


# --- Location qualifiers: base plus DPG (Pin MT) and DP (Pin SS only) ---
# easy to mix up; fill rejects DP on anything but SS with a warning

_FTH_LOCATION_QUALIFIERS = frozenset(
    set(shared.BASE_LOCATION_QUALIFIERS) | {"DPG", "DP"}
)

_FTH_LOCATION_NAMES = dict(shared.BASE_LOCATION_NAMES)
_FTH_LOCATION_NAMES["DPG"] = "dowel pin groove"
_FTH_LOCATION_NAMES["DP"] = "dowel pin"


# --- Zone clamps: DPG and DP go to zone A, the only MT/SS zone on FT-H ---

_FTH_LOCATION_ZONE_CLAMPS = dict(shared.BASE_LOCATION_ZONE_CLAMPS)
_FTH_LOCATION_ZONE_CLAMPS["DPG"] = ["A"]
_FTH_LOCATION_ZONE_CLAMPS["DP"] = ["A"]


# --- The spec ---

SPEC = ModelSpec(
    name="FTH",

    components=_FTH_COMPONENTS,
    component_aliases=_FTH_COMPONENT_ALIASES,

    damage_codes=_FTH_DAMAGE_CODES,
    damage_names=_FTH_DAMAGE_NAMES,

    location_qualifiers=_FTH_LOCATION_QUALIFIERS,
    location_names=_FTH_LOCATION_NAMES,

    # DP being SS-only is checked in fill, not here
    box_only_locations=shared.BOX_ONLY_LOCATIONS_BASE,
    pin_only_locations=frozenset({"DPG", "DP"}),
    pin_only_damage=shared.PIN_ONLY_DAMAGE,
    # Box has RW where Pin has TI, SL is Pin-only, ARK is on both
    # (folds into RW on Box, TI on Pin)
    box_only_components=frozenset({"RW"}),
    pin_only_components=frozenset({"TI", "SL"}),

    location_zone_clamps=_FTH_LOCATION_ZONE_CLAMPS,
    damage_zone_clamps=shared.DAMAGE_ZONE_CLAMPS,

    rh_subcomponents=shared.BASE_RH_SUBCOMPONENTS,
    rh_subcomponent_names=shared.BASE_RH_SUBCOMPONENT_NAMES,
    rh_whole_joint=shared.RH_WHOLE_JOINT,

    expected_components={
        # the FT-H Box template has no LP section, Pin does
        "BOX":    frozenset({"H1", "H2", "C", "K", "B", "MT"}),
        "PIN":    frozenset({"H1", "H2", "C", "K", "B", "MT", "LP"}),
        "RH BOX": frozenset({"RW", "ARK", "TC", "BM", "EC"}),
        "RH PIN": frozenset({"TI", "SL", "ARK", "TC", "LC", "BM", "EC"}),
    },

    vision_prompt=_FTH_EXTRACTION_PROMPT,
)