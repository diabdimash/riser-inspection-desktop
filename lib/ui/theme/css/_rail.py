
 





"""Rail CSS — joint list on the left of the Review tab.
 
Includes the rail head (search + filter chips), the joint list rows,
the per-row status indicator (st-dot), filter toggle, and the loading
shimmer used while a joint's photos are being read from disk."""
 
CSS = r"""
.rail {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow-1);
  position: sticky;
  top: 16px;
  max-height: calc(100vh - 32px);
  display: flex; flex-direction: column;
  overflow: hidden;       /* keep status stripes from poking the radius */
}
.rail-head {
  padding: 10px 14px 15px;
  border-bottom: 1px solid var(--border);
  display: flex; flex-direction: column; gap: 4px;
  background: linear-gradient(180deg, #ffffff 0%, var(--strip) 100%);
}
/* Defeat NiceGUI's <div class="nicegui-html"> wrapper margins so the
   header sits exactly as tight as our padding/gap dictate. */
.rail-head > div { margin: 0 !important; }
.rail-head-row {
  display: flex; align-items: center; gap: 8px;
  min-height: 25px;
}
.rail-head-row > * { margin: 0 !important; }
.rail-head-row h3 {
  margin: 0 !important;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.3;
}
.rail-head-row .count {
  font-size: 10.5px; color: var(--muted-2); font-weight: 500;
  margin-left: 2px !important;
  padding: 1px 7px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
}
 
/* Filter toggle button — minimal, just funnel + label + optional dot */
.rail-filter-toggle {
  margin-left: auto !important;
  display: inline-flex; align-items: center; gap: 0px;
  padding: 1px 8px;
  font-size: 11px;
  font-weight: 500;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 999px;
  cursor: pointer;
  line-height: 1.4;
  transition: background 0.1s, color 0.1s, border-color 0.1s;
}
.rail-filter-toggle:hover {
  background: var(--strip); color: var(--ink);
}
.rail-filter-toggle.open {
  background: var(--ink); color: #fff; border-color: var(--ink);
}
.rail-filter-toggle .ft-dot {
  display: none;
  width: 5px; height: 5px;
  border-radius: 50%;
  background: var(--accent);
  margin-left: 1px;
  flex: 0 0 auto;
}
.rail-filter-toggle.has-active .ft-dot { display: inline-block; }
.rail-filter-toggle.open.has-active .ft-dot { background: #fff; }
 
.rail-progress-bar {
  height: 3px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 7px; 
}
.rail-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #16a34a 0%, #22c55e 100%);
  border-radius: 999px;
  transition: width 0.4s ease;
}
.rail-progress-label {
  display: flex; align-items: center; gap: 6px;
  font-size: 10.5px; color: var(--muted);
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}
.rail-progress-label strong {
  color: var(--ink); font-weight: 600;
}
.rail-progress-label .sep { opacity: 0.5; }
.rail-progress-label .pct {
  margin-left: auto;
  font-weight: 600;
  color: #15803d;
}
 
/* Search row — raw HTML input inside a flex container.
   Using flex (not absolute icon overlay) gives reliable layout regardless
   of platform / browser font metrics. */
.rail-search {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 6px 10px 8px;
  padding: 0 10px;
  height: 28px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #fff;
  transition: border-color 0.1s, box-shadow 0.1s;
}
.rail-search:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.rail-search-icon {
  flex: 0 0 auto;
  width: 13px; height: 13px;
  color: var(--muted-2);
}
.rail-search-input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: none;
  outline: none;
  background: transparent;
  font-size: 12.5px;
  color: var(--ink);
  font-family: inherit;
  padding: 0;
}
.rail-search-input::placeholder { color: var(--muted-2); }
 
/* Collapsible filter chip row */
.rail-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  padding: 0 10px;
  border-bottom: 1px solid transparent;
  max-height: 0;
  overflow: hidden;
  transition: max-height 0.2s ease,
              padding 0.2s ease,
              border-color 0.2s ease;
}
.rail-filters.open {
  max-height: 120px;
  padding: 6px 10px 8px;
  border-bottom-color: var(--border);
}
.chip {
  padding: 3px 9px;
  font-size: 11.5px; font-weight: 500;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: #fff; color: var(--muted);
  cursor: pointer; white-space: nowrap;
  transition: background 0.1s, color 0.1s, border-color 0.1s;
}
.chip:hover { background: var(--strip); }
.chip.active {
  background: var(--ink); color: #fff; border-color: var(--ink);
}
.chip .c { font-variant-numeric: tabular-nums; opacity: 0.7; margin-left: 4px; }
 
.rail-list {
  overflow-y: auto;
  flex: 1;
  min-height: 200px;
  max-height: calc(100vh - 280px);
}
 
/* Joint item — 4-col grid, left status stripe, photo count badge */
.joint-item {
  position: relative;
  display: grid;
  /* col 1 (joint number): at least 38px so short numbers align, but
     grows to fit long IDs like "PAR-105" instead of overflowing into
     the serial. col 2 (serial): minmax(0,1fr) so it absorbs the change
     and ellipsizes rather than overlapping — it gets pushed right as
     the number grows. cols 3-4 (photo badge, status dot): auto, pinned
     to the right edge, so they DON'T move when the number is long. */
  grid-template-columns: minmax(38px, max-content) minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 10px;
  padding: 9px 12px 9px 14px;
  border-bottom: 1px solid var(--border);
  cursor: pointer;
  font-size: 13px;
  white-space: nowrap;
  transition: background 0.1s ease, padding-left 0.12s ease;
}
.joint-item::before {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 3px;
  background: transparent;
  transition: width 0.12s ease, background 0.12s ease;
}
.joint-item.stage-none::before      { background: #cbd5e1; }
.joint-item.stage-ready::before     { background: #f59e0b; }
.joint-item.stage-extracted::before { background: #0891b2; }
.joint-item.stage-sheets::before    { background: #2563eb; }
.joint-item.stage-uploaded::before  { background: #15803d; }
.joint-item.stage-ready_upload::before { background: #059669; }
 
.joint-item:hover {
  background: var(--strip);
  padding-left: 16px;
}
.joint-item.active {
  background: var(--accent-bg);
  padding-left: 16px;
}
.joint-item.active::before {
  /* Keep the stage/status colour on the stripe when selected — only
     widen it. The row's background tint (--accent-bg) already signals
     selection, so the stripe stays meaningful (status), not blue. */
  width: 4px;
}
 
/* Loading state — animated stripe sweeps across the row,
   making it instantly obvious which joint is being loaded. */
.joint-item.loading {
  background: var(--accent-bg);
  position: relative;
  overflow: hidden;
  pointer-events: none;
}
.joint-item.loading::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(99, 102, 241, 0.18) 35%,
    rgba(99, 102, 241, 0.32) 50%,
    rgba(99, 102, 241, 0.18) 65%,
    transparent 100%
  );
  background-size: 200% 100%;
  animation: row-shimmer 1.1s ease-in-out infinite;
  pointer-events: none;
  z-index: 1;
}
.joint-item > * { position: relative; z-index: 2; }
@keyframes row-shimmer {
  0%   { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
.joint-item .num {
  font-weight: 600;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  color: var(--ink);
}
.joint-item .ser-wrap { min-width: 0; }
.joint-item .ser {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
}
 
/* Partial-extraction marker — small amber dot before the joint number
   when a joint has one side but not both. Inline; no layout impact. */
.joint-item .num .partial-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--warn);
  margin-right: 5px;
  vertical-align: middle;
  flex: 0 0 auto;
}
 
/* Photo count badge */
.joint-item .photo-count {
  display: inline-flex;
  align-items: center;
  flex-wrap: nowrap;
  white-space: nowrap;
  flex-shrink: 0;
  line-height: 1;
  gap: 3px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted-2);
  font-variant-numeric: tabular-nums;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg);
  border: 1px solid var(--border);
}
.joint-item .photo-count.zero {
  color: #b91c1c;
  background: #fef2f2;
  border-color: #fecaca;
}
/* Photos in the folder that haven't been extracted yet (arrived since
   the last extraction). Blue "there's work here" tint — distinct from
   the red .zero (no photos at all). */
.joint-item .photo-count.has-new {
  color: #1d4ed8;
  background: #eff6ff;
  border-color: #bfdbfe;
}
.joint-item.active .photo-count {
  background: #fff;
}
 
/* Empty/no-match placeholder for the rail */
.rail-empty {
  flex: 1;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  padding: 32px 24px;
  gap: 8px;
  text-align: center;
  min-height: 200px;
}
.rail-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.rail-empty-sub {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.4;
}
.rail-empty-clear {
  margin-top: 8px;
  padding: 5px 12px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--accent);
  background: var(--accent-bg);
  border: 1px solid var(--accent-bd, #c7d2fe);
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.1s;
}
.rail-empty-clear:hover {
  background: #e0e7ff;
}
 
/* Per-side B/P badges in the rail — smaller than the dashboard's so they
   sit comfortably in the compact row. Colours come from .side-badge.stage-*
   in the base stylesheet, shared with the dashboard. */
.joint-item .side-badges { display: inline-flex; gap: 3px; }
.joint-item .side-badge { width: 16px; height: 16px; font-size: 10px; }
 
.st-dot {
  width: 8px; height: 8px; border-radius: 50%;
  flex: 0 0 auto;
  display: inline-block;
}
.st-dot.stage-none      { background: #cbd5e1; }
.st-dot.stage-ready     { background: #f59e0b; }
.st-dot.stage-extracted { background: #0891b2; }
.st-dot.stage-sheets    { background: #2563eb; }
.st-dot.stage-uploaded  { background: #15803d; }
.st-dot.stage-ready_upload { background: #059669; }
 
/* Workflow stepper */
"""