"""Colours and spacing as Python constants, copied from the CSS variables.

For the few places that build styles in code, like Excel report fills.
Keep them in sync with css/_base.py by hand.
"""

# Brand
ACCENT       = "#4f46e5"   # indigo: primary buttons, focus rings
ACCENT_HOVER = "#4338ca"
ACCENT_BG    = "#eef2ff"   # light tint for selection/hover backgrounds
ACCENT_BD    = "#c7d2fe"

# Neutrals (slate)
INK     = "#0f172a"   # near-black, used for high-emphasis text
INK_2   = "#1e293b"   # secondary high-emphasis
MUTED   = "#475569"   # body label text
MUTED_2 = "#64748b"   # tertiary text
BORDER  = "#e2e8f0"
STRIP   = "#f8fafc"   # very-light row tint
BG      = "#ffffff"

# Status pills, condition badges, alerts
OK     = "#16a34a"
OK_2   = "#166534"
WARN   = "#d97706"
WARN_2 = "#92400e"
BAD    = "#dc2626"
BAD_2  = "#991b1b"
INFO   = "#0284c7"

# Spacing in px, Tailwind-style names
SPACE_1 = 4
SPACE_2 = 8
SPACE_3 = 12
SPACE_4 = 16
SPACE_5 = 20
SPACE_6 = 24
SPACE_8 = 32

# Condition fills for the Excel report (services/reports.write_excel_report)
COND_FILLS = {
    0: "F1F5F9",   # unknown
    1: "F0FDF4",   # cond 1 (good)
    2: "F0FDF4",   # cond 2 (good)
    3: "FFFBEB",   # cond 3 (acceptable)
    4: "FFF7ED",   # cond 4 (re-inspect), light orange
    5: "FEF2F2",   # cond 5 (replace), light red
}
