"""Photo frame widget — the photo viewer's main visual block.

Returns the HTML for a single ``.photo-frame`` element with:

* Bezel border
* Photo counter overlay (top-left, e.g. "01 / 04 · BOX")
* Photo image (or empty-state message)
* Optional nav arrows (left/right)
* Optional controls overlay (rotate L/R, expand)

Used wherever we render a single photo with the standard chrome:
Review tab, Single tab joint mode. The Single tab single mode uses
just the ``photo-mock`` inner block since it doesn't need nav arrows.

The element-creation functions for buttons (``ui.element('button')…``)
still live in views/ since they need NiceGUI to wire ``.on('click', …)``
later. This widget produces the photo-mock + bezel + counter as a
plain HTML string for ``ui.html(...)`` to render.
"""


def empty_photo_html(message: str = "Select a joint from the left rail.") -> str:
    """Empty-state photo mock — placeholder when no image is loaded."""
    return (
        '<div class="photo-mock">'
        '<div style="color:#94a3b8;text-align:center;font-size:13px;">'
        f'{message}'
        '</div></div>'
    )


def photo_mock_html(src: str, *, expandable: bool = True) -> str:
    """Photo mock with image. ``src`` is a data URI from pil_to_src.

    ``expandable=True`` adds a click handler that triggers the
    fullscreen viewer (via the global ``window.__fs_open`` JS bridge).
    """
    if expandable:
        return (
            f'<div class="photo-mock" '
            f'onclick="window.__fs_open && window.__fs_open()" '
            f'title="Click to expand">'
            f'<img src="{src}" />'
            f'</div>'
        )
    return f'<div class="photo-mock"><img src="{src}" /></div>'


def photo_counter_html(idx: int, total: int, ptype: str = "—") -> str:
    """Top-left photo counter overlay text."""
    if total <= 0:
        return '<span class="photo-counter">— / — · —</span>'
    return (
        '<span class="photo-counter">'
        f'{idx + 1:02d} / {total:02d} · {ptype}</span>'
    )


def filmstrip_thumbs_html(photos: list, active_idx: int,
                          on_click_js: str = "window.__strip_pick",
                          spec=None) -> str:
    """Build the filmstrip thumbnail strip HTML.

    Each thumb emits a click event via the JS bridge ``on_click_js(i)``;
    callers wire that to a ``ui.on('event_name', handler)`` registration
    on their side. Defaults to ``window.__strip_pick`` (Review tab).

    Photos with extraction warnings get a ``.has-warn`` class so CSS
    can put a small alert dot in the corner.

    ``spec`` is passed through to ``get_warnings`` so per-model component
    vocabulary renders correctly in warning text. Defaults to HMF.
    """
    from ..services.warnings import get_warnings  # local import to avoid cycles
    from ..services.photo_io import pil_to_src

    thumbs = []
    for i, p in enumerate(photos):
        cls = "fs-thumb"
        if i == active_idx:
            cls += " active"
        if get_warnings(p.get("extraction"), spec=spec):
            cls += " has-warn"
        ptype = (p.get("type") or "—").upper()
        src = pil_to_src(p["image"]) if p.get("image") else None
        inner = f'<img src="{src}" />' if src else ''
        thumbs.append(
            f'<div class="{cls}" data-idx="{i}" '
            f'onclick="{on_click_js} && {on_click_js}({i})">'
            f'{inner}'
            f'<span class="seq">{i + 1:02d}</span>'
            f'<span class="typ">{ptype}</span>'
            f'</div>'
        )
    return "".join(thumbs)