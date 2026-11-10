"""Excel grid preview CSS — sheet tab strip, faux Excel grid table
(column letter row, row number column, merged cells, font / fill /
border styling driven by inline styles from xlsx_grid widget)."""

CSS = r"""
.sheet-tabs-bar {
  display: flex;
  gap: 2px;
  padding: 10px 16px 0;
  background: var(--strip);
  border-bottom: 1px solid var(--border);
}
.sheet-tab {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  padding: 6px 14px;
  background: transparent;
  border: 1px solid transparent;
  border-bottom: 0;
  border-radius: 6px 6px 0 0;
  cursor: pointer;
  font-family: 'Inter', sans-serif;
  color: var(--muted);
  margin-bottom: -1px;
  transition: background 0.1s, color 0.1s, border-color 0.1s;
  line-height: 1.25;
}
.sheet-tab:hover { color: var(--ink-2); background: rgba(15,23,42,0.03); }
.sheet-tab.active {
  background: #fff;
  border-color: var(--border);
  color: var(--ink);
  position: relative;
  z-index: 1;
}
.sheet-tab .sheet-tab-name {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 600;
}
.sheet-tab .sheet-tab-file {
  font-size: 10px;
  color: var(--muted-2);
  font-family: 'JetBrains Mono', monospace;
  margin-top: 1px;
}
.sheet-tab.active .sheet-tab-file { color: var(--muted); }

.excel-grid-wrap {
  overflow: auto;
  background: var(--strip);
  padding: 0;
  /* Fill the full card width. Height is bounded by max-height so very
     long sheets still scroll inside the panel; the table itself sets
     its own intrinsic height (one row per spreadsheet row). */
  width: 100%;
  max-height: 760px;
  min-height: 480px;
}
.excel-grid {
  border-collapse: separate;
  border-spacing: 0;
  font-size: 11.5px;
  font-family: 'Inter', sans-serif;
  background: #fff;
  table-layout: fixed;
}
.excel-grid th, .excel-grid td {
  border-right: 1px solid #e2e8f0;
  border-bottom: 1px solid #e2e8f0;
  padding: 4px 8px;
  vertical-align: middle;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.excel-grid th.excel-col {
  background: #f1f5f9;
  font-weight: 500;
  text-align: center !important;
  color: var(--muted-2);
  font-size: 10.5px;
  letter-spacing: 0.04em;
  position: sticky;
  top: 0;
  z-index: 2;
}
.excel-grid th.excel-row {
  background: #f1f5f9;
  font-weight: 500;
  text-align: center !important;
  color: var(--muted-2);
  font-size: 10.5px;
  position: sticky;
  left: 0;
  z-index: 1;
  width: 38px; min-width: 38px; max-width: 38px;
  border-right: 1px solid #cbd5e1;
}
.excel-grid th.excel-corner {
  background: #e2e8f0;
  position: sticky;
  top: 0; left: 0;
  z-index: 3;
  width: 38px; min-width: 38px; max-width: 38px;
  border-right: 1px solid #cbd5e1;
  border-bottom: 1px solid #cbd5e1;
}
.excel-grid td {
  background: #fff;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}
.excel-grid tbody tr:hover td:not([rowspan]):not([colspan]) {
  background: #fafbfd;
}

/* Bulk extract details */
details.panel summary { list-style: none; }
details.panel summary::-webkit-details-marker { display: none; }
details.panel[open] summary .chev { transform: rotate(90deg); }

/* ---------- Sheet preview: staleness hint ----------
   When the user has saved findings AFTER the last generate run, the
   sheets on disk no longer reflect those edits. We surface this in
   two complementary places:

   1. The header sub-text turns warm orange and reads
      "Findings edited · click Regenerate" with a small alert glyph,
      so the explanation is right next to the panel title.
   2. The Regenerate button gets an accent dot (left of the label)
      and a soft warm background, so users glancing at the right side
      of the header see "this button needs your attention" without
      having to read the sub-text.

   Both fade away the moment Regenerate runs (the new xlsx mtimes
   become newer than EXTRACT's, so is_findings_stale flips back to
   False on the next render). */
.sheet-stale-sub {
  color: var(--warn-2) !important;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
}
.sheet-regen-stale {
  background: var(--warn-bg) !important;
  border-color: var(--warn-bd) !important;
  color: var(--warn-2) !important;
}
.sheet-regen-stale:hover {
  background: #fde68a !important;
}
.sheet-regen-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--warn);
  margin-right: 6px;
  flex: 0 0 auto;
  /* subtle pulse so it reads as "needs attention" without being noisy */
  animation: sheet-regen-pulse 1.6s ease-in-out infinite;
}
@keyframes sheet-regen-pulse {
  0%, 100% { opacity: 1; }
  50%      { opacity: 0.45; }
}
"""