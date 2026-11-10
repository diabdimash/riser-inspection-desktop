"""The 4 steps at the top of the Review tab: extract, review, generate, upload.

Done steps get a check, the next one is active. With a joint selected
there's also a chip on the right with its number, serial and status.
"""

from typing import Optional

from ..state import AppState
from ..theme.badges import status_pill


def stepper_html(short: Optional[str], status: str,
                 state: AppState = None) -> str:
    """Stepper HTML. `short=None` means no joint, all steps pending.
    `state` is only needed for the serial number."""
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

    # active = first one not done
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
