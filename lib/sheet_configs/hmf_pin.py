"""Cell coordinates for the HMF Pin sheet.

No seal groove on Pin; lines use Initial Surface Finish (isf_*) with zones A-C.
Checked by writing markers into the real template.
"""

CONFIG = {
    "model":         "HMF",
    "side":          "Pin",
    "template_file": "HMF_PIN.xlsx",
    "sheet_name":    "PIN END",

    "meta": {
        "serial":  "B5",
        "rfid":    "L5",
    },

    "components": {
        "RH": {
            "name": "Riser Hardware",
            "overall": "D8",
            "notes":   "D9",
        },
        "C": {
            "name": "Choke Line (Pin)",
            "overall": "D22",
            "notes":   "D23",
            "wall":     {"A": "E38",  "B": "H38",  "C": "K38"},
            "isf_pit":  {"A": "E43",  "B": "H43",  "C": "K43"},
            "isf_scor": {"A": "E46",  "B": "H46",  "C": "K46"},
        },
        "H1": {
            "name": "Hydraulic Line 1 (Pin)",
            "overall": "D52",
            "notes":   "D53",
            "wall":     {"A": "E68",  "B": "H68",  "C": "K68"},
            "isf_pit":  {"A": "E72",  "B": "H72",  "C": "K72"},
            "isf_scor": {"A": "E75",  "B": "H75",  "C": "K75"},
        },
        "H2": {
            "name": "Hydraulic Line 2 (Pin)",
            "overall": "D82",
            "notes":   "D83",
            "wall":     {"A": "E98",  "B": "H98",  "C": "K98"},
            "isf_pit":  {"A": "E102", "B": "H102", "C": "K102"},
            "isf_scor": {"A": "E105", "B": "H105", "C": "K105"},
        },
        "K": {
            "name": "Kill Line (Pin)",
            "overall": "D112",
            "notes":   "D113",
            "wall":     {"A": "E128", "B": "H128", "C": "K128"},
            "isf_pit":  {"A": "E132", "B": "H132", "C": "K132"},
            "isf_scor": {"A": "E135", "B": "H135", "C": "K135"},
        },
        "MT": {
            "name": "MAINTUBE (PIN)",
            "overall":  "D142",
            "notes":    "D143",
            "wall":     {"A": "E158", "B": "H158", "C": "K158"},
            "isf_pit":  {"A": "E163", "B": "H163", "C": "K163"},
            "isf_scor": {"A": "E166", "B": "H166", "C": "K166"},
            "ltp_pit":  {"A": "E171", "B": "H171", "C": "K171"},
            "ltp_scor": {"A": "E174", "B": "H174", "C": "K174"},
        },
        "B": {
            "name": "Mud Boost (Pin)",
            "overall": "D182",
            "notes":   "D183",
            "wall":     {"A": "E198", "B": "H198", "C": "K198"},
            "isf_pit":  {"A": "E203", "B": "H203", "C": "K203"},
            "isf_scor": {"A": "E206", "B": "H206", "C": "K206"},
        },
    },
}
