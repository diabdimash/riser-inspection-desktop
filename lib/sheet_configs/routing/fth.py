
"""FT-H routing matrices. Copied from HMF, with these differences:

DPG (Pin only) routes like LE for now, until there's a real DPG spec.
Box LP is all NA because the FT-H Box sheet has no LP section, so those
clauses get rejected with a warning. Edit FT-H changes here only.
"""

ALL = "__ALL__"
NA = "__NA__"


# Box End - line components (C, K, H1, H2, B), same as HMF
# Sub-fields: wall, sg_pit, sg_scor (A/B/C/D)
ROUTING_BOX_LINE = {
    ("GS",   None): ["wall"],
    ("GS",   "LE"): ["wall"],
    ("GS",   "SG"): ["sg_scor"],
    ("GS",   "TB"): ["wall"],
    ("Scor", None): ALL,
    ("Scor", "LE"): ["wall"],
    ("Scor", "SG"): ["sg_scor"],
    ("Scor", "TB"): ["wall"],
    ("Gal",  None): ["wall"],
    ("Gal",  "LE"): ["wall"],
    ("Gal",  "SG"): ["sg_scor"],
    ("Gal",  "TB"): ["wall"],
    ("MD",   None): ALL,
    ("MD",   "LE"): ["wall"],
    ("MD",   "SG"): ["sg_scor"],
    ("MD",   "TB"): ["wall"],
    ("Cor",  None): ["wall"],
    ("Cor",  "LE"): ["wall"],
    ("Cor",  "SG"): ["sg_pit"],
    ("Cor",  "TB"): ["wall"],
    ("Pit",  None): ALL,
    ("Pit",  "LE"): ["wall"],
    ("Pit",  "SG"): ["sg_pit"],
    ("Pit",  "TB"): ["wall"],
    ("HP",   None): ["wall"],
    ("HP",   "LE"): ["wall"],
    ("HP",   "SG"): ["sg_scor"],
    ("HP",   "TB"): ["wall"],
}

# Box End - Main Tube (MT), same as HMF
# Sub-fields: wall, isf_pit, isf_scor (A only). SG and TB are always NA.
ROUTING_BOX_MT = {
    ("GS",   None): ["wall", "isf_scor"],
    ("GS",   "SG"): NA,
    ("GS",   "TB"): NA,
    ("GS",   "LE"): ["wall"],
    ("Scor", None): ["wall", "isf_scor"],
    ("Scor", "SG"): NA,
    ("Scor", "TB"): NA,
    ("Scor", "LE"): ["wall"],
    ("Gal",  None): ["wall", "isf_scor"],
    ("Gal",  "SG"): NA,
    ("Gal",  "TB"): NA,
    ("Gal",  "LE"): ["wall"],
    ("MD",   None): ["wall", "isf_scor"],
    ("MD",   "SG"): NA,
    ("MD",   "TB"): NA,
    ("MD",   "LE"): ["wall"],
    ("Cor",  None): ["wall", "isf_pit"],
    ("Cor",  "SG"): NA,
    ("Cor",  "TB"): NA,
    ("Cor",  "LE"): ["wall"],
    ("Pit",  None): ["wall", "isf_pit"],
    ("Pit",  "SG"): NA,
    ("Pit",  "TB"): NA,
    ("Pit",  "LE"): ["wall"],
    ("HP",   None): ["wall", "isf_scor"],
    ("HP",   "LE"): ["wall"],
    ("HP",   "SG"): NA,
    ("HP",   "TB"): NA,
}

# Pin End - line components (C, K, H1, H2, B)
# Sub-fields: wall, isf_pit, isf_scor (A/B/C)
# Per the standard LE only fills wall. DPG is MT-only, so it's NA here.
ROUTING_PIN_LINE = {
    ("GS",   None): ["wall", "isf_scor"],
    ("GS",   "LE"): ["wall"],
    ("GS",   "DPG"): NA,                     # DPG is MT-only, NA on Pin line
    ("Scor", None): ["wall", "isf_scor"],
    ("Scor", "LE"): ["wall"],
    ("Scor", "DPG"): NA,
    ("Gal",  None): ["wall", "isf_scor"],
    ("Gal",  "LE"): ["wall"],
    ("Gal",  "DPG"): NA,
    ("MD",   None): ["wall", "isf_scor"],
    ("MD",   "LE"): ["wall"],
    ("MD",   "DPG"): NA,
    ("Cor",  None): ["wall", "isf_pit"],
    ("Cor",  "LE"): ["wall"],
    ("Cor",  "DPG"): NA,
    ("Pit",  None): ["wall", "isf_pit"],
    ("Pit",  "LE"): ["wall"],
    ("Pit",  "DPG"): NA,
    ("TD",   None): ["wall"],
    ("TD",   "LE"): NA,
    ("TD",   "DPG"): NA,
    ("HP",   None): ["wall"],
    ("HP",   "LE"): ["wall"],
    ("HP",   "DPG"): NA,
}

# Pin End - Main Tube (MT)
# Sub-fields: wall, isf_pit, isf_scor, ltp_pit, ltp_scor (A only)
# LE and DPG only fill wall. TD is NA: on FT-H it's only valid on Pin lines.
ROUTING_PIN_MT = {
    ("GS",   None): ["wall", "isf_scor"],
    ("GS",   "LE"): ["wall"],
    ("GS",   "DPG"): ["wall"],               # DPG routes like LE for now
    ("Scor", None): ["wall", "isf_scor"],
    ("Scor", "LE"): ["wall"],
    ("Scor", "DPG"): ["wall"],
    ("Gal",  None): ["wall", "isf_scor"],
    ("Gal",  "LE"): ["wall"],
    ("Gal",  "DPG"): ["wall"],
    ("MD",   None): ["wall", "isf_scor"],
    ("MD",   "LE"): ["wall"],
    ("MD",   "DPG"): ["wall"],
    ("Cor",  None): ["wall", "isf_pit"],
    ("Cor",  "LE"): ["wall"],
    ("Cor",  "DPG"): ["wall"],
    ("Pit",  None): ["wall", "isf_pit"],
    ("Pit",  "LE"): ["wall"],
    ("Pit",  "DPG"): ["wall"],
    ("TD",   None): NA,                      # TD is Pin-LINE only on FT-H
    ("TD",   "LE"): NA,
    ("TD",   "DPG"): NA,
    ("HP",   None): ["wall", "isf_pit"],
    ("HP",   "LE"): ["wall"],
    ("HP",   "DPG"): NA,
}

# Box End - Lifting Tool Profile (LP): all NA, FT-H Box has no LP section
ROUTING_BOX_LP = {
    ("GS",   None): NA,
    ("GS",   "LE"): NA,
    ("GS",   "SG"): NA,
    ("GS",   "TB"): NA,
    ("Scor", None): NA,
    ("Scor", "LE"): NA,
    ("Scor", "SG"): NA,
    ("Scor", "TB"): NA,
    ("Gal",  None): NA,
    ("Gal",  "LE"): NA,
    ("Gal",  "SG"): NA,
    ("Gal",  "TB"): NA,
    ("MD",   None): NA,
    ("MD",   "LE"): NA,
    ("MD",   "SG"): NA,
    ("MD",   "TB"): NA,
    ("Cor",  None): NA,
    ("Cor",  "LE"): NA,
    ("Cor",  "SG"): NA,
    ("Cor",  "TB"): NA,
    ("Pit",  None): NA,
    ("Pit",  "LE"): NA,
    ("Pit",  "SG"): NA,
    ("Pit",  "TB"): NA,
    ("HP",   None): NA,
    ("HP",   "LE"): NA,
    ("HP",   "SG"): NA,
    ("HP",   "TB"): NA,
}

# Pin End - Lifting Tool Profile (LP), same as HMF plus DPG (routed like LE)
# Sub-fields: ltp_pit, ltp_scor (A only)
ROUTING_PIN_LP = {
    ("GS",   None): ["ltp_scor"],
    ("GS",   "LE"): NA,
    ("GS",   "DPG"): NA,                     # DPG matches LE behavior
    ("Scor", None): ["ltp_scor"],
    ("Scor", "LE"): NA,
    ("Scor", "DPG"): NA,
    ("Gal",  None): ["ltp_scor"],
    ("Gal",  "LE"): NA,
    ("Gal",  "DPG"): NA,
    ("MD",   None): ["ltp_scor"],
    ("MD",   "LE"): NA,
    ("MD",   "DPG"): NA,
    ("Cor",  None): ["ltp_pit"],
    ("Cor",  "LE"): NA,
    ("Cor",  "DPG"): NA,
    ("Pit",  None): ["ltp_pit"],
    ("Pit",  "LE"): NA,
    ("Pit",  "DPG"): NA,
    ("TD",   None): NA,
    ("TD",   "LE"): NA,
    ("TD",   "DPG"): NA,
    ("HP",   None): ["ltp_scor"],
    ("HP",   "LE"): NA,
    ("HP",   "DPG"): NA,
}


# Pin End - Seal Sub (SS)
# Fills the same cells as Pin MT; fill.py adds a "Seal Sub" prefix to the notes.
# DP is SS-only and only MD is valid on it. LE goes to zone A but the notes
# say "zone D", since inspectors call the SS lead edge D.
ROUTING_PIN_SS = {
    ("GS",   None): ["wall"],
    ("GS",   "LE"): ["wall"],
    ("GS",   "SG"): ["wall", "isf_scor"],
    ("GS",   "TB"): ["wall"],
    ("GS",   "DP"): NA,
    ("Scor", None): ["wall"],
    ("Scor", "LE"): ["wall"],
    ("Scor", "SG"): ["wall", "isf_scor"],
    ("Scor", "TB"): ["wall"],
    ("Scor", "DP"): NA,
    ("Gal",  None): ["wall"],
    ("Gal",  "LE"): ["wall"],
    ("Gal",  "SG"): ["wall", "isf_scor"],
    ("Gal",  "TB"): ["wall"],
    ("Gal",  "DP"): NA,
    ("MD",   None): ["wall"],
    ("MD",   "LE"): ["wall"],
    ("MD",   "SG"): ["wall", "isf_scor"],
    ("MD",   "TB"): ["wall"],
    ("MD",   "DP"): ["wall"],                # only MD is valid on DP
    ("Cor",  None): ["wall"],
    ("Cor",  "LE"): ["wall"],
    ("Cor",  "SG"): ["wall", "isf_pit"],
    ("Cor",  "TB"): ["wall"],
    ("Cor",  "DP"): NA,
    ("Pit",  None): ["wall"],
    ("Pit",  "LE"): ["wall"],
    ("Pit",  "SG"): ["wall", "isf_pit"],
    ("Pit",  "TB"): ["wall"],
    ("Pit",  "DP"): NA,
    ("HP",   None): ["wall"],
    ("HP",   "LE"): ["wall"],
    ("HP",   "SG"): ["wall", "isf_scor"],
    ("HP",   "TB"): ["wall"],
    ("HP",   "DP"): NA,
}