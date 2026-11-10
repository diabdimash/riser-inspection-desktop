"""Cell coordinates for the HMF MAIN TUBE sheet (Rev 06), filled from the RH photos.

RH gets the worst condition of both sides; BM and EC cover the whole joint.
"""

CONFIG = {
    "model":         "HMF",
    "side":          "MainTube",
    "template_file": "HMF_MAIN.xlsx",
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
            "name": "Buoyancy Module",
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
