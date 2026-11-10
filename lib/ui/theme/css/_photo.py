"""Photo viewer CSS — photo frame, bezel, filmstrip thumbs, navigation
arrows, rotate / expand controls overlay, info-pill bar (file / type
/ joint / RFID), and the warning strip below."""
 
CSS = r"""
.photo-section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow-1);
  overflow: hidden;
  margin-bottom: 16px;
}
/* Photo row: image on the left, vertical filmstrip on the right */
.photo-row {
  display: flex;
  align-items: stretch;
  background: #0b1220;
}
.photo-frame {
  background: #0b1220;
  height: 460px;
  position: relative;
  overflow: hidden;
  flex: 1;
  min-width: 0;
}
.photo-frame .bezel {
  position: absolute; inset: 0;
  background:
    radial-gradient(ellipse at center, rgba(255,255,255,0.04), transparent 70%),
    linear-gradient(135deg, #0b1220 0%, #111827 100%);
  pointer-events: none;
}
/* photo-mock is absolutely positioned with inset 12px so its dimensions
   are guaranteed (frame size minus 24px), no percentage-height-chain through
   flex parents. The img inside scales to fit those known dimensions while
   preserving aspect ratio — full image always visible, letterboxed if needed. */
.photo-mock {
  position: absolute;
  inset: 12px;
  z-index: 1;
  cursor: zoom-in;
  display: flex;
  align-items: center;
  justify-content: center;
}
.photo-mock img {
  max-width: 100%;
  max-height: 100%;
  width: auto;
  height: auto;
  display: block;
  animation: photo-fade-in 0.18s ease-out;
}
@keyframes photo-fade-in {
  from { opacity: 0; transform: scale(0.99); }
  to   { opacity: 1; transform: scale(1); }
}
 
/* Loading overlay shown while a joint is being loaded */
.photo-section.loading .photo-frame { pointer-events: none; }
.photo-section.loading .photo-frame::before {
  content: '';
  position: absolute; inset: 0;
  background: rgba(11, 18, 32, 0.55);
  z-index: 10;
  animation: fade-in 0.12s ease-out;
}
.photo-section.loading .photo-frame::after {
  content: '';
  position: absolute;
  left: 50%; top: 50%;
  margin-left: -16px; margin-top: -16px;
  width: 32px; height: 32px;
  border: 3px solid rgba(255,255,255,0.18);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  z-index: 11;
}
@keyframes fade-in { from { opacity: 0; } to { opacity: 1; } }
 
.nav-arrow {
  position: absolute; top: 50%; transform: translateY(-50%);
  width: 38px; height: 38px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.7) !important;
  border: 1px solid rgba(255,255,255,0.12) !important;
  color: #fff !important;
  display: grid; place-items: center;
  cursor: pointer;
  backdrop-filter: blur(6px);
  z-index: 5;
  padding: 0 !important;
  min-width: 38px !important;
  min-height: 38px !important;
}
.nav-arrow:hover { background: rgba(15, 23, 42, 0.92) !important; }
.nav-arrow.left { left: 14px; }
.nav-arrow.right { right: 14px; }
 
.photo-counter {
  position: absolute;
  top: 14px; left: 14px;
  background: rgba(15,23,42,0.7);
  color: #cbd5e1;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  padding: 4px 9px;
  border-radius: 4px;
  border: 1px solid rgba(255,255,255,0.08);
  z-index: 5;
}
.photo-controls-overlay {
  position: absolute;
  top: 14px; right: 14px;
  display: flex; gap: 6px;
  z-index: 5;
}
.photo-controls-overlay .ico-btn {
  width: 30px !important; height: 30px !important;
  min-width: 30px !important; min-height: 30px !important;
  border-radius: 6px !important;
  background: rgba(15,23,42,0.7) !important;
  border: 1px solid rgba(255,255,255,0.12) !important;
  color: #cbd5e1 !important;
  display: grid; place-items: center;
  cursor: pointer;
  padding: 0 !important;
}
.photo-controls-overlay .ico-btn:hover { background: rgba(15,23,42,0.92) !important; color: #fff !important; }
 
/* Filmstrip — vertical column on the RIGHT of the photo frame.
   Sits inside .photo-row alongside .photo-frame. */
.filmstrip {
  background: #0f172a;
  border-left: 1px solid #1e293b;
  padding: 10px 10px;
  display: flex !important;
  flex-direction: column !important;
  flex-wrap: nowrap !important;
  gap: 8px;
  flex: 0 0 160px;
  width: 160px;
  overflow-y: auto;
  overflow-x: hidden;
}
.filmstrip .fs-thumb {
  width: 140px;
  height: 100px;
  border-radius: 5px;
  background: #1f2937;
  border: 1.5px solid #334155;
  cursor: pointer;
  display: grid; place-items: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px; color: #94a3b8;
  flex: 0 0 auto;
  position: relative;
  overflow: hidden;
  transition: transform 0.12s ease, border-color 0.12s ease;
}
.filmstrip .fs-thumb:hover { transform: translateX(-2px); border-color: #64748b; }
.filmstrip .fs-thumb img {
  position: absolute; inset: 0; width: 100%; height: 100%;
  object-fit: cover; opacity: 0.92;
}
.filmstrip .fs-thumb.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.3);
}
.filmstrip .fs-thumb .typ {
  position: absolute; bottom: 3px; left: 4px;
  font-size: 10px; color: #f1f5f9;
  background: rgba(0,0,0,0.65); padding: 1px 5px; border-radius: 3px;
  z-index: 2;
  font-weight: 500;
}
.filmstrip .fs-thumb .seq {
  position: absolute; top: 3px; right: 4px;
  font-size: 10px; color: #f1f5f9;
  background: rgba(0,0,0,0.65); padding: 1px 5px; border-radius: 3px;
  z-index: 2;
  font-weight: 500;
}
.filmstrip .fs-thumb.has-warn::after {
  content: ""; position: absolute; top: 4px; left: 4px;
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--warn-bd);
  border: 1px solid #0f172a;
  z-index: 3;
}
/* New-since-last-sheets photos — arrived after the joint was last
   generated and need review. Blue ring + NEW tag distinguish them from
   the already-reviewed photos. */
.filmstrip .fs-thumb.is-new {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.35);
}
.filmstrip .fs-thumb.is-new.active {
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.6);
}
.filmstrip .fs-thumb .new-tag {
  position: absolute; bottom: 3px; right: 4px;
  font-size: 9px; font-weight: 700; letter-spacing: 0.04em;
  color: #fff; background: #2563eb;
  padding: 1px 5px; border-radius: 3px;
  z-index: 3;
}
/* "N new to review" chip next to the photo counter. */
.counter-new {
  display: inline-block;
  margin-left: 6px;
  font-size: 11px; font-weight: 600;
  color: #1d4ed8; background: #eff6ff;
  border: 1px solid #bfdbfe;
  padding: 0 6px; border-radius: 4px;
  vertical-align: middle;
}
/* Photos that have arrived but aren't extracted yet — amber, distinct
   from the blue "new since last sheets". */
.filmstrip .fs-thumb.is-pending {
  border-color: #f59e0b;
  border-style: dashed;
  box-shadow: 0 0 0 2px rgba(245, 158, 11, 0.25);
}
.filmstrip .fs-thumb .pending-tag {
  position: absolute; bottom: 3px; right: 4px;
  font-size: 9px; font-weight: 700; letter-spacing: 0.04em;
  color: #fff; background: #d97706;
  padding: 1px 5px; border-radius: 3px;
  z-index: 3;
}
.counter-pending {
  display: inline-block;
  margin-left: 6px;
  font-size: 11px; font-weight: 600;
  color: #92400e; background: #fffbeb;
  border: 1px solid #fde68a;
  padding: 0 6px; border-radius: 4px;
  vertical-align: middle;
}
 
/* ---------- Fullscreen image viewer ---------- */
.photo-info {
  background: linear-gradient(180deg, var(--strip) 0%, #ffffff 100%);
  border-top: 1px solid var(--border);
  padding: 10px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 12.5px;
  min-height: 48px;
}
.photo-info .info-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0;
  flex: 1;
  min-width: 0;
}
.photo-info .info-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 14px;
  border-right: 1px solid var(--border);
  flex: 0 0 auto;
}
.photo-info .info-pill:first-child { padding-left: 0; }
.photo-info .info-pill:last-child  { border-right: 0; }
.photo-info .info-icon {
  width: 13px; height: 13px;
  color: var(--muted-2);
  flex: 0 0 auto;
}
.photo-info .info-pill .k {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted-2);
  font-weight: 600;
}
.photo-info .info-pill .v {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink);
}
.photo-info .info-pill .v.mono {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px;
}
.photo-info .info-pill.rfid-ok  .info-icon { color: var(--ok); }
.photo-info .info-pill.rfid-ok  .v { color: var(--ok); }
.photo-info .info-pill.rfid-bad .info-icon { color: var(--bad); }
.photo-info .info-pill.rfid-bad .v { color: var(--bad); }
.photo-info .right { margin-left: auto; display: flex; gap: 4px; flex: 0 0 auto; }
 
/* Joint# discrepancy — painted number differs from folder/manifest.
   Warm orange to flag attention without alarm-red severity. */
.photo-info .info-pill.joint-mismatch .info-icon { color: var(--warn); }
.photo-info .info-pill.joint-mismatch .v { color: var(--warn-2); }
.photo-info .info-pill.joint-mismatch .k { color: var(--warn-2); }
 
/* Inspector signature pill — three states.
   .signature-known   — initials resolve to a roster entry (default look).
   .signature-unknown — initials present but not in lib/inspectors.json;
                        warm tint to flag for QA without alarm severity.
   .signature-unset   — no signature on the photo; muted, italic. */
.photo-info .info-pill.signature-unknown .info-icon { color: var(--warn); }
.photo-info .info-pill.signature-unknown .v { color: var(--warn-2); }
.photo-info .info-pill.signature-unknown .k { color: var(--warn-2); }
.photo-info .info-pill.signature-unset .info-icon { color: var(--muted-2); }
.photo-info .info-pill.signature-unset .v { color: var(--muted-2); font-style: italic; }
 
/* ---------- Editable info-pill controls (click-to-edit) ----------
   By default an editable pill looks identical to a read-only pill.
   On hover, a subtle background lift + cursor + a small pencil glyph
   signal it's clickable. Click toggles the .editing class which
   reveals the inline editor (cloned from the pill's <template> child
   by the JS bridge __pi_edit). On commit (change/blur/click) the
   server re-renders the pill back to plain read-only. */
 
/* Pencil hint — invisible by default, fades in on pill hover */
.photo-info .info-pill .edit-hint {
  color: var(--muted-2);
  opacity: 0;
  margin-left: 2px;
  transition: opacity 0.12s;
  flex: 0 0 auto;
}
.photo-info .info-pill-editable {
  cursor: pointer;
  border-radius: 4px;
  padding: 2px 14px !important;
  margin: -2px 0;
  transition: background 0.1s;
}
.photo-info .info-pill-editable:hover {
  background: var(--strip-2);
}
.photo-info .info-pill-editable:hover .edit-hint {
  opacity: 0.7;
}
 
/* Editing state: dim the read-only spans (icon + label + value +
   pencil) and show the cloned editor instead. */
.photo-info .info-pill-editable.editing {
  background: transparent;
  cursor: default;
  padding: 0 14px !important;
}
.photo-info .info-pill-editable.editing > .info-icon,
.photo-info .info-pill-editable.editing > .k,
.photo-info .info-pill-editable.editing > .v,
.photo-info .info-pill-editable.editing > .edit-hint {
  display: none;
}
/* The cloned editor (select / input / button group) lives at the
   end of the pill once cloned. */
.photo-info .info-pill-editable .info-pill-select,
.photo-info .info-pill-editable .info-pill-input,
.photo-info .info-pill-editable .rfid-tog-group {
  font-family: 'Inter', sans-serif;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink);
}
 
/* Select + text input shared chrome */
.photo-info .info-pill-select,
.photo-info .info-pill-input {
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 3px 8px;
  height: 26px;
  outline: none;
  box-sizing: border-box;
  transition: border-color 0.1s, background 0.1s;
}
.photo-info .info-pill-select { padding-right: 22px; cursor: pointer; }
.photo-info .info-pill-input {
  width: 96px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
}
.photo-info .info-pill-select:focus,
.photo-info .info-pill-input:focus {
  border-color: var(--accent);
  background: #fff;
  box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.12);
}
 
/* RFID 3-button segmented toggle */
.photo-info .rfid-tog-group {
  display: inline-flex;
  background: var(--strip);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 2px;
  gap: 1px;
  height: 26px;
  box-sizing: border-box;
}
.photo-info .rfid-tog-btn {
  appearance: none;
  border: 0;
  background: transparent;
  padding: 0 9px;
  height: 100%;
  font: inherit;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--muted);
  border-radius: 3px;
  cursor: pointer;
  transition: background 0.1s, color 0.1s;
}
.photo-info .rfid-tog-btn:hover { color: var(--ink-2); background: #fff; }
.photo-info .rfid-tog-yes:hover { color: var(--ok); }
.photo-info .rfid-tog-no:hover  { color: var(--bad); }
 
/* RFID read-only chip when extraction has no opinion (rfid_present=None)
   and the pill is editable — shown as muted "— set" so the user knows
   they CAN set it. */
.photo-info .info-pill.rfid-unset .info-icon { color: var(--muted-2); }
.photo-info .info-pill.rfid-unset .v { color: var(--muted-2); font-style: italic; }
 
/* Findings header count badge */
.warn-strip {
  padding: 12px 18px;
  background: var(--warn-bg);
  border-top: 1px solid var(--warn-bd);
  font-size: 12.5px;
  color: var(--warn-2);
  display: flex; gap: 12px; align-items: flex-start;
  max-height: 140px;
  overflow-y: auto;
  line-height: 1.5;
}
.warn-strip .icon { color: var(--warn); margin-top: 2px; flex: 0 0 auto; width: 16px; height: 16px; }
.warn-strip ul { margin: 0; padding: 0; list-style: none; flex: 1; min-width: 0; }
.warn-strip li + li { margin-top: 4px; }
 
/* Findings panel — explicit alignment overrides because the dashboard's
   center-align nth-child rules on table.tbl would otherwise affect this
   table too. */
table.findings-tbl th,
table.findings-tbl tbody td { text-align: left !important; }
table.findings-tbl th.text-center,
table.findings-tbl td.cell-cond { text-align: center !important; }
"""