"""Findings panel CSS — panel header, condition badges, the editable
findings table (row inputs, cell-comp / cell-cond / cell-edit /
cell-notes / cell-actions widths, add / delete row buttons),
Save button + Unsaved indicator, Generate CTA, upload-lock pill."""

CSS = r"""
.findings-count {
  display: inline-flex;
  align-items: center;
  background: var(--accent-bg);
  color: var(--accent);
  border: 1px solid var(--accent-bd);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
}
/* Findings header — photo type pill (PIN, BOX, etc) */
.findings-type {
  display: inline-flex;
  align-items: center;
  background: var(--info-bg);
  color: var(--info);
  border: 1px solid var(--info-bd);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  font-family: 'JetBrains Mono', monospace;
  letter-spacing: 0.04em;
}
/* Findings header — unsaved changes badge */
.findings-unsaved {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--warn-bg);
  color: var(--warn-2);
  border: 1px solid var(--warn-bd);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px 2px 8px;
  border-radius: 999px;
}
.findings-unsaved .dot {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: var(--warn);
  animation: pulse-dot 1.4s ease-in-out infinite;
}
@keyframes pulse-dot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50%      { opacity: 0.45; transform: scale(0.85); }
}

/* Findings table — per-row delete and "Add row" buttons */
.findings-tbl td.cell-actions {
  text-align: center !important;
  width: 36px;
  padding: 4px !important;
}
.findings-tbl .row-del-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px; height: 26px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--muted-2);
  border-radius: 5px;
  cursor: pointer;
  padding: 0;
  font-family: inherit;
  transition: background 0.1s, color 0.1s, border-color 0.1s;
}
.findings-tbl .row-del-btn:hover {
  color: var(--bad);
  background: var(--bad-bg);
  border-color: var(--bad-bd);
}
.findings-tbl tr.add-row td {
  border-bottom: 0;
  padding: 10px 14px !important;
  background: transparent !important;
  text-align: left !important;
}
.findings-tbl .row-add-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border: 1px dashed var(--border-2);
  background: transparent;
  color: var(--muted);
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  transition: border-color 0.1s, color 0.1s, background 0.1s;
}
.findings-tbl .row-add-btn:hover {
  border-color: var(--accent);
  border-style: solid;
  color: var(--accent);
  background: var(--accent-bg);
}

/* Warnings inline */
.findings-tbl td.cell-cond { width: 56px; }
.findings-tbl td.cell-comp { font-weight: 500; }
.findings-tbl td.cell-notes {
  color: var(--muted); white-space: normal;
  line-height: 1.4; font-size: 12.5px;
}
.findings-tbl td.cell-edit { padding: 0 !important; }
.findings-tbl td.cell-edit input.findings-input {
  width: 100%; height: 36px;
  border: 0; background: transparent;
  padding: 8px 14px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px; color: var(--ink);
  outline: none;
  font-weight: inherit;
}
.findings-tbl td.cell-edit:hover { background: #fafbfd; }
.findings-tbl td.cell-edit:focus-within {
  background: var(--accent-bg);
  box-shadow: inset 0 0 0 1.5px var(--accent);
}
.unsaved-badge {
  background: var(--accent-bg);
  color: var(--accent);
  border: 1px solid var(--accent-bd);
  padding: 1px 7px;
  font-size: 11px; font-weight: 500;
  border-radius: 4px;
}

/* Generate panel — empty state */
.generate-cta {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 28px 24px;
  text-align: center;
  box-shadow: var(--shadow-1);
}

.generate-cta.hidden { display: none !important; height: 0 !important; padding: 0 !important; }

.generate-cta.ready {
  background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 60%);
  border-color: var(--ok-bd);
}
.generate-cta h3 {
  margin: 0 0 6px; font-size: 14px; font-weight: 600; color: var(--ink);
}
.generate-cta p {
  margin: 0 0 14px; font-size: 13px; color: var(--muted);
  max-width: 480px; margin-left: auto; margin-right: auto;
}
.generate-cta .files {
  margin-top: 12px; display: flex; gap: 8px; justify-content: center; flex-wrap: wrap;
}
.file-chip {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 10px;
  background: #fff; border: 1px solid var(--border);
  border-radius: 6px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px; color: var(--ink-2);
}
.file-chip .icon { color: var(--ok); }

/* Sheet preview tag */
.upload-lock-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: var(--ok-bg);
  color: var(--ok-2);
  border: 1px solid var(--ok-bd);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  margin-left: 4px;
}

/* ---------- Sheet preview: tab strip + Excel grid view ---------- */
"""
