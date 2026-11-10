"""Design tokens — Python constants mirroring the CSS custom properties.

The single source of truth for colours and spacing is the CSS in
``theme/css/_base.py`` (where ``--accent: #4f46e5`` and friends live).
This module exposes the same values as Python constants for the
handful of places that need to compute inline styles or generate
visuals programmatically — Excel report cell fills, condition-coded
fills, etc.

Keep these in sync with the CSS variables: if you change a value here,
update the corresponding ``--name`` in ``css/_base.py`` (and vice versa).
There's no automated check — these aren't expected to change often,
and a one-time mismatch is a cosmetic issue, not a bug.
"""

# ---------------------------------------------------------------------
# Brand
# ---------------------------------------------------------------------
ACCENT       = "#4f46e5"   # indigo — primary buttons, focus rings
ACCENT_HOVER = "#4338ca"
ACCENT_BG    = "#eef2ff"   # light tint for selection/hover backgrounds
ACCENT_BD    = "#c7d2fe"

# ---------------------------------------------------------------------
# Neutrals (slate)
# ---------------------------------------------------------------------
INK     = "#0f172a"   # near-black, used for high-emphasis text
INK_2   = "#1e293b"   # secondary high-emphasis
MUTED   = "#475569"   # body label text
MUTED_2 = "#64748b"   # tertiary text
BORDER  = "#e2e8f0"
STRIP   = "#f8fafc"   # very-light row tint
BG      = "#ffffff"

# ---------------------------------------------------------------------
# Semantic colours (used for status pills, condition badges, alerts)
# ---------------------------------------------------------------------
OK     = "#16a34a"
OK_2   = "#166534"
WARN   = "#d97706"
WARN_2 = "#92400e"
BAD    = "#dc2626"
BAD_2  = "#991b1b"
INFO   = "#0284c7"

# ---------------------------------------------------------------------
# Spacing (8px grid). Names match Tailwind's t-shirt sizes for muscle
# memory; values are CSS pixels.
# ---------------------------------------------------------------------
SPACE_1 = 4
SPACE_2 = 8
SPACE_3 = 12
SPACE_4 = 16
SPACE_5 = 20
SPACE_6 = 24
SPACE_8 = 32

# ---------------------------------------------------------------------
# Condition-code fills — used by services/reports.write_excel_report
# to colour cond 4/5 cells in the Excel output.
# ---------------------------------------------------------------------
COND_FILLS = {
    0: "F1F5F9",   # — / unknown
    1: "F0FDF4",   # cond 1 (good)
    2: "F0FDF4",   # cond 2 (good)
    3: "FFFBEB",   # cond 3 (acceptable)
    4: "FFF7ED",   # cond 4 (re-inspect) — light orange
    5: "FEF2F2",   # cond 5 (replace) — light red
}
