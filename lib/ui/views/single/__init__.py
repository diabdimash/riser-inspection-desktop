"""Single view — quick photo-by-photo extraction without a project.

Has two modes selected by a segmented control at the top:

* **Single photo** — pick one photo, optionally rotate, extract, edit
  findings inline, generate a single-template sheet (BOX or PIN).
* **Joint** — pick 1–4 photos for a single joint, auto-detect photo
  type per photo, extract them all, edit per-photo findings, generate
  the full BOX/PIN/MAIN_TUBE sheet set.

Public entry point: :func:`build_single`. Findings table HTML is
shared with the Review tab via ``widgets.findings_table``; the xlsx
grid preview is shared via ``widgets.xlsx_grid``.

The build function is large (~2000 lines) but holds onto a lot of
shared closure state (mode flag, image, findings buffer, dirty
tracking, joint photos array). Extracting it further is possible —
mode-specific pieces could split into ``single_mode.py`` /
``joint_mode.py`` — but the natural boundaries aren't clear yet.
"""

from .view import build_single

__all__ = ["build_single"]
