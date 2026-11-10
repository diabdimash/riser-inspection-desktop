"""Notation vocabulary that's the same for every riser model.

Constants here are used as-is; the BASE_* ones are starting points that each
model adds to. If a change to HMF should also hit FT-H, it goes here. A new
model should still declare its own rh_subcomponents, expected_components and
pin_only_locations, since those are the ones that tend to differ.
"""


# --- Damage codes (same on every joint) ---

DAMAGE_CODES = frozenset({
    "GS", "Scor", "Gal", "MD", "Cor", "Pit", "TD", "HP", "REPLACE", "Slick",
})

DAMAGE_NAMES = {
    "GS":      "galling and scoring",
    "Scor":    "scoring",
    "Gal":     "galling",
    "Pit":     "pitting",
    "Cor":     "corrosion",
    "MD":      "mechanical damage",
    "TD":      "thread damage",
    "HP":      "heavy polishing",
    "REPLACE": "component needs to be replaced",
    "Slick":   "Slick Joint, no buoyancy",
}


# --- Side rules ---
# only the Pin has threads, so TD is Pin-only; SG and TB are Box features

PIN_ONLY_DAMAGE = frozenset({"TD"})
BOX_ONLY_LOCATIONS_BASE = frozenset({"SG", "TB"})


# --- Whole-joint RH items ---
# BM and EC show up on RH photos but describe the whole joint, so they go on the Main Tube sheet

RH_WHOLE_JOINT = frozenset({"BM", "EC"})


# --- Damage zone clamps ---
# overrides whatever zone was written; Pin thread damage is always zone A

DAMAGE_ZONE_CLAMPS = {
    "TD": ["A"],
}


# --- Base components (models add or override in their own file) ---

BASE_COMPONENTS = {
    # Line components (BOX/PIN photos)
    "MT": "Main Tube",
    "H1": "Hydraulic Line 1",
    "H2": "Hydraulic Line 2",
    "C":  "Choke Line",
    "K":  "Kill Line",
    "B":  "Booster (Mud Boost)",
    "LP": "Lifting Tool Profile",
    "FL": "Flange",
    "RH": "Riser Hardware",
    # RH sub-components
    "TI":  "Threaded Inserts",
    "RW":  "Retaining Washer",
    "SL":  "Spirolox",
    "ARK": "Anti-Rotation Key",
    "TC":  "Thrust Collar",
    "LC":  "Locking Collar",
    "AC":  "Aux Line Clamp",
    "BM":  "Buoyancy Module",
    "EC":  "External Coating",
}


# --- Base component aliases: shorthand, misspellings, old names ---
# a model without some component (e.g. no LC) should filter these

BASE_COMPONENT_ALIASES = {
    "CK":       "C",
    "Ch":       "C",
    "Choke":    "C",
    "Kill":     "K",
    "MB":       "B",
    "Boost":    "B",
    "Booster":  "B",
    "Maintube": "MT",
    "Main":     "MT",
    "LTP":      "LP",
    "LT":       "LP",
    "INS":      "TI",
    "AS":       "LC",       # old name: Adjustment Sleeves, now Locking Collar
    "RG":       "BM",       # Riser Guard routes to BM cells
    "SPIROLOX": "SL",
    "ARC":      "ARK",      # OCR misread
    "AR":       "ARK",      # shorthand
}


# --- Base location qualifiers ---
# SG and TB are Box-only, LE is Pin-only. FT-H adds DPG (Pin).

BASE_LOCATION_QUALIFIERS = frozenset({"SG", "TB", "LE"})

BASE_LOCATION_NAMES = {
    "SG": "seal groove",
    "TB": "through bore",
    "LE": "lead edge",
}


# --- Base location zone clamps ---
# the lead edge is zone C on a 3-zone Pin. FT-H adds DPG -> A.

BASE_LOCATION_ZONE_CLAMPS = {
    "LE": ["C"],
}


# --- Base RH parts ---
# each spec still declares its own rh_subcomponents, these are just a starting point

BASE_RH_SUBCOMPONENTS = frozenset({"TI", "RW", "SL", "ARK", "TC", "LC", "AC"})

BASE_RH_SUBCOMPONENT_NAMES = {
    "TI":  "Threaded Inserts",
    "RW":  "Retaining Washer",
    "SL":  "Spirolox",
    "ARK": "Anti-Rotation Key",
    "TC":  "Thrust Collar",
    "LC":  "Locking Collar",
    # AC is optional (only some joints, Box and Pin). It's graded like TC,
    # but kept out of expected_components so a missing one doesn't warn.
    "AC":  "Aux Line Clamp",
}


# No shared prompt body here yet. hmf.py has the full prompt and fth.py builds
# on it. Splitting out the common part means going through it paragraph by
# paragraph, TODO.