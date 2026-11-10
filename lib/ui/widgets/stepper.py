"""Workflow stepper widget — 4-step progress indicator at the top of
the Review tab.

Steps are: Extracted → Review findings → Generate sheets → Upload.
The "active" step is the next one not yet done; previous steps are
marked done with a checkmark; pending steps show their number.

When a joint is selected, the stepper also shows a small chip to the
far right with the joint's short number, serial, and status pill.

Pure function — takes status string + AppState (for serial lookup),
returns an HTML string.
"""

from typing import Optional

from ..state import AppState
from ..theme.badges import status_pill


def stepper_html(short: Optional[str], status: str,
                 state: AppState = None) -> str:
    """Build the workflow stepper HTML.

    :param short:   selected joint's short number, or ``None`` for the
                    "no joint selected" rendering (all steps pending).
    :param status:  one of ``"not_started" | "incomplete" | "ready" |
                    "extracted" | "generated" | "uploaded"``.
    :param state:   optional AppState — needed to look up the joint's
                    serial number for the right-side chip.
    """
    is_extracted = status in ("extracted", "generated", "uploaded")
    is_generated = status in ("generated", "uploaded")
    is_uploaded = status == "uploaded"

    def step(num, label, done=False, active=False):
        cls = "step"
        if done:
            cls += " done"
        elif active:
            cls += " active"
        if done:
            inner = ('<svg class="icon" viewBox="0 0 24 24" '
                     'style="width:11px;height:11px;">'
                     '<polyline points="20 6 9 17 4 12"/></svg>')
        else:
            inner = str(num)
        return (f'<div class="{cls}">'
                f'<span class="num">{inner}</span>'
                f'<span class="lbl">{label}</span>'
                f'</div>')

    # Active step is the next one not yet done
    if not is_extracted:
        active_step = 1
    elif not is_generated:
        active_step = 2
    elif not is_uploaded:
        active_step = 3
    else:
        active_step = 4

    parts = [
        step(1, "Extracted", done=is_extracted, active=False),
        '<span class="step-divider"></span>',
        step(2, "Review findings", done=is_generated,
             active=(active_step == 2 and is_extracted)),
        '<span class="step-divider"></span>',
        step(3, "Generate sheets", done=is_generated,
             active=(active_step == 3)),
        '<span class="step-divider"></span>',
        step(4, "Upload", done=is_uploaded, active=(active_step == 4)),
    ]
    parts.append('<div style="flex:1;"></div>')

    if short:
        serial = ""
        if state and state.project:
            serial = state.project.joint_dict.get(short, "")
        parts.append(
            '<div class="stepper-active">'
              f'<span class="text-mono" style="font-weight:600;font-size:13px;">'
              f'{short}</span>'
              + (f'<span class="text-muted small">{serial}</span>'
                 if serial else '')
              + f'{status_pill(status)}'
            '</div>'
        )

    return f'<div class="stepper">{"".join(parts)}</div>'
