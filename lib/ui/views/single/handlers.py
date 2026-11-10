"""Single tab event handler helpers.

Hosts the small, cross-mode handlers that belong neither to single-
photo mode nor joint mode exclusively:

* :func:`switch_mode`     — toggle between single-photo and joint
                            modes (segmented control handler)
* :func:`set_btn_enabled` — utility to enable / disable buttons
                            without messing up their CSS classes

The larger workflow handlers (``on_upload_single``, ``on_extract``,
``on_generate``, ``on_extract_joint``, ``on_generate_joint``,
``on_joint_upload``, ``_on_finding_*``) currently live as inner
functions inside ``build_single`` because they share a deep closure
over per-mode mutable state (the photo image, extraction, findings
buffer, dirty flag, sheet path, joint photos list, etc.) and per-
mode UI element refs (~20 each). Extracting them into module-level
functions taking the closures as parameters would either be a thread
of 20+ args per call or a full ``ctx``-dict refactor — see
``views/review/handlers.py`` for the same pattern applied there.

The HTML builders for each mode live in their own files
(``single_mode.py``, ``joint_mode.py``); ``view.py`` owns the layout
build, the closure state, and the workflow handlers.
"""

from typing import Any
from .single_mode import mode_segment_html


def switch_mode(state: dict, ctx: dict, new_mode: str) -> None:
    """Switch between 'single' and 'joint' modes.

    Updates the segmented control's HTML, swaps which mode's config
    + result panels are visible, and updates the config column title.

    ``state`` is the build_single state dict (must carry ``"mode"``).
    ``ctx`` must hold these UI element refs (populated during layout
    build):

    * ``mode_segment``         — ui.html for the segmented control
    * ``single_config``        — single-mode config panel
    * ``single_result``        — single-mode result panel
    * ``joint_config``         — joint-mode config panel
    * ``joint_result``         — joint-mode result panel
    * ``config_title_h2``      — config column header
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
    """Enable or disable a NiceGUI button without disturbing its
    CSS classes. Toggles the ``disabled`` Quasar prop only."""
    if enabled:
        btn.props(remove='disabled')
    else:
        btn.props('disabled')
