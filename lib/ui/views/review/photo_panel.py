"""Photo viewer panel for the Review tab.

The middle section of the review tab's main column. Contains:

* Photo frame — bezel, image, photo counter overlay, controls overlay
  (rotate L / rotate R / expand to fullscreen), nav arrows
* Filmstrip — vertical thumbnail strip on the right of the photo frame
* Info bar — pill row showing File / Type / Joint / RFID
* Warn strip — yellow alert banner under the photo

Public API:

* :func:`build` — create the layout under the current parent and
  store element refs onto ``ctx``.
* :func:`render` — update the panel from current state (called by
  the master ``render_active`` in handlers.py).
"""

import logging

from nicegui import ui

from ...state import AppState, is_new_photo
from ...services.photo_io import pil_to_src
from ...services.warnings import get_warnings
from ...widgets.photo_info import photo_info_html
from ...widgets.warn_strip import warn_strip
from ...widgets.empty_states import no_photo_loaded

logger = logging.getLogger(__name__)


def build(state: AppState, ctx: dict) -> None:
    """Build the photo section under the current parent.

    Stores onto ``ctx``: ``photo_section``, ``photo_frame``,
    ``counter_html``, ``btn_rot_left``, ``btn_rot_right``,
    ``btn_expand``, ``photo_mock``, ``btn_prev``, ``btn_next``,
    ``filmstrip_inner``, ``info_html``, ``btn_reextract``, ``warn_html``.
    """
    photo_section = ui.element("div").classes("photo-section")
    ctx["photo_section"] = photo_section
    with photo_section:
        # Side-by-side: photo on the left, vertical filmstrip on the right
        with ui.element("div").classes("photo-row"):
            photo_frame = ui.element("div").classes("photo-frame")
            ctx["photo_frame"] = photo_frame
            with photo_frame:
                ui.html('<div class="bezel"></div>')
                ctx["counter_html"] = ui.html(
                    '<span class="photo-counter">— / — · —</span>'
                )
                with ui.element("div").classes("photo-controls-overlay"):
                    ctx["btn_rot_left"] = ui.element("button") \
                        .classes("ico-btn").props('title="Rotate -90°"')
                    with ctx["btn_rot_left"]:
                        ui.html(
                            '<svg class="icon" '
                            'style="width:13px;height:13px;" '
                            'viewBox="0 0 24 24">'
                            '<polyline points="1 4 1 10 7 10"/>'
                            '<path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>'
                            '</svg>'
                        )
                    ctx["btn_rot_right"] = ui.element("button") \
                        .classes("ico-btn").props('title="Rotate +90°"')
                    with ctx["btn_rot_right"]:
                        ui.html(
                            '<svg class="icon" '
                            'style="width:13px;height:13px;" '
                            'viewBox="0 0 24 24">'
                            '<polyline points="23 4 23 10 17 10"/>'
                            '<path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>'
                            '</svg>'
                        )
                    ctx["btn_expand"] = ui.element("button") \
                        .classes("ico-btn").props('title="Expand / Zoom"')
                    with ctx["btn_expand"]:
                        ui.html(
                            '<svg class="icon" '
                            'style="width:13px;height:13px;" '
                            'viewBox="0 0 24 24">'
                            '<polyline points="15 3 21 3 21 9"/>'
                            '<polyline points="9 21 3 21 3 15"/>'
                            '<line x1="21" y1="3" x2="14" y2="10"/>'
                            '<line x1="3" y1="21" x2="10" y2="14"/></svg>'
                        )
                # photo_mock click also opens fullscreen (cursor: zoom-in)
                ctx["photo_mock"] = ui.html(
                    '<div class="photo-mock" '
                    'onclick="window.__fs_open && window.__fs_open()">'
                    '<div style="color:#94a3b8;text-align:center;'
                    'font-size:13px;">'
                    'Select a joint from the left rail.'
                    '</div></div>'
                )
                ctx["btn_prev"] = ui.element("button") \
                    .classes("nav-arrow left") \
                    .props('aria-label="Previous photo"')
                with ctx["btn_prev"]:
                    ui.html(
                        '<svg class="icon" '
                        'style="width:18px;height:18px;" '
                        'viewBox="0 0 24 24">'
                        '<polyline points="15 18 9 12 15 6"/></svg>'
                    )
                ctx["btn_next"] = ui.element("button") \
                    .classes("nav-arrow right") \
                    .props('aria-label="Next photo"')
                with ctx["btn_next"]:
                    ui.html(
                        '<svg class="icon" '
                        'style="width:18px;height:18px;" '
                        'viewBox="0 0 24 24">'
                        '<polyline points="9 18 15 12 9 6"/></svg>'
                    )
            # filmstrip — class is on the ui.html element directly so
            # the thumbs become DIRECT children of .filmstrip and the
            # flex layout actually applies to them. (Wrapping in
            # ui.element + ui.html added an extra div that broke flex.)
            ctx["filmstrip_inner"] = ui.html('').classes("filmstrip")
        # photo info bar
        with ui.element("div").classes("photo-info"):
            ctx["info_html"] = ui.html('')
            with ui.element("div").classes("right"):
                # Force a full re-extraction of every photo in the joint
                # (ignores the incremental skip). Secondary styling — it's
                # the deliberate "redo everything" escape hatch.
                ctx["btn_reextract_all"] = ui.element("button") \
                    .classes("btn sm") \
                    .style("min-width:104px;justify-content:center;")
                with ctx["btn_reextract_all"]:
                    ui.html("Re-extract all")
                ctx["btn_reextract"] = ui.element("button") \
                    .classes("btn sm primary") \
                    .style("min-width:96px;justify-content:center;")
                with ctx["btn_reextract"]:
                    ui.html("Re-extract")
        # warn strip
        ctx["warn_html"] = ui.html('')


def render(state: AppState, ctx: dict) -> None:
    """Update the photo viewer from the current selection + photo idx.

    No selection / no project → empty state. Selected joint with no
    photos → "Not extracted" placeholder. Otherwise: render frame +
    filmstrip + info pills + warn strip from the active photo.
    """
    from ....models import get_spec

    short = ctx["selected"]["short"]
    if not short or not state.project:
        ctx["counter_html"].content = (
            '<span class="photo-counter">— / — · —</span>'
        )
        ctx["photo_mock"].content = no_photo_loaded(
            "Select a joint from the left rail."
        )
        ctx["filmstrip_inner"].content = ''
        ctx["info_html"].content = (
            '<div class="info-pills">'
            '<div class="info-pill">'
            '<span class="text-muted">No photo selected</span>'
            '</div></div>'
        )
        ctx["warn_html"].content = ''
        return

    # Project's spec — fed into get_warnings so per-finding warnings get
    # the right component names for FT-H / future models.
    spec = get_spec(state.project.riser_model)

    js = state.get_joint(short)
    photos = js.photos
    idx = ctx["photo_idx"]["value"]
    if photos:
        idx = max(0, min(idx, len(photos) - 1))
        ctx["photo_idx"]["value"] = idx

    if photos:
        p = photos[idx]
        # "New since last sheets" reference: photos extracted after the
        # joint was last generated need review. Read the last-generation
        # time from the cached detail record (warmed by prime) — NOT a
        # live scandir, which on Google Drive froze every joint switch.
        last_gen = state.detail_of(short).get("last_generated")
        new_total = sum(1 for pp in photos if is_new_photo(pp, last_gen))
        pending_total = sum(1 for pp in photos if pp.get("pending"))
        new_note = (
            f' · <span class="counter-new">{new_total} new to '
            f'review</span>' if new_total else ''
        )
        pend_note = (
            f' · <span class="counter-pending">{pending_total} not '
            f'extracted</span>' if pending_total else ''
        )
        ctx["counter_html"].content = (
            f'<span class="photo-counter">'
            f'{idx + 1:02d} / {len(photos):02d} · '
            f'{(p.get("type") or "—").upper()}</span>{new_note}{pend_note}'
        )
        if p.get("image"):
            src = pil_to_src(p["image"])
            ctx["photo_mock"].content = (
                f'<div class="photo-mock" '
                f'onclick="window.__fs_open && window.__fs_open()" '
                f'title="Click to expand">'
                f'<img src="{src}" />'
                f'</div>'
            )
        else:
            ctx["photo_mock"].content = (
                '<div class="photo-mock">'
                '<div style="color:#94a3b8;font-size:13px;">'
                'No image available'
                '</div></div>'
            )
        # Filmstrip — each thumb emits 'filmstrip_pick' with its index
        thumbs = []
        for i, pp in enumerate(photos):
            cls = "fs-thumb"
            if i == idx:
                cls += " active"
            if get_warnings(pp.get("extraction"), spec=spec):
                cls += " has-warn"
            is_pending = pp.get("pending")
            is_new = (not is_pending) and is_new_photo(pp, last_gen)
            if is_new:
                cls += " is-new"
            if is_pending:
                cls += " is-pending"
            ptype = (pp.get("type") or "—").upper()
            src = pil_to_src(pp["image"]) if pp.get("image") else None
            inner = f'<img src="{src}" />' if src else ''
            if is_pending:
                tag = '<span class="pending-tag">NEW</span>'
            elif is_new:
                tag = '<span class="new-tag">NEW</span>'
            else:
                tag = ''
            thumbs.append(
                f'<div class="{cls}" data-idx="{i}" '
                f'onclick="window.__strip_pick && window.__strip_pick({i})">'
                f'{inner}'
                f'<span class="seq">{i + 1:02d}</span>'
                f'<span class="typ">{ptype}</span>'
                f'{tag}'
                f'</div>'
            )
        ctx["filmstrip_inner"].content = "".join(thumbs)
        ctx["info_html"].content = photo_info_html(
            p, joint_short=short,
            editable=not state.is_uploaded(short),
        )
        # Warning strip
        warns = get_warnings(p.get("extraction"), spec=spec)
        ctx["warn_html"].content = warn_strip(warns) if warns else ''
    else:
        ctx["counter_html"].content = (
            '<span class="photo-counter">— / — · —</span>'
        )
        ctx["photo_mock"].content = (
            '<div class="photo-mock">'
            '<div style="color:#94a3b8;text-align:center;font-size:13px;">'
            'No photos extracted yet.<br/>Use Bulk extract above.'
            '</div></div>'
        )
        ctx["filmstrip_inner"].content = ''
        # Brief info bar showing the joint number
        from ...theme.icons import ICON_JOINT
        ctx["info_html"].content = (
            '<div class="info-pills">'
            f'<div class="info-pill">{ICON_JOINT}'
            f'<span class="k">Joint</span>'
            f'<span class="v mono">{short}</span></div>'
            '<div class="info-pill">'
            '<span class="text-muted">Not extracted yet</span>'
            '</div>'
            '</div>'
        )
        ctx["warn_html"].content = ''