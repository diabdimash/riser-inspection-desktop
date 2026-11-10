"""Fullscreen photo viewer on the Review tab, with fixed zoom steps (-1 means fit)."""

from nicegui import ui

from ...services.photo_io import pil_to_src


# Zoom factors. -1 (fit) isn't in here.
_ZOOM_STEPS = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]


def build_fullscreen_dialog(ctx: dict) -> None:
    """Build the fullscreen dialog and put its elements on `ctx`. Call once."""
    ctx["fs_state"] = {"zoom": 1.0, "src": "", "title": ""}

    with ui.dialog().props("maximized persistent") as fs_dialog:
        with ui.element("div").classes("fs-viewer"):
            with ui.element("div").classes("fs-toolbar"):
                ctx["fs_title_html"] = ui.html(
                    '<span class="fs-title">—</span>'
                )
                ui.element("div").classes("fs-spacer")
                ctx["fs_btn_zoom_out"] = ui.element("button") \
                    .classes("fs-btn").props('title="Zoom out"')
                with ctx["fs_btn_zoom_out"]:
                    ui.html(
                        '<svg viewBox="0 0 24 24" fill="none" '
                        'stroke="currentColor" stroke-width="2.4" '
                        'stroke-linecap="round" '
                        'style="width:14px;height:14px;">'
                        '<line x1="5" y1="12" x2="19" y2="12"/></svg>'
                    )
                ctx["fs_zoom_label"] = ui.html(
                    '<span class="fs-zoom-label">100%</span>'
                )
                ctx["fs_btn_zoom_in"] = ui.element("button") \
                    .classes("fs-btn").props('title="Zoom in"')
                with ctx["fs_btn_zoom_in"]:
                    ui.html(
                        '<svg viewBox="0 0 24 24" fill="none" '
                        'stroke="currentColor" stroke-width="2.4" '
                        'stroke-linecap="round" '
                        'style="width:14px;height:14px;">'
                        '<line x1="5" y1="12" x2="19" y2="12"/>'
                        '<line x1="12" y1="5" x2="12" y2="19"/></svg>'
                    )
                ctx["fs_btn_fit"] = ui.element("button").classes("fs-btn")
                with ctx["fs_btn_fit"]:
                    ui.html('<span>Fit</span>')
                ctx["fs_btn_100"] = ui.element("button").classes("fs-btn")
                with ctx["fs_btn_100"]:
                    ui.html('<span>100%</span>')
                ctx["fs_btn_close"] = ui.element("button") \
                    .classes("fs-btn").props('title="Close (Esc)"')
                with ctx["fs_btn_close"]:
                    ui.html(
                        '<svg viewBox="0 0 24 24" fill="none" '
                        'stroke="currentColor" stroke-width="2.4" '
                        'stroke-linecap="round" '
                        'style="width:14px;height:14px;">'
                        '<line x1="18" y1="6" x2="6" y2="18"/>'
                        '<line x1="6" y1="6" x2="18" y2="18"/></svg>'
                    )
            with ui.element("div").classes("fs-canvas"):
                ctx["fs_image_html"] = ui.html('')

    ctx["fs_dialog"] = fs_dialog

    # window.__fs_open() is called when the photo is clicked. The handler is set up in wire().
    ui.add_body_html(
        '<script>'
        'window.__fs_open = function(){'
        '  if (window.emitEvent) window.emitEvent("fs_open");'
        '};'
        '</script>'
    )


def wire(state, ctx: dict):
    """Hook up the zoom, close and open handlers. Returns `fs_open` for the expand button."""

    def render():
        z = ctx["fs_state"]["zoom"]
        src = ctx["fs_state"]["src"]
        if not src:
            ctx["fs_image_html"].content = ''
            return
        if z < 0:
            ctx["fs_image_html"].content = (
                f'<img src="{src}" '
                f'style="max-width:100vw;max-height:calc(100vh - 52px);'
                f'width:auto;height:auto;object-fit:contain;" />'
            )
            ctx["fs_zoom_label"].content = (
                '<span class="fs-zoom-label">Fit</span>'
            )
        else:
            pct = int(z * 100)
            ctx["fs_image_html"].content = (
                f'<img src="{src}" '
                f'style="width:{pct}vw;max-width:none;height:auto;" />'
            )
            ctx["fs_zoom_label"].content = (
                f'<span class="fs-zoom-label">{pct}%</span>'
            )

    def fs_open():
        short = ctx["selected"]["short"]
        if not short:
            return
        js = state.get_joint(short)
        idx = ctx["photo_idx"]["value"]
        if not js.photos or idx >= len(js.photos):
            return
        p = js.photos[idx]
        if not p.get("image"):
            ui.notify("No image to display", type="warning")
            return
        ctx["fs_state"]["src"] = pil_to_src(p["image"])
        ctx["fs_state"]["zoom"] = -1  # start at fit
        ptype = (p.get("type") or "—").upper()
        ctx["fs_title_html"].content = (
            f'<span class="fs-title">'
            f'{p.get("filename", "?")} · {ptype} · Joint {short}</span>'
        )
        render()
        ctx["fs_dialog"].open()

    def fs_zoom_step(direction: int):
        cur = ctx["fs_state"]["zoom"]
        if cur < 0:
            cur = 1.0
        if direction > 0:
            nxt = next(
                (s for s in _ZOOM_STEPS if s > cur + 0.01),
                _ZOOM_STEPS[-1]
            )
        else:
            nxt = next(
                (s for s in reversed(_ZOOM_STEPS) if s < cur - 0.01),
                _ZOOM_STEPS[0]
            )
        ctx["fs_state"]["zoom"] = nxt
        render()

    def fs_set(zoom_value: float):
        ctx["fs_state"]["zoom"] = zoom_value
        render()

    ui.on("fs_open", lambda e: fs_open())
    ctx["fs_btn_zoom_in"].on("click", lambda: fs_zoom_step(+1))
    ctx["fs_btn_zoom_out"].on("click", lambda: fs_zoom_step(-1))
    ctx["fs_btn_fit"].on("click", lambda: fs_set(-1))
    ctx["fs_btn_100"].on("click", lambda: fs_set(1.0))
    ctx["fs_btn_close"].on("click", ctx["fs_dialog"].close)

    return fs_open
