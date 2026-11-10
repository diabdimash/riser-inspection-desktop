"""Workflow stepper CSS — 4-step progress indicator at the top of
the Review tab. Steps: Extracted → Review findings → Generate sheets
→ Upload."""

CSS = r"""
.stepper {
  display: flex; align-items: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 16px;
  gap: 0;
  margin-bottom: 8px;
  overflow-x: auto;
  min-height: 48px;
  box-sizing: border-box;
}
.step {
  display: flex; align-items: center; gap: 10px;
  color: var(--muted-2);
  font-size: 12.5px;
  flex: 0 0 auto;
}
.step + .step { margin-left: 8px; }
.step .num {
  width: 22px; height: 22px; border-radius: 50%;
  border: 1.5px solid var(--border-2);
  display: grid; place-items: center;
  font-size: 11px; font-weight: 600; color: var(--muted);
  background: #fff;
}
.step .lbl { font-weight: 500; }
.step.done { color: var(--ok); }
.step.done .num { background: var(--ok); border-color: var(--ok); color: #fff; }
.step.active { color: var(--ink); }
.step.active .num { background: var(--accent); border-color: var(--accent); color: #fff; box-shadow: 0 0 0 3px var(--accent-bg); }
.step-divider {
  flex: 1; min-width: 24px;
  height: 1px; background: var(--border);
  margin: 0 12px;
}
.step.done + .step-divider { background: var(--ok-bd); }
.stepper-active {
  display: flex; align-items: center; gap: 10px;
  padding-left: 16px; border-left: 1px solid var(--border);
}
.stepper-active .lbl-up {
  font-size: 11px; color: var(--muted-2); text-transform: uppercase;
  letter-spacing: 0.06em; font-weight: 500;
}
.stepper-active .lbl-mn {
  font-size: 13px; font-weight: 600;
}

/* Photo viewer */
"""
