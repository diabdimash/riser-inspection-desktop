"""Base CSS — variables, layout primitives, header, tabs, buttons,
inputs, tables, pills, condition badges, utility classes."""
 
CSS = r"""
/* ============================================================
   Riser Inspection System v2 — design system
   Slate neutrals + indigo accent. 8px grid. Content-width.
   ============================================================ */
:root {
  --bg:        #f1f5f9;
  --surface:   #ffffff;
  --strip:     #f8fafc;
  --strip-2:   #f5f7fa;
  --border:    #e2e8f0;
  --border-2:  #cbd5e1;
  --ink:       #0f172a;
  --ink-2:     #1e293b;
  --muted:     #475569;
  --muted-2:   #64748b;
  --muted-3:   #94a3b8;
  --header:    #0f172a;
 
  --accent:    oklch(0.55 0.18 264);
  --accent-2:  oklch(0.50 0.20 264);
  --accent-bg: oklch(0.96 0.02 264);
  --accent-bd: oklch(0.88 0.06 264);
 
  --ok:        #15803d;
  --ok-2:      #166534;
  --ok-bg:     #f0fdf4;
  --ok-bd:     #bbf7d0;
 
  --warn:      #b45309;
  --warn-2:    #92400e;
  --warn-bg:   #fffbeb;
  --warn-bd:   #fcd34d;
 
  --bad:       #b91c1c;
  --bad-bg:    #fef2f2;
  --bad-bd:    #fecaca;
 
  --info:      #1d4ed8;
  --info-bg:   #eff6ff;
  --info-bd:   #bfdbfe;
 
  --shadow-1:  0 1px 2px rgba(15, 23, 42, 0.04);
  --shadow-2:  0 4px 12px rgba(15, 23, 42, 0.06);
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
/* Always reserve vertical scrollbar space so the page width doesn't
   shift when content height changes (e.g. switching tabs, expanding
   the bulk panel, or loading a project). Without this, short content
   has no scrollbar (full-width page) and tall content adds a 15px
   scrollbar (page narrows by 15px), producing a visible jump. */
html { overflow-y: scroll; scrollbar-gutter: stable; }
body, .q-page, .nicegui-content {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  background: var(--bg) !important;
  color: var(--ink-2);
  font-size: 14px;
  line-height: 1.45;
  -webkit-font-smoothing: antialiased;
}
.q-layout, .q-page-container, .q-page { background: var(--bg) !important; }
.mono, .text-mono { font-family: 'JetBrains Mono', ui-monospace, monospace; }
 
/* ---- CRITICAL: force NiceGUI's default content container to stack ----
   By default it's a flex-row with padding/gap (Quasar `row q-pa-md gap-4`),
   which makes our header-strip-tabs-page panels flow side-by-side.
   We need full-width vertical stacking. */
.nicegui-content {
  display: flex !important;
  flex-direction: column !important;
  align-items: stretch !important;
  flex-wrap: nowrap !important;
  justify-content: flex-start !important;
  padding: 0 !important;
  gap: 0 !important;
  width: 100% !important;
  max-width: none !important;
}
.q-page-container, .q-page-container > .q-page { padding: 0 !important; }
/* defeat any Quasar row utility classes that may also land on the container */
.nicegui-content.row { flex-direction: column !important; }
 
/* ---------- Header ---------- */
.app-header {
  background: var(--header) !important;
  color: #fff;
  height: 52px;
  min-height: 52px !important;
  display: flex !important;
  align-items: center;
  padding: 0 24px !important;
  gap: 16px;
  box-shadow: none !important;
  position: sticky;
  top: 0;
  z-index: 100;
  width: 100%;
}
.app-header .brand { font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 10px; color: #fff; }
.app-header .brand .mark {
  width: 18px; height: 18px;
  border: 1.5px solid #cbd5e1; border-radius: 3px;
  position: relative;
  display: inline-block;
}
.app-header .brand .mark::before, .app-header .brand .mark::after {
  content: ""; position: absolute; left: 3px; right: 3px;
  height: 1.5px; background: #cbd5e1;
}
.app-header .brand .mark::before { top: 4px; }
.app-header .brand .mark::after  { bottom: 4px; }
.header-spacer { flex: 1; }
 
/* The project-folder loader is a single composed control: label
   prefix + input + Browse + Load, all sharing one outline. Buttons
   sit attached to the input (no gaps), so the whole thing reads as
   one unit instead of three loose widgets. */
.header-loader {
  display: flex;
  align-items: stretch;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 6px;
  height: 32px;
  overflow: hidden;
  transition: border-color 0.12s, background 0.12s;
}
.header-loader:focus-within {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.28);
}
.header-loader .label {
  display: flex !important;
  align-items: center !important;
  height: 100% !important;
  padding: 0 12px;
  font-size: 11px; color: #94a3b8;
  text-transform: uppercase; letter-spacing: 0.06em;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  border-right: 1px solid rgba(255,255,255,0.08);
}
/* The label is rendered via ui.html("<span class='label'>...</span>"),
   which NiceGUI wraps in <div class="nicegui-html">. Without explicit
   handling that wrapper sits at the top of the 32px stretched flex
   slot, leaving the label visually misaligned. Force ALL such
   wrappers in the loader to be flex containers that center their
   children vertically — matches the loader's overall stretch model. */
.header-loader > .nicegui-html {
  display: inline-flex;
  align-items: center;
  height: 100%;
  flex: 0 0 auto;
}
.header-loader input {
  background: transparent !important; border: 0 !important;
  color: #e2e8f0 !important;
  font-family: 'JetBrains Mono', monospace !important;
  font-size: 12px !important; width: 100%; outline: none;
  padding: 0 12px !important;
  height: 30px !important;
}
.header-loader input::placeholder { color: #64748b; }
/* Defeat browser autofill — Chrome/Edge/Safari paint a yellow or
   white background under autofilled values, which makes our pale
   text unreadable on the dark loader. The inset box-shadow trick
   masks that paint. The shadow color must be SOLID (transparent
   does nothing) and visually match the loader's apparent colour
   on the dark header. We use a tinted slate that matches the
   rgba(255,255,255,0.04) overlay sitting on #0f172a. */
.header-loader input:-webkit-autofill,
.header-loader input:-webkit-autofill:hover,
.header-loader input:-webkit-autofill:focus,
.header-loader input:-webkit-autofill:active {
  -webkit-text-fill-color: #e2e8f0 !important;
  -webkit-box-shadow: 0 0 0 1000px #181f30 inset !important;
  box-shadow: 0 0 0 1000px #181f30 inset !important;
  caret-color: #e2e8f0 !important;
  transition: background-color 9999s ease-in-out 0s,
              color 9999s ease-in-out 0s;
}
.header-loader .q-field, .header-loader .q-field__control,
.header-loader .q-field__inner, .header-loader .q-field__native {
  background: transparent !important;
  min-height: 30px !important; height: 30px !important;
  padding: 0 !important; border: 0 !important;
}
.header-loader .q-field__control:before,
.header-loader .q-field__control:after { display: none !important; }
/* Pin the input wrapper width — without this it grows to fill flex
   slack and pushes the buttons off-screen. */
.header-loader > .nicegui-input,
.header-loader > .q-field {
  width: 360px !important;
  flex: 0 0 360px;
}
 
/* Action buttons attached to the loader. The first one (Browse) is
   secondary chrome; the second (Load) gets the .load-primary class
   from JS to render as a white pill. Both share borders with the
   loader so they read as one bar. */
.header-loader button.load-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  background: transparent !important;
  color: #e2e8f0 !important;
  border: 0;
  border-left: 1px solid rgba(255,255,255,0.08);
  border-radius: 0;
  height: 30px; min-height: 30px;
  padding: 0 14px;
  font-family: 'Inter', sans-serif;
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
  cursor: pointer;
  text-transform: none;
  transition: background 0.1s, color 0.1s;
  white-space: nowrap;
  margin: 0 !important;
}
.header-loader button.load-btn:hover {
  background: rgba(255,255,255,0.08) !important;
  color: #fff !important;
}
.header-loader button.load-btn.load-primary {
  background: #fff !important;
  color: var(--ink) !important;
  font-weight: 600;
}
.header-loader button.load-btn.load-primary:hover {
  background: #f1f5f9 !important;
}
/* Flatten NiceGUI's inner <div class="nicegui-html"> wrapper so the
   SVG and <span>Browse</span> become direct flex children of the
   button (gap:6px between them, vertically centered). */
.header-loader button.load-btn > .nicegui-html { display: contents; }
.header-loader button.load-btn svg {
  flex: 0 0 auto;
  vertical-align: middle;
  display: block;
}
 
/* .lbtn-inner: a self-contained inline-flex wrapper holding the
   button's icon + label. We use this rather than relying on
   display:contents flattening because that's been unreliable —
   this span is always one row regardless of how NiceGUI wraps the
   surrounding markup. The button's own flex centers the wrapper. */
.header-loader button.load-btn .lbtn-inner {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 100%;
  line-height: 1;
  white-space: nowrap;
}
.header-loader button.load-btn .lbtn-inner > svg {
  flex: 0 0 auto;
  display: block;
}
.header-loader button.load-btn .lbtn-inner > span {
  display: inline-flex;
  align-items: center;
  line-height: 1;
}
 
/* ---------- Project strip (single-line, centered, compact) ---------- */
.project-strip {
  background: linear-gradient(to bottom, var(--strip) 0%, var(--strip-2) 100%);
  border-bottom: 1px solid var(--border);
  width: 100%;
}
.project-strip-inner {
  max-width: 1280px;
  width: 100%;
  margin: 0 auto;
  padding: 0 24px;
  min-height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
  font-size: 12.5px;
}
.project-strip-inner.empty {
  font-style: italic;
  color: var(--muted-3);
  padding: 12px 24px;
}
.project-strip-inner .proj-item {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  padding: 0 14px;
  border-right: 1px solid var(--border);
  flex: 0 0 auto;
}
.project-strip-inner .proj-item:last-child { border-right: 0; padding-right: 0; }
.project-strip-inner .proj-item:first-child { padding-left: 0; }
.project-strip-inner .proj-k {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
}
.project-strip-inner .proj-v {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink);
}
.project-strip-inner .proj-v.mono { font-family: 'JetBrains Mono', monospace; font-size: 12.5px; }
 
/* ---------- Tabs ---------- */
.tabbar {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  width: 100%;
}
.tabbar-inner {
  max-width: 1280px;
  width: 100%;
  margin: 0 auto;
  padding: 0 24px;
  display: flex;
  gap: 4px;
}
.tab {
  background: transparent !important; border: 0 !important;
  padding: 12px 14px 11px !important;
  font-family: inherit !important; font-size: 13px !important; font-weight: 500 !important;
  color: var(--muted) !important; cursor: pointer;
  border-bottom: 2px solid transparent !important;
  margin-bottom: -1px;
  display: flex !important; align-items: center; gap: 6px;
  text-transform: none !important;
  border-radius: 0 !important;
  min-height: unset !important;
  box-shadow: none !important;
}
.tab:hover { color: var(--ink-2) !important; }
.tab.active { color: var(--ink) !important; border-bottom-color: var(--accent) !important; }
.tab .count {
  background: var(--bg); color: var(--muted);
  font-size: 11px; font-weight: 600;
  padding: 1px 6px; border-radius: 999px;
  min-width: 18px; text-align: center;
  line-height: 1.4;
}
.tab.active .count { background: var(--accent-bg); color: var(--accent); }
 
/* ---------- Page shell ---------- */
.page {
  padding: 24px;
  max-width: 1280px;
  margin: 0 auto;
  width: 100%;
}
.page.wide { max-width: 1400px; }
 
.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow-1);
}
.panel-pad { padding: 14px 20px; }
.panel-header {
  padding: 0px 20px;
  border-bottom: 1px solid var(--border);
  display: flex; align-items: center; gap: 12px;
  min-height: 10px;
}
.panel-header h2 {
  margin: 0; font-size: 13px; font-weight: 600; color: var(--ink);
}
.panel-header .sub { font-size: 12px; color: var(--muted-2); }
.panel-header .right { margin-left: auto; display: flex; gap: 8px; align-items: center; }
 
/* ---------- Buttons ---------- */
.btn, button.btn {
  font-family: inherit !important; font-size: 13px !important; font-weight: 500 !important;
  border-radius: 6px !important; border: 1px solid var(--border-2) !important;
  background: #fff !important; color: var(--ink-2) !important;
  padding: 6px 12px !important; height: 30px !important; min-height: 30px !important;
  cursor: pointer;
  display: inline-flex !important; align-items: center; gap: 6px;
  line-height: 1; white-space: nowrap;
  transition: background 0.1s, border-color 0.1s;
  text-transform: none !important;
  box-shadow: none !important;
}
.btn:hover { background: #f8fafc !important; border-color: var(--muted-3) !important; }
.btn.flat { border-color: transparent !important; background: transparent !important; }
.btn.flat:hover { background: var(--bg) !important; }
.btn.primary {
  background: var(--accent) !important; border-color: var(--accent) !important; color: #fff !important;
}
.btn.primary:hover { background: var(--accent-2) !important; border-color: var(--accent-2) !important; }
.btn.positive {
  background: #15803d !important; border-color: #15803d !important; color: #fff !important;
}
.btn.positive:hover { background: #14532d !important; border-color: #14532d !important; }
.btn.danger { color: var(--bad) !important; border-color: var(--bad-bd) !important; background: var(--bad-bg) !important; }
.btn.sm { height: 26px !important; min-height: 26px !important; padding: 4px 10px !important; font-size: 12px !important; }
.btn.lg { height: 36px !important; min-height: 36px !important; padding: 8px 16px !important; font-size: 13px !important; }
.btn[disabled] { opacity: 0.5; cursor: not-allowed; }
 
/* Nicegui buttons rendered through q-btn */
.q-btn.btn { padding: 6px 12px !important; }
.q-btn.btn .q-btn__content { padding: 0 !important; }
 
.icon {
  width: 14px; height: 14px;
  stroke: currentColor; fill: none;
  stroke-width: 1.75;
  stroke-linecap: round; stroke-linejoin: round;
  flex: 0 0 auto;
}
 
/* ---------- Inputs ---------- */
.input-wrap, .select-wrap {
  display: inline-flex; align-items: center;
}
input.input, select.select, .input input, .select select {
  font-family: inherit; font-size: 13px;
  border: 1px solid var(--border-2); background: #fff;
  color: var(--ink-2); border-radius: 6px;
  padding: 6px 10px; height: 30px; outline: none;
}
input.input:focus, select.select:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.field { display: flex; flex-direction: column; gap: 5px; }
.field label {
  font-size: 11px; font-weight: 500; color: var(--muted);
  text-transform: uppercase; letter-spacing: 0.06em;
}
 
/* ---------- Tables (custom + q-table override) ---------- */
.tbl-wrap { overflow: auto; }
table.tbl { border-collapse: separate; border-spacing: 0; font-size: 13px; background: #fff; width: 100%; }
table.tbl th, table.tbl td {
  padding: 9px 14px;
  text-align: left; vertical-align: middle;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
table.tbl th {
  font-size: 10.5px; text-transform: uppercase;
  letter-spacing: 0.08em; color: var(--muted-2);
  font-weight: 600; background: var(--strip);
  user-select: none;
}
table.tbl th.sortable { cursor: pointer; }
table.tbl th.sortable:hover { color: var(--ink-2); }
table.tbl th .sort-arrow { color: var(--accent); margin-left: 4px; }
table.tbl tbody tr:hover { background: #fafbfd; }
table.tbl tbody tr.selected { background: var(--accent-bg); }
table.tbl td.num { font-variant-numeric: tabular-nums; }
/* center-align Status (3), Photos (4), Findings (5), Max Cond (6) for visual balance */
table.tbl th:nth-child(3),
table.tbl th:nth-child(4),
table.tbl th:nth-child(5),
table.tbl th:nth-child(6),
table.tbl tbody td:nth-child(3),
table.tbl tbody td:nth-child(4),
table.tbl tbody td:nth-child(5),
table.tbl tbody td:nth-child(6) { text-align: center; }
table.tbl td .mono, table.tbl td.mono { font-family: 'JetBrains Mono', monospace; font-size: 12.5px; }
table.tbl td.editable { padding: 0; }
table.tbl td.editable input {
  width: 100%; border: 0; background: transparent;
  padding: 9px 14px; font: inherit;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px; color: var(--ink); outline: none;
}
table.tbl td.editable:hover { background: #fafbfd; }
table.tbl td.editable:focus-within { background: var(--accent-bg); box-shadow: inset 0 0 0 1.5px var(--accent); }
table.tbl tbody tr:last-child td { border-bottom: 0; }
 
.tfoot {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 14px;
  border-top: 1px solid var(--border);
  font-size: 12px; color: var(--muted-2);
  background: var(--strip);
}
 
/* ---------- Pills + condition badges ---------- */
.pill {
  display: inline-flex; align-items: center;
  height: 20px; padding: 0 8px;
  font-size: 11px; font-weight: 500;
  border-radius: 4px; border: 1px solid;
  line-height: 1; white-space: nowrap;
}
.pill .dot { width: 6px; height: 6px; border-radius: 50%; margin-right: 6px; background: currentColor; }
.pill.s-not_started { color: #475569; background: #f1f5f9; border-color: #e2e8f0; }
.pill.s-incomplete  { color: #92400e; background: #fef3c7; border-color: #fde68a; }
.pill.s-ready       { color: #9a3412; background: #fff7ed; border-color: #fed7aa; }
.pill.s-extracted   { color: #155e75; background: #ecfeff; border-color: #a5f3fc; }
.pill.s-generated   { color: #1e40af; background: #eff6ff; border-color: #bfdbfe; }
.pill.s-uploaded    { color: #166534; background: #f0fdf4; border-color: #bbf7d0; }
.pill.s-uploading   { color: var(--accent); background: var(--accent-bg); border-color: var(--accent-bd); }
.pill.s-error       { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
 
/* Unified status model — stage pill (5 stages) + qualifier chips.
   Drives both the dashboard Status cell and (stage colors) the rail.
   The old .s-* classes above stay for the stepper / upload views. */
.pill.stage-none      { color: #475569; background: #f1f5f9; border-color: #e2e8f0; }
.pill.stage-ready     { color: #92400e; background: #fef3c7; border-color: #fde68a; }
.pill.stage-extracted { color: #155e75; background: #ecfeff; border-color: #a5f3fc; }
.pill.stage-sheets    { color: #1e40af; background: #eff6ff; border-color: #bfdbfe; }
.pill.stage-uploaded  { color: #166534; background: #f0fdf4; border-color: #bbf7d0; }
.pill.stage-ready_upload { color: #065f46; background: #d1fae5; border-color: #6ee7b7; font-weight: 600; }
 
.status-cell { white-space: normal; line-height: 1.7; }
.qual {
  display: inline-flex; align-items: center;
  height: 18px; padding: 0 6px; margin-left: 6px;
  font-size: 10.5px; font-weight: 500;
  border-radius: 4px; border: 1px solid;
  line-height: 1; white-space: nowrap; vertical-align: middle;
}
.qual.q-pending { color: #92400e; background: #fef3c7; border-color: #fde68a; }
.qual.q-extract { color: #1d4ed8; background: #eff6ff; border-color: #bfdbfe; }
.qual.q-review  { color: #92400e; background: #fef3c7; border-color: #fcd34d; }
.qual.q-warn    { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
 
/* Attention column: one badge for the top qualifier, no left margin
   (it's the first thing in its own cell), plus a subtle "+N" hint and a
   muted dash when the joint is clean. */
.att-cell .qual { margin-left: 0; }
.att-cell .qual + .qual { margin-left: 5px; }
.att-more { margin-left: 5px; font-size: 10.5px; color: var(--muted); vertical-align: middle; }
.att-none { color: var(--muted-2); }
 
/* ---------- Per-side pipeline badges (B / P) ---------- */
.side-badges { display: inline-flex; gap: 4px; }
.side-badge {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px;
  font-size: 11px; font-weight: 700;
  border-radius: 4px; border: 1px solid;
  line-height: 1; vertical-align: middle;
}
/* Same palette as .pill.stage-* so badges and pills speak one language. */
.side-badge.stage-none      { color: #475569; background: #f1f5f9; border-color: #e2e8f0; }
.side-badge.stage-ready     { color: #92400e; background: #fef3c7; border-color: #fde68a; }
.side-badge.stage-extracted { color: #155e75; background: #ecfeff; border-color: #a5f3fc; }
.side-badge.stage-sheets    { color: #1e40af; background: #eff6ff; border-color: #bfdbfe; }
.side-badge.stage-uploaded  { color: #166534; background: #f0fdf4; border-color: #bbf7d0; }
/* Neutral letter chip used only in the legend key (implies no state). */
.side-badge.key { color: var(--muted); background: #fff; border-color: var(--muted-3); }
 
/* ---------- Dashboard legend (decoder strip above the table) ---------- */
.dash-legend {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px;
  padding: 11px 12px 7px; margin-bottom: 10px;
  background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px;
  font-size: 11.5px; color: var(--muted);
}
.dash-legend .side-badge { width: 16px; height: 16px; font-size: 10px; }
.lg-keys { display: inline-flex; align-items: center; gap: 5px; font-weight: 500; color: var(--muted-2); }
.lg-sep { margin: 0 4px; color: var(--muted-3); }
.lg-swatches { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; }
.lg-item { display: inline-flex; align-items: center; gap: 5px; }
.lg-lbl { color: var(--muted); }
 
/* "Synced HH:MM" hint, pinned to the right end of the project strip:
   taken out of the layout so it never shifts the strip or the header. */
.project-strip { position: relative; }
.synced-slot { position: absolute; right: 24px; top: 50%; transform: translateY(-50%); }
.synced-hint { font-size: 11px; color: var(--muted); white-space: nowrap; }
.synced-hint.warn { color: #92400e; cursor: default; }
 
.cond {
  display: inline-flex; width: 22px; height: 22px;
  border-radius: 4px;
  align-items: center; justify-content: center;
  font-size: 12px; font-weight: 600;
  font-variant-numeric: tabular-nums; border: 1px solid;
}
.cond.c1, .cond.c2 { color: #166534; background: #f0fdf4; border-color: #bbf7d0; }
.cond.c3           { color: #92400e; background: #fffbeb; border-color: #fde68a; }
.cond.c4           { color: #9a3412; background: #fff7ed; border-color: #fed7aa; }
.cond.c5           { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
.cond.c0           { color: var(--muted-2); background: #f1f5f9; border-color: #e2e8f0; }
 
/* utility */
.hidden { display: none !important; }
.gap-8  { gap: 8px; } .gap-12 { gap: 12px; } .gap-16 { gap: 16px; }
.mt-8 { margin-top: 8px; } .mt-12 { margin-top: 12px; }
.mt-16 { margin-top: 16px; } .mt-24 { margin-top: 24px; }
.mb-12 { margin-bottom: 12px; } .mb-16 { margin-bottom: 16px; } .mb-24 { margin-bottom: 24px; }
.text-muted { color: var(--muted-2); }
.small { font-size: 12px; }
.row-flex { display: flex; gap: 16px; flex-wrap: wrap; }
.col-flex { display: flex; flex-direction: column; gap: 16px; }
.grow { flex: 1; min-width: 0; }
.section-title {
  font-size: 11px; text-transform: uppercase;
  letter-spacing: 0.08em; color: var(--muted-2);
  font-weight: 600; margin: 0 0 10px;
}
.divider { height: 1px; background: var(--border); margin: 16px 0; }
 
/* Button busy state — spinner overlays the button content while a
   multi-second action runs (e.g. "Generate sheets" building the Excel
   files). Mirrors .load-btn.is-loading; reuses the global @keyframes
   spin. Apply by adding the "is-loading" class on click and removing
   it when the work finishes. */
.btn.is-loading {
  pointer-events: none;
  position: relative;
  color: transparent !important;
}
.btn.is-loading > * { visibility: hidden; }
.btn.is-loading::after {
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  margin-left: -8px;
  margin-top: -8px;
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.45);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
 
/* Confirmation dialog card (used by destructive actions like
   "Re-extract all"). Sits on .panel for theme-correct surface/border. */
.confirm-card {
  max-width: 420px;
  padding: 18px 20px;
}
.confirm-card .confirm-title {
  font-size: 15px;
  font-weight: 650;
  color: var(--ink);
  margin-bottom: 8px;
}
.confirm-card .confirm-body {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.5;
  margin-bottom: 16px;
}
.confirm-card .confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
 
"""