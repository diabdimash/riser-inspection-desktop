"""Review tab residual CSS — the .review-shell grid layout. Per-component
styles live in sibling files: _rail.py, _stepper.py, _photo.py,
_findings.py, _fullscreen.py, _excel.py."""

CSS = r"""
/* ============================================================
   REVIEW
   ============================================================ */
.review-shell {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 16px;
  align-items: start;
}

/* Joint rail */
.sheet-tag {
  display: inline-block;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  background: var(--bg); color: var(--ink-2);
  border: 1px solid var(--border);
  padding: 2px 7px; border-radius: 3px; font-weight: 500;
}

/* Lock badge shown on the sheet preview header when the joint is uploaded */
"""
