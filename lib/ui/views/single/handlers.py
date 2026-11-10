"""Small handlers shared by both Single tab modes.

The big workflow handlers stay as closures in view.build_single, they share
too much per-mode state to pull out cleanly.
"""

from typing import Any
from .single_mode import mode_segment_html


def switch_mode(state: dict, ctx: dict, new_mode: str) -> None:
    """Switch between 'single' and 'joint' mode and swap the visible panels.

    ctx needs mode_segment, single_config, single_result, joint_config,
    joint_result and config_title_h2.
    """
    if new_mode == state["mode"]:
        return
    state["mode"] = new_mode
    ctx["mode_segment"].content = mode_segment_html(new_mode)
    if new_mode == "single":
        ctx["single_config"].classes(remove="hidden")
        ctx["single_result"].classes(remove="hidden")
        ctx["joint_config"].classes(add="hidden")
        ctx["joint_result"].classes(add="hidden")
        ctx["config_title_h2"].content = '<h2>Spot check</h2>'
    else:
        ctx["single_config"].classes(add="hidden")
        ctx["single_result"].classes(add="hidden")
        ctx["joint_config"].classes(remove="hidden")
        ctx["joint_result"].classes(remove="hidden")
        ctx["config_title_h2"].content = '<h2>Joint check</h2>'


def set_btn_enabled(btn: Any, enabled: bool) -> None:
    """Enable or disable a button via the Quasar disabled prop, classes untouched."""
    if enabled:
        btn.props(remove='disabled')
    else:
        btn.props('disabled')
