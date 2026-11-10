"""Photo viewer HTML: photo or placeholder, counter and filmstrip.

The buttons (arrows, rotate, expand) are made in the views, since they
need NiceGUI click handlers.
"""


def empty_photo_html(message: str = "Select a joint from the left rail.") -> str:
    """Placeholder when no image is loaded."""
    return (
        '<div class="photo-mock">'
        '<div style="color:#94a3b8;text-align:center;font-size:13px;">'
        f'{message}'
        '</div></div>'
    )


def photo_mock_html(src: str, *, expandable: bool = True) -> str:
    """Photo with image. `src` is a data URI from pil_to_src.

    `expandable=True` opens the fullscreen viewer on click (window.__fs_open).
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
    """Top-left counter, e.g. "01 / 04 · BOX"."""
    if total <= 0:
        return '<span class="photo-counter">— / — · —</span>'
    return (
        '<span class="photo-counter">'
        f'{idx + 1:02d} / {total:02d} · {ptype}</span>'
    )


def filmstrip_thumbs_html(photos: list, active_idx: int,
                          on_click_js: str = "window.__strip_pick",
                          spec=None) -> str:
    """Filmstrip thumbnails.

    Clicking a thumb calls `on_click_js(i)` (window.__strip_pick by default).
    Photos with warnings get `.has-warn` for the little alert dot. `spec` is
    for the warning text, HMF by default.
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