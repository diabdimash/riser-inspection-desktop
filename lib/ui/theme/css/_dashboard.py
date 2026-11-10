"""Dashboard tab CSS."""

CSS = r"""
/* ============================================================
   DASHBOARD
   ============================================================ */
.dash-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 12px;
}
.stat {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 16px;
  display: flex; flex-direction: column; gap: 4px;
  position: relative;
}
.stat .lbl {
  font-size: 11px; text-transform: uppercase;
  letter-spacing: 0.08em; color: var(--muted-2);
  font-weight: 500;
}
.stat .num {
  font-size: 28px; font-weight: 600;
  letter-spacing: -0.02em; color: var(--ink);
  font-variant-numeric: tabular-nums; line-height: 1.05;
}
.stat .sub { font-size: 11.5px; color: var(--muted); }
.stat.acc-uploaded .num { color: var(--ok-2); }
.stat.acc-ready    .num { color: #9a3412; }
.stat.acc-pending  .num { color: #1e40af; }

.progress-bar {
  height: 4px; background: var(--bg);
  border-radius: 999px; overflow: hidden;
  display: flex;
}
.progress-bar > span {
  height: 100%;
  background: var(--accent);
}
.progress-bar.split > .seg-uploaded { background: #15803d; }
.progress-bar.split > .seg-ready    { background: #ea580c; }
.progress-bar.split > .seg-extracted{ background: #0891b2; }
.progress-bar.split > .seg-incomplete{ background: #d97706; }
.progress-bar.split > .seg-generated{ background: #2563eb; }

.progress-legend {
  display: flex; flex-wrap: wrap; gap: 14px;
  font-size: 11.5px; color: var(--muted);
}
.progress-legend .item { display: inline-flex; align-items: center; gap: 6px; }
.progress-legend .dot {
  width: 8px; height: 8px; border-radius: 2px;
}

/* Partial-extraction chip — sits after the status pill for a joint
   that has one side but not both (amber, matches s-incomplete). */
.partial-chip {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  font-size: 10px;
  font-weight: 600;
  border-radius: 4px;
  color: #92400e;
  background: #fef3c7;
  border: 1px solid #fde68a;
  vertical-align: middle;
}

"""