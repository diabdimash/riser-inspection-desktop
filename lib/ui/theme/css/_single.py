"""Single tab CSS — mode toggle, single mode workflow, joint mode
workflow, sheet panels, dirty-state save indicator, folder picker,
filter status menu."""

CSS = r"""
/* ============================================================
   SINGLE PHOTO + JOINT
   ============================================================ */
.single-shell {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* Left column wrapper inside .single-grid — stacks the mode toggle
   above the config panel so both share the column's 360px width. */
.single-left-col {
  display: flex;
  flex-direction: column;
}

/* ---------- Mode toggle (segmented control) ----------
   The toggle is rendered inside the left column of .single-grid as
   the first child, so its width naturally matches the config panel
   below it (the column is 360px). The right column's first child
   (the photo viewer) sits in the same grid row, so the photo viewer's
   top edge aligns with the toggle's top edge. */
.single-mode-toggle {
  display: flex;
  justify-content: flex-start;
  margin-bottom: 12px;
}
.seg-control {
  display: flex;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 3px;
  gap: 2px;
  width: 100%;
  box-sizing: border-box;
}
.seg-btn {
  flex: 1 1 0;
  appearance: none;
  background: transparent;
  border: 0;
  border-radius: 6px;
  padding: 6px 14px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0;
  min-width: 130px;
  text-align: left;
  transition: background 0.12s, color 0.12s;
}
.seg-btn:hover { background: rgba(0, 0, 0, 0.04); }
.seg-btn .seg-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.2;
}
.seg-btn .seg-sub {
  font-size: 10.5px;
  color: var(--muted-2);
  line-height: 1.3;
}
.seg-btn.active {
  background: #fff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}
.seg-btn.active .seg-label { color: var(--accent); }

/* Show/hide for mode panels */
.single-mode-panel.hidden { display: none !important; }

/* ---------- Grid + config ---------- */
.single-grid {
  display: grid;
  grid-template-columns: 360px 1fr;
  gap: 16px;
  align-items: start;
}
@media (max-width: 1100px) {
  .single-grid { grid-template-columns: 1fr; }
}

.single-config-panel { /* inherits .panel */ }
.single-config-body {
  padding: 12px 16px 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.single-hidden-upload {
  position: absolute !important;
  left: -9999px !important;
  width: 1px !important;
  height: 1px !important;
  overflow: hidden !important;
  pointer-events: none !important;
}

/* File label — shows the chosen filename below the Choose button. */
.single-file-label {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 12px;
  min-height: 28px;
}
.single-file-label .k {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted-2);
  font-weight: 600;
  flex: 0 0 auto;
}
.single-file-label .v {
  color: var(--ink);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}
.single-file-label.empty .v {
  color: var(--muted-2);
  font-weight: 400;
  font-style: italic;
}

/* Action button rows */
.single-actions {
  display: flex;
  gap: 8px;
}
.single-actions-stacked {
  flex-direction: column;
  margin-top: 4px;
}
.single-actions-stacked > .btn { width: 100%; justify-content: center !important; }
.single-actions-stacked > .single-actions {
  flex-direction: row;
}
.single-actions .single-action-btn {
  flex: 1;
  justify-content: center !important;
}

/* Ghost button variant — used for Clear */
.btn.ghost {
  background: transparent !important;
  color: var(--muted) !important;
  border: 1px solid var(--border) !important;
  box-shadow: none !important;
}
.btn.ghost:hover {
  background: var(--strip) !important;
  color: var(--ink) !important;
  border-color: var(--border-2) !important;
}

.single-hint {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 4px;
  padding: 8px 10px;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.4;
}

.single-result {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.single-photo-section .photo-row > .photo-frame { border-left: 0; }
.single-photo-section .photo-frame { height: 460px; }

.single-findings-panel { overflow: hidden; }
.single-findings-table {
  max-height: 540px;
  overflow: auto;
}

/* Empty / loading / error state */
.single-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 24px;
  text-align: center;
  min-height: 180px;
}
.single-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.single-empty-sub {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.45;
  max-width: 380px;
}
.single-spinner {
  width: 28px;
  height: 28px;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

/* ---------- Generated sheet panel ---------- */
.single-sheet-panel { overflow: hidden; }
.single-sheet-body {
  padding: 14px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.single-sheet-stats {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.single-sheet-stats .stat-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 12px;
}
.single-sheet-stats .stat-pill.warn {
  background: var(--warn-bg);
  border-color: var(--warn-bd);
  color: var(--warn-2);
}
.single-sheet-stats .stat-pill .k {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted-2);
  font-weight: 600;
}
.single-sheet-stats .stat-pill.warn .k { color: var(--warn-2); }
.single-sheet-stats .stat-pill .v {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.single-sheet-stats .stat-pill.warn .v { color: var(--warn-2); }
.single-sheet-preview {
  border-top: 1px solid var(--border);
  margin: 0 -18px -14px;
  padding: 0;
  max-height: 600px;
  overflow: auto;
  background: var(--strip);
}
.single-sheet-preview > * {
  margin: 0 auto;
}

/* ---------- Findings Save button + dirty indicator ---------- */
.findings-save-btn {
  min-width: 76px;
  justify-content: center !important;
}
/* Sub text in panel-header carries .dirty when there are unsaved
   edits — adds an amber dot before the count to draw the eye. */
.panel-header .sub.dirty {
  color: var(--warn-2) !important;
  font-weight: 500;
}
.panel-header .sub.dirty::before {
  content: '';
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--warn);
  margin-right: 6px;
  vertical-align: middle;
  animation: dirty-pulse 1.6s ease-in-out infinite;
}
@keyframes dirty-pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.55; transform: scale(0.85); }
}

/* ---------- Joint mode: filmstrip thumb type badge overlay ---------- */
.single-mode-joint .filmstrip .thumb {
  position: relative;
}
.single-mode-joint .filmstrip .thumb .thumb-type {
  position: absolute;
  bottom: 4px;
  left: 4px;
  right: 4px;
  padding: 2px 4px;
  background: rgba(15, 23, 42, 0.78);
  color: #f8fafc;
  border-radius: 3px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-align: center;
  text-transform: uppercase;
  pointer-events: none;
  font-family: 'JetBrains Mono', monospace;
}
.single-mode-joint .filmstrip .thumb.active .thumb-type {
  background: var(--accent);
  color: #fff;
}
/* Joint mode panels need more breathing room between findings
   and the sheet preview card so the two cards don't read as one
   continuous block. */
.single-mode-joint > .photo-section,
.single-mode-joint > .panel,
.single-mode-joint > .single-sheet-panel {
  margin-bottom: 8px;
}
.single-mode-joint .single-sheet-panel {
  margin-top: 8px;
}

/* ---------- Joint mode: config panel — multi-file uploader ---------- */
.joint-intro {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
  padding: 4px 0 8px;
  border-bottom: 1px dashed var(--border);
}
.joint-files-empty {
  font-size: 11.5px;
  color: var(--muted-2);
  font-style: italic;
  padding: 12px;
  text-align: center;
  background: var(--strip);
  border: 1px dashed var(--border);
  border-radius: 6px;
}
.joint-files-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 6px 8px;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 6px;
}
.joint-files-summary {
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted-2);
  padding: 2px 4px 4px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 2px;
}
.joint-file-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 6px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 4px;
}
.joint-file-name {
  flex: 1;
  font-size: 11.5px;
  color: var(--ink);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}
.joint-file-row .row-del-btn {
  width: 22px;
  height: 22px;
  flex: 0 0 auto;
}

/* ---------- Joint mode: type badge (used in left file list row) ---------- */
.joint-type-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: #fff;
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}
.joint-type-badge.pending {
  color: var(--muted-2);
  border-style: dashed;
  background: transparent;
}
.joint-type-badge.ok {
  background: var(--ok-bg);
  border-color: var(--ok-bd);
  color: var(--ok-2);
}
.joint-type-badge.unknown {
  background: var(--warn-bg);
  border-color: var(--warn-bd);
  color: var(--warn-2);
}

/* ---------- Generic dropzone (kept for any tab that still uses it) ---------- */
.dropzone {
  border: 1.5px dashed var(--border-2);
  border-radius: 8px;
  padding: 32px 16px;
  text-align: center;
  color: var(--muted);
  background:
    repeating-linear-gradient(45deg, #fff 0 16px, #f8fafc 16px 32px);
  font-size: 13px;
}

/* ---------- Toasts (NiceGUI uses q-notification) ---------- */
.q-notification { font-size: 13px !important; }

/* ---------- NiceGUI tweaks ---------- */
/* select dropdown */
.q-field--outlined .q-field__control { border-radius: 6px !important; min-height: 30px !important; }
.q-field--outlined .q-field__control:before { border-color: var(--border-2) !important; }
.q-field__native, .q-field__input { font-size: 13px !important; padding: 6px 10px !important; }

/* checkboxes */
.q-checkbox__inner { font-size: 24px !important; }
.q-checkbox__bg { border-radius: 3px !important; }

/* ---------- Loader spinner ---------- */
.spinner-sm {
  display: inline-block;
  width: 12px; height: 12px;
  border: 2px solid rgba(15, 23, 42, 0.18);
  border-top-color: var(--ink);
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
  vertical-align: middle;
}
.load-btn .spinner-sm {
  border-color: rgba(15, 23, 42, 0.25);
  border-top-color: var(--ink);
}
@keyframes spin { to { transform: rotate(360deg); } }

/* Load button busy state — spinner overlays the button content */
.load-btn.is-loading {
  pointer-events: none;
  position: relative;
  color: transparent !important;
}
.load-btn.is-loading > * { visibility: hidden; }
.load-btn.is-loading::after {
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  margin-left: -7px;
  margin-top: -7px;
  width: 14px;
  height: 14px;
  border: 2px solid rgba(15, 23, 42, 0.25);
  border-top-color: var(--ink);
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

/* ---------- Folder picker dialog ----------
   Server-side folder browser (browser security blocks the OS picker).
   Layout: header (title + sub) → path bar (Up / Home + current path)
   → list of folder rows → footer (selected path + Cancel / Select).
   The list rows are <button class="fp-entry">: filled folder icon,
   name, optional PROJECT tag (when the folder contains _config.xlsx),
   hover-revealed chevron. Single click navigates into the folder;
   the Select button takes the *current* folder. */
.folder-picker {
  width: 680px;
  max-width: 92vw;
  height: 560px;
  max-height: 80vh;
  background: var(--surface);
  border-radius: 10px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: var(--shadow-2);
}
.fp-header {
  padding: 16px 22px 14px;
  border-bottom: 1px solid var(--border);
}
.fp-header h3 { margin: 0; font-size: 15px; font-weight: 600; color: var(--ink); }
.fp-header .sub {
  font-size: 12.5px;
  color: var(--muted);
  margin-top: 4px;
  line-height: 1.45;
}

/* Path bar — Up/Home buttons on the left, then the live path.
   Both this bar and the footer below get overflow:hidden + min-width:0
   so that the long mono path inside cannot push them wider than the
   dialog (otherwise the q-dialog ancestor inherits intrinsic width
   and the whole dialog gets a horizontal scrollbar). */
.fp-pathbar {
  padding: 10px 16px;
  border-bottom: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: var(--strip);
  min-width: 0;
  overflow: hidden;
}
/* Top row of the path bar: drives + Up + Home, all aligned in a row */
.fp-pathbar-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  min-width: 0;
}
.fp-pathbar-nav .btn { flex: 0 0 auto; }
.fp-pathbar-nav > .btn { height: 28px !important; }
/* Path display gets its own row underneath. It can wrap up to 2
   lines; longer paths line-clamp with ellipsis. Wrapping only
   happens at path separators because we insert U+200B after each
   "/" and "\\" in the rendered string, and `word-break: keep-all`
   prevents the browser from breaking anywhere else. */
.fp-pathbar .path-text {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
  padding: 0 2px;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  overflow: hidden;
  white-space: normal;
  word-break: keep-all;
  overflow-wrap: anywhere;
  line-height: 1.45;
}
/* The path-text is wrapped by NiceGUI in .nicegui-html — flatten so
   the actual <div class="path-text"> sits as a direct child of the
   pathbar (sibling of .fp-pathbar-nav). */
.fp-pathbar > .nicegui-html { display: contents; }

/* List of folder rows. */
.fp-list {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 6px 8px;
  min-width: 0;
}
.fp-entry {
  display: flex !important;
  align-items: center !important;
  width: 100%;
  padding: 0 !important;
  background: transparent !important;
  border: 0 !important;
  border-radius: 5px !important;
  cursor: pointer;
  text-align: left !important;
  font-size: 13px !important;
  font-family: inherit !important;
  color: var(--ink) !important;
  height: 36px !important;
  min-height: 36px !important;
  justify-content: flex-start !important;
  transition: background 0.08s;
  overflow: hidden;
}
.fp-entry:hover { background: var(--strip) !important; }
/* Selected state — a row that's been single-clicked. Accent
   background + a thin accent bar on the left edge make it clear
   which row will be returned when the user clicks Select. */
.fp-entry.selected {
  background: var(--accent-bg) !important;
  box-shadow: inset 3px 0 0 var(--accent);
}
.fp-entry.selected .name { color: var(--accent); font-weight: 600; }
/* The row's content is wrapped in a single .fp-entry-inner span
   (one DOM element under the NiceGUI wrapper). That span does its
   own flex layout for icon / name / project-tag / chevron — no
   reliance on display:contents flattening, which has been
   unreliable. width:100% so the inner row fills the button. */
.fp-entry .fp-entry-inner {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  height: 100%;
  padding: 0 12px;
  min-width: 0;
  overflow: hidden;
}
.fp-entry .ico {
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
  width: 16px; height: 16px;
}
.fp-entry .ico svg { display: block; }
.fp-entry .name {
  flex: 1; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--ink);
  font-weight: 500;
}
/* Hover-only chevron — hints "click to enter" without cluttering the
   default state. */
.fp-entry .chev {
  opacity: 0;
  color: var(--muted-3);
  transition: opacity 0.08s;
  flex: 0 0 auto;
  display: block;
}
.fp-entry:hover .chev { opacity: 1; }
.fp-entry .project-tag {
  margin-left: auto;
  font-size: 10px;
  color: var(--accent);
  background: var(--accent-bg);
  border: 1px solid var(--accent-bd);
  padding: 1px 7px;
  border-radius: 3px;
  font-weight: 600;
  letter-spacing: 0.04em;
  flex: 0 0 auto;
}

.fp-empty {
  padding: 32px 24px;
  color: var(--muted);
  text-align: center;
  font-size: 13px;
}
.fp-error {
  padding: 24px;
  color: var(--bad);
  text-align: center;
  font-size: 13px;
}

/* Footer — stacks vertically. Three logical rows:
     1. SELECTED label (small uppercase)
     2. The actual path (mono, can wrap up to 3 lines)
     3. Action buttons (right-aligned)
   This way the path can be ARBITRARILY long without ever pushing
   the buttons off-screen — at most it eats 3 lines of vertical
   space, then ellipsizes. The dialog's 560px height absorbs this. */
.fp-footer {
  padding: 10px 16px 12px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
  background: var(--strip);
  min-width: 0;
  overflow: hidden;
}
.fp-footer > .nicegui-html { display: contents; }
/* The selected-path container holds the label+value as block-level
   children stacked vertically (display:block on the spans). The
   value can wrap to multiple lines; line-clamp caps it at 3 to
   keep the footer height bounded. */
.fp-footer .selected-path {
  display: block;
  min-width: 0;
}
.fp-footer .selected-path .k {
  display: block;
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
  margin-bottom: 2px;
}
.fp-footer .selected-path .v {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  overflow: hidden;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--ink);
  /* Wrap only at path separators — see _wrap_at_separators in
     __init__.py: zero-width spaces are inserted after every "/"
     and "\\". keep-all prevents breaks at all other points;
     overflow-wrap: anywhere is the safety net for segments
     longer than one full line. */
  word-break: keep-all;
  overflow-wrap: anywhere;
  white-space: normal;
  line-height: 1.45;
}
.fp-footer .fp-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  flex: 0 0 auto;
}
.fp-footer .fp-actions .btn { min-width: 80px; justify-content: center; }
.fp-footer .fp-actions .btn.primary { min-width: 140px; }

/* Drive selector strip — sits inside the path bar on Windows so the
   user can jump between C:, D:, G:, etc. without having to navigate
   through Up. Hidden on non-Windows (the picker passes drives=[]). */
.fp-drives {
  display: flex; gap: 4px; flex: 0 0 auto;
  padding-right: 6px;
  margin-right: 4px;
  border-right: 1px solid var(--border);
}
.fp-drive {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 600;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 0 8px;
  height: 28px;
  color: var(--muted);
  cursor: pointer;
  transition: background 0.1s, border-color 0.1s, color 0.1s;
}
.fp-drive:hover {
  background: var(--strip-2);
  border-color: var(--border-2);
  color: var(--ink);
}
.fp-drive.active {
  background: var(--accent-bg);
  border-color: var(--accent-bd);
  color: var(--accent);
}

/* ---------- Filter status menu (Quasar q-menu) ---------- */
.q-menu.filter-menu {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
  box-shadow: var(--shadow-2) !important;
  padding: 4px 0 !important;
  min-width: 220px;
  font-family: 'Inter', sans-serif;
}
.filter-menu-title {
  padding: 8px 14px 6px;
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
  border-bottom: 1px solid var(--border);
  margin-bottom: 4px;
}
.filter-menu-row {
  padding: 4px 14px;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-size: 13px;
}
.filter-menu-row:hover { background: var(--strip); }
.filter-menu-actions {
  display: flex;
  gap: 4px;
  padding: 6px 10px 4px;
  border-top: 1px solid var(--border);
  margin-top: 4px;
}
"""