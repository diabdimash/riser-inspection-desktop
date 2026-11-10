"""Cell coordinates for the FT-H MAIN TUBE sheet (OPS-570-SF-1032 Rev 03).

Same RH / BM / EC rows as HMF. BM and RG both go to BM; shims are part of the BM row.
"""

CONFIG = {
    "model":         "FTH",
    "side":          "MainTube",
    "template_file": "FTH_MAIN.xlsx",
    "sheet_name":    "MAIN TUBE",

    "meta": {
        "serial":  "B5",
        "rfid":    "L5",
    },

    "components": {
        "RH": {
            "name": "Riser Hardware (Riser Clamps and Clamp Hardware)",
            "condition": "D8",
            "notes":     "D9",
        },
        "BM": {
            "name": "Buoyancy Module/Shims",
            "condition": "D22",
            "notes":     "D23",
        },
        "EC": {
            "name": "External Coating (Entire Joint Condition)",
            "condition": "D36",
            "notes":     "D37",
        },
    },
}