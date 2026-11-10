"""Reports tab CSS — daily report bar, KPI strip, alerts panel,
activity feed, previous reports, photo dialog."""

CSS = r"""
/* ============================================================
   REPORTS
   ============================================================ */
/* Outer column with gap — matches .upload-shell pattern */
.reports-shell {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* CRITICAL: Make NiceGUI's <div class="nicegui-html"> wrapper
   transparent to the panel-header's flex layout. Without this,
   when we render `<h2>...</h2><span class="sub">...</span>` inside
   one ui.html() call, the wrapper takes the full flex line and the
   h2 + sub stack vertically inside it. With display:contents, the
   wrapper "disappears" from the layout tree and its children become
   direct flex items of .panel-header — which is what the design
   intends. Applies to every panel-header, not just reports. */
.panel-header > .nicegui-html { display: contents; }
.panel-header > .nicegui-html > h2,
.panel-header > .nicegui-html > .sub { margin: 0; }

/* ---------- Daily report single-line action bar ----------
   One row: title + sub (truncates with ellipsis) + button on the right.
   No icon block, no two-line layout — just a flat action panel.

   Title and sub are rendered as TWO separate ui.html() calls so each
   ends up in its own wrapper (.dr-title-wrap / .dr-sub-wrap) — that way
   they're already separate flex items of .daily-report-line and we
   don't have to fight NiceGUI's wrapper to get them side by side. */
.daily-report-line {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 18px;
}
.daily-report-line .dr-title-wrap {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
}
.daily-report-line .dr-sub-wrap {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  display: flex;
  align-items: center;
}
.daily-report-line h3 {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
}
.daily-report-line .dr-sub {
  display: block;
  width: 100%;
  font-size: 12px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.daily-report-line .btn { flex: 0 0 auto; margin-left: auto; }

/* ---------- Alerts + Activity row ----------
   Alerts on the left (flexes to fill), activity as a 320px sidebar
   on the right. align-items: start so the activity panel sits at
   its natural height even when alerts is much taller. */
.alerts-activity-row {
  display: grid;
  grid-template-columns: 1fr 320px;
  gap: 16px;
  align-items: start;
}
/* Both lists take the SAME fixed height so the two panels end up the
   same total height. Each list scrolls internally if its content
   exceeds 540px. (Alerts panel has an extra column-header row above
   the list, so its list is sized 38px shorter to keep the panel
   totals matched.) */
.alerts-activity-row .alert-list {
  height: 502px;
  overflow-y: auto;
}
.alerts-activity-row .activity-list {
  height: 540px;
  overflow-y: auto;
}
@media (max-width: 1100px) {
  .alerts-activity-row {
    grid-template-columns: 1fr;
  }
}

/* ---------- Condition alerts panel ---------- */
.alert-panel {
  border-color: var(--warn-bd);
  overflow: hidden;
}
/* Tight header to match the user's panel-header preference. The
   warm gradient + icon color identify this as the alerts band
   without consuming excessive vertical space. */
.alert-panel-header {
  background: linear-gradient(180deg, var(--warn-bg) 0%, #ffffff 100%);
  border-bottom: 1px solid var(--warn-bd) !important;
  padding: 0 18px !important;
  min-height: 24px !important;
}
.alert-panel-header h2 {
  display: inline-flex;
  align-items: center;
  color: var(--warn-2);
}
.alert-panel-header .icon { color: var(--warn); width: 16px; height: 16px; }

.alert-panel-clear {
  border-color: var(--ok-bd);
}
.alert-panel-clear .panel-header {
  background: linear-gradient(180deg, var(--ok-bg) 0%, #ffffff 100%);
  border-bottom: 1px solid var(--ok-bd) !important;
  padding: 0 18px !important;
  min-height: 24px !important;
}
.alert-panel-clear .panel-header h2 {
  display: inline-flex;
  align-items: center;
}

/* Alert row grid — consistent header + body so columns align */
.alert-row {
  display: grid;
  grid-template-columns: 60px minmax(120px, 1fr) 56px minmax(180px, 2fr) 90px;
  align-items: center;
  gap: 10px;
  padding: 9px 18px;
  border-bottom: 1px solid var(--border);
  font-size: 13px;
  transition: background 0.1s ease;
}
.alert-row:last-child { border-bottom: 0; }
.alert-row:hover:not(.alert-header) { background: var(--strip); }
.alert-row.alert-header {
  background: var(--strip);
  border-bottom: 1px solid var(--border);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
  padding: 9px 18px;
}
.alert-row .mono { font-family: 'JetBrains Mono', monospace; font-weight: 600; }
.alert-row .cell-notes {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.4;
  white-space: normal;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
/* (alert-list height + scroll handled by .alerts-activity-row block above) */

/* "View" photo button */
.alert-photo-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 5px;
  font-size: 12px;
  font-weight: 500;
  color: var(--accent);
  background: var(--accent-bg);
  border: 1px solid var(--accent-bd);
  cursor: pointer;
  white-space: nowrap;
  font-family: inherit;
  transition: background 0.1s, border-color 0.1s;
}
.alert-photo-btn:hover {
  background: #e0e7ff;
  border-color: #c7d2fe;
}
.alert-photo-btn svg { color: currentColor; }

/* Empty state shared by alerts/activity/reports panels */
.alerts-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 32px 24px;
  text-align: center;
  min-height: 140px;
}
.alerts-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.alerts-empty-sub {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.45;
  max-width: 360px;
}

/* ---------- Activity feed (sidebar position) ----------
   Height + scroll are set by .alerts-activity-row above. Here we
   only keep the inner padding so the list rows aren't flush against
   the panel border. */
.activity-list {
  padding: 4px 16px 12px;
}
.activity-row {
  display: grid;
  grid-template-columns: 50px 1fr;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border);
  align-items: baseline;
}
.activity-row:last-child { border-bottom: 0; }
.activity-row .t {
  color: var(--muted-2);
  font-size: 11.5px;
  font-family: 'JetBrains Mono', monospace;
}
.activity-row .m {
  font-size: 12px;
  color: var(--ink-2);
  line-height: 1.4;
}

/* ---------- Previous reports ---------- */
.report-day-group { margin-bottom: 14px; }
.report-day-group:last-child { margin-bottom: 0; }
.report-day-group .day-label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
  padding: 4px 0 6px;
  display: flex; align-items: baseline; gap: 8px;
}
.report-day-group .day-label .meta {
  font-size: 11px;
  font-weight: 400;
  color: var(--muted-3);
  text-transform: none;
  letter-spacing: 0;
}

.report-row {
  display: grid;
  grid-template-columns: 32px 1fr 70px 80px 80px;
  align-items: center;
  gap: 14px;
  padding: 9px 14px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #fff;
  font-size: 13px;
  transition: background 0.1s, border-color 0.1s;
}
.report-row:hover {
  background: var(--strip);
  border-color: var(--border-2);
}
.report-row + .report-row { margin-top: 6px; }
.report-row .file-icon {
  width: 28px; height: 32px;
  border-radius: 4px;
  background: var(--accent-bg);
  border: 1px solid var(--accent-bd);
  display: grid; place-items: center;
  font-size: 9px;
  color: var(--accent);
  font-weight: 700;
  letter-spacing: 0.04em;
  font-family: 'JetBrains Mono', monospace;
}
.report-row .name {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.report-row .meta {
  color: var(--muted-2);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

/* ---------- Photo dialog ---------- */
.alert-photo-dialog .q-dialog__inner {
  padding: 0 !important;
  max-width: none !important;
  max-height: none !important;
}
.alert-photo-dialog .q-dialog__inner > .q-card,
.alert-photo-dialog .q-dialog__inner > div {
  background: transparent !important;
  box-shadow: none !important;
  border-radius: 0 !important;
  margin: 0 !important;
  padding: 0 !important;
  max-width: 100vw !important;
  max-height: 100vh !important;
  width: 100vw !important;
  height: 100vh !important;
}
.alert-photo-shell {
  position: relative;
  width: 100vw;
  height: 100vh;
  background: #000;
  display: flex;
  flex-direction: column;
}
.alert-photo-toolbar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 56px;
  background: linear-gradient(180deg, rgba(0,0,0,0.75), rgba(0,0,0,0));
  display: flex;
  align-items: center;
  padding: 0 18px;
  gap: 14px;
  z-index: 10;
}
.alert-photo-title-block .t {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
}
.alert-photo-title-block .s {
  font-size: 11px;
  color: #94a3b8;
  font-family: 'JetBrains Mono', monospace;
  margin-top: 2px;
}
.alert-photo-meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: #cbd5e1;
}
.alert-photo-meta .text-muted { color: #94a3b8; }
.alert-photo-toolbar-spacer { flex: 1; }
.alert-photo-toolbar .btn {
  background: rgba(15,23,42,0.55) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  color: #e2e8f0 !important;
}
.alert-photo-toolbar .btn:hover {
  background: rgba(15,23,42,0.85) !important;
}
.alert-photo-canvas,
.alert-photo-canvas-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: auto;
  padding: 56px 16px 16px;
}
.alert-photo-canvas img {
  max-width: 100%;
  max-height: 100%;
  width: auto;
  height: auto;
  display: block;
  user-select: none;
  -webkit-user-drag: none;
}
.alert-photo-canvas-empty {
  color: #64748b;
  font-size: 13px;
}

"""