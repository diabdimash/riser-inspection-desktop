"""Upload tab CSS — login card, connected view, pending uploads,
recent uploads, action cell links."""

CSS = r"""
/* ============================================================
   UPLOAD
   ============================================================ */
/* Outer shell: vertical flex with gap. Replaces .mb-N margin classes
   so spacing is uniform between every section without relying on a
   utility class name (.mb-16 collides with Tailwind's 4rem). */
.upload-shell {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* ---------- Login card (disconnected view) ---------- */
.merit-login-wrap {
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 24px 16px 0;
}
.merit-login-card {
  width: 100%;
  max-width: 420px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  box-shadow: var(--shadow-2);
  overflow: hidden;
}
.merit-login-header {
  padding: 28px 28px 18px;
  text-align: center;
  border-bottom: 1px solid var(--border);
  background: linear-gradient(180deg, #ffffff 0%, var(--strip) 100%);
}
.merit-login-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px; height: 56px;
  border-radius: 50%;
  background: var(--accent-bg);
  color: var(--accent);
  margin: 0 auto 12px;
}
.merit-login-header h2 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: var(--ink);
}
.merit-login-header p {
  margin: 0;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.45;
}
.merit-login-body {
  padding: 22px 28px 26px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.merit-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.merit-field > label {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
/* Field with leading icon — mirrors the rail-search pattern */
.merit-field-input {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px;
  height: 34px;
  border: 1px solid var(--border-2);
  border-radius: 6px;
  background: #fff;
  transition: border-color 0.1s, box-shadow 0.1s;
}
.merit-field-input:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.merit-field-icon {
  width: 14px; height: 14px;
  color: var(--muted-2);
  flex: 0 0 auto;
}
/* Quasar's <label class="input"> wrapper sits inside .merit-field-input.
   Strip its default chrome so the wrapper provides the border + icon. */
.merit-field-input .input,
.merit-field-input .input .q-field__control,
.merit-field-input .input .q-field__inner {
  width: 100%;
  background: transparent !important;
  border: 0 !important;
  min-height: unset !important;
}
.merit-field-input .input .q-field__control {
  height: 32px !important;
  padding: 0 !important;
}
.merit-field-input .input .q-field__control::before,
.merit-field-input .input .q-field__control::after { display: none !important; }
.merit-field-input .input input {
  padding: 0 !important;
  font-size: 13px !important;
  color: var(--ink) !important;
  background: transparent !important;
  /* Defeat the global `.input input` rule which paints a 1px border +
     30px height + 6px radius — those would render INSIDE our wrapper
     and produce a nested-border look. */
  border: 0 !important;
  border-radius: 0 !important;
  height: auto !important;
  outline: none !important;
  box-shadow: none !important;
}
/* Tame the password-toggle (eye) button that lives in Quasar's append
   slot. Make it inline-sized + transparent so it sits naturally inside
   the wrapper rather than looking like a separate widget. */
.merit-field-input .input .q-field__append {
  padding: 0 !important;
  height: auto !important;
  min-height: unset !important;
  background: transparent !important;
}
.merit-field-input .input .q-field__append .q-icon,
.merit-field-input .input .q-field__append button {
  color: var(--muted-2) !important;
  font-size: 16px !important;
}
.merit-login-btn {
  width: 100%;
  margin-top: 4px;
  justify-content: center !important;
}
.merit-login-error {
  font-size: 12px;
  color: var(--bad);
  background: var(--bad-bg);
  border: 1px solid var(--bad-bd);
  border-radius: 6px;
  padding: 8px 12px;
  margin-top: 4px;
}

/* ---------- Connected view ---------- */
.upload-connected {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
/* margin-bottom removed — outer .upload-shell + .upload-connected gap
   provide consistent spacing between every section */
.merit-status-bar {
  background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 100%);
  border: 1px solid var(--ok-bd);
  border-radius: 8px;
  padding: 10px 14px;
  display: flex; align-items: center; gap: 12px;
}
.merit-status-bar .badge-circle {
  width: 28px; height: 28px;
  border-radius: 50%;
  background: var(--ok);
  color: #fff;
  display: grid; place-items: center;
  flex: 0 0 auto;
}
.merit-status-bar .body { flex: 1; min-width: 0; }
.merit-status-bar .body .t { font-size: 13px; font-weight: 600; color: var(--ink); }
.merit-status-bar .body .s { font-size: 11.5px; color: var(--muted); margin-top: 1px; }

/* ---------- Row grid (shared by pending + recent panels so columns
     align vertically when scrolling between the two tables) ---------- */
/*
   Column blueprint (matches both .upload-row and .upload-header-row):
     1.   28px            — checkbox slot (empty for recent rows)
     2.   60px            — Joint number (mono, 3-digit max)
     3.   minmax(130px, 1fr)   — Serial number / pending; Serial / recent
     4.   minmax(160px, 1.3fr) — Sheets list / pending; Inspection ID / recent
     5.   100px           — Status pill / pending; Date · time / recent
     6.   100px           — Action: empty | View | Retry
   Row padding is 10px 28px 10px 14px — the extra 14px on the right keeps
   the Action column from hugging the panel edge.
*/

/* ---------- Pending uploads list ---------- */
.upload-list {
  /* container for the .upload-row items + .upload-empty placeholder */
}

.upload-row {
  display: grid;
  grid-template-columns: 28px 60px minmax(130px, 1fr) minmax(160px, 1.3fr) 100px 100px;
  align-items: center; gap: 8px;
  padding: 10px 28px 10px 14px;
  border-bottom: 1px solid var(--border);
  font-size: 13px;
  transition: background 0.1s ease;
}
.upload-row:last-child { border-bottom: 0; }
/* Plain hover only on neutral rows. Status-tinted rows get their own
   slightly darker hover state so the tint isn't washed out by .strip. */
.upload-row:hover:not(.uploading):not(.success):not(.error) {
  background: var(--strip);
}
.upload-row.uploading { background: var(--accent-bg); }
.upload-row.uploading:hover { background: oklch(0.93 0.04 264); }
.upload-row.success { background: var(--ok-bg); }
.upload-row.success:hover { background: #dcfce7; }
.upload-row.error { background: var(--bad-bg); }
.upload-row.error:hover { background: #fee2e2; }

.upload-row .num { font-family: 'JetBrains Mono', monospace; font-weight: 600; }
.upload-row .ser { font-family: 'JetBrains Mono', monospace; font-size: 12px; color: var(--muted); }
.upload-row .files-sum { font-size: 12px; color: var(--muted); display: flex; gap: 6px; flex-wrap: wrap; }
.upload-row .right-action {
  text-align: right;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  min-width: 0;
}

/* Inspection ID cell in the recent-uploads table — monospace, truncated
   with ellipsis instead of overflowing the grid track. */
.iid-cell {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.upload-header-row {
  display: grid;
  grid-template-columns: 28px 60px minmax(130px, 1fr) minmax(160px, 1.3fr) 100px 100px;
  align-items: center; gap: 8px;
  padding: 9px 28px 9px 14px;
  background: var(--strip);
  border-bottom: 1px solid var(--border);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  font-weight: 600;
}

/* ---------- Action cell links (View, Retry) ---------- */
.upload-view-link {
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
  text-decoration: none;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.1s, border-color 0.1s;
}
.upload-view-link:hover {
  background: #e0e7ff;
  border-color: #c7d2fe;
}
.upload-view-link:visited { color: var(--accent); }

.upload-retry-link {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 5px;
  font-size: 12px;
  font-weight: 500;
  color: var(--bad);
  background: var(--bad-bg);
  border: 1px solid var(--bad-bd);
  cursor: pointer;
  white-space: nowrap;
  text-decoration: none;
  transition: background 0.1s;
}
.upload-retry-link:hover { background: #fee2e2; }

/* Empty state — matches the rail-empty pattern from the Review tab */
.upload-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 36px 24px;
  text-align: center;
  min-height: 160px;
}
.upload-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.upload-empty-sub {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.45;
  max-width: 360px;
}

/* Sticky-style action bar at the bottom of the pending panel —
   visually distinct from a plain footer (gradient + stronger border) */
.upload-action-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-top: 1px solid var(--border);
  background: linear-gradient(180deg, var(--strip) 0%, #ffffff 100%);
  font-size: 12.5px;
  color: var(--muted);
}
.upload-action-status {
  flex: 1;
  font-variant-numeric: tabular-nums;
}
.upload-action-status strong {
  color: var(--ink);
  font-weight: 600;
}
.upload-action-btn {
  height: 30px !important;
  min-height: 30px !important;
}
.upload-action-btn span { white-space: nowrap; }

/* Legacy login-card class kept harmless in case it's referenced elsewhere */
.login-card {
  width: 360px; flex: 0 0 360px;
}
.login-card .field { margin-bottom: 12px; }
.login-card input.input { width: 100%; }

"""
