



"""Cell coordinates for the FT-H Box sheet (OPS-570-SF-1032 Rev 06).

Unlike HMF, lines have 4 zones (A-D) on Wall and SG, MT has only zone A
and there's no LP section. Section labels differ from HMF but route the same.
"""

CONFIG = {
    "model":         "FTH",
    "side":          "Box",
    "template_file": "FTH_BOX.xlsx",
    "sheet_name":    "BOX END",

    # we use A/B/C/D everywhere; Merit wants A/B1/B2/C for wall and A/B/C1/C2
    # for finish fields, so only the Merit payload builder translates
    "merit_zone_maps": {
        "wall":     {"A": "A", "B": "B1", "C": "B2", "D": "C"},
        "sg_pit":   {"A": "A", "B": "B",  "C": "C1", "D": "C2"},
        "sg_scor":  {"A": "A", "B": "B",  "C": "C1", "D": "C2"},
        "isf_pit":  {"A": "A", "B": "B",  "C": "C1", "D": "C2"},
        "isf_scor": {"A": "A", "B": "B",  "C": "C1", "D": "C2"},
    },

    "meta": {
        "serial":  "B5",   # merged B5:K6
        "rfid":    "L5",   # merged L5:P6
    },

    "components": {
        "RH": {
            "name": "Riser Hardware",
            "overall": "D8",
            "notes":   "D9",
        },
        "C": {
            "name": "Choke Line (Box)",
            "overall": "D22",
            "notes":   "D23",
            # sheet labels A/B1/B2/C
            "wall":    {"A": "E43",  "B": "H43",  "C": "K43", "D": "N43"},
            # sheet labels A/B/C1/C2
            "sg_pit":  {"A": "E55",  "B": "H55",  "C": "K55", "D": "N55"},
            "sg_scor": {"A": "E58",  "B": "H58",  "C": "K58", "D": "N58"},
        },
        "H1": {
            "name": "Hydraulic Line 1 (Box)",
            "overall": "D71",
            "notes":   "D72",
            "wall":    {"A": "E89",  "B": "H89",  "C": "K89",  "D": "N89"},
            "sg_pit":  {"A": "E101", "B": "H101", "C": "K101", "D": "N101"},
            "sg_scor": {"A": "E104", "B": "H104", "C": "K104", "D": "N104"},
        },
        "H2": {
            "name": "Hydraulic Line 2 (Box)",
            "overall": "D119",
            "notes":   "D120",
            "wall":    {"A": "E137", "B": "H137", "C": "K137", "D": "N137"},
            "sg_pit":  {"A": "E149", "B": "H149", "C": "K149", "D": "N149"},
            "sg_scor": {"A": "E152", "B": "H152", "C": "K152", "D": "N152"},
        },
        "K": {
            "name": "Kill Line (Box)",
            "overall": "D167",
            "notes":   "D168",
            "wall":    {"A": "E185", "B": "H185", "C": "K185", "D": "N185"},
            "sg_pit":  {"A": "E197", "B": "H197", "C": "K197", "D": "N197"},
            "sg_scor": {"A": "E200", "B": "H200", "C": "K200", "D": "N200"},
        },
        "MT": {
            "name": "MAINTUBE (Box)",
            "overall":  "D215",
            "notes":    "D216",
            # zone A only; the sheet has more columns but they're unused, other zones warn in fill
            "wall":     {"A": "E231"},
            "isf_pit":  {"A": "E236"},
            "isf_scor": {"A": "E239"},
            # no LP section, fill.py drops LP on Box with a warning
        },
        "B": {
            "name": "Mud Boost (Box)",
            "overall": "D254",
            "notes":   "D255",
            "wall":    {"A": "E272", "B": "H272", "C": "K272", "D": "N272"},
            "sg_pit":  {"A": "E284", "B": "H284", "C": "K284", "D": "N284"},
            "sg_scor": {"A": "E287", "B": "H287", "C": "K287", "D": "N287"},
        },
    },
}