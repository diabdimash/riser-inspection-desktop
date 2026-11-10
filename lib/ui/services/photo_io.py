"""Turn PIL images into img src data URIs, and rotate them."""

import base64
import io
import logging
from PIL import Image

logger = logging.getLogger(__name__)


def pil_to_src(img: Image.Image, max_size: int = 900) -> str:
    """JPEG data URI for the image, longest edge at most max_size.

    Encoding a full-size photo is slow and the review tab redraws on a timer,
    so the result is cached on the image object itself. Transparent images
    are flattened onto white since JPEG has no alpha.
    """
    if img is None:
        return ""

    # cache key: anything that changes the output
    sig = (max_size, img.size, img.mode)
    cached = getattr(img, "_pil_to_src_cache", None)
    if cached is not None and cached[0] == sig:
        return cached[1]

    # thumbnail() works in place, so copy first; the caller's image must not change.
    work = img
    if max(work.size) > max_size:
        work = work.copy()
        work.thumbnail((max_size, max_size))
    if work.mode == "P":
        work = work.convert("RGBA")
    if work.mode in ("RGBA", "LA"):
        bg = Image.new("RGB", work.size, (255, 255, 255))
        bg.paste(work, mask=work.split()[-1])
        work = bg
    elif work.mode != "RGB":
        work = work.convert("RGB")
    buf = io.BytesIO()
    work.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode()
    src = f"data:image/jpeg;base64,{b64}"

    # some PIL objects won't take new attributes; then we just don't cache
    try:
        img._pil_to_src_cache = (sig, src)
    except Exception:
        pass
    return src


def rotate_image(img: Image.Image, degrees: int) -> Image.Image:
    """Rotate clockwise by degrees, growing the canvas so nothing is cropped.

    Returns a new image, so pil_to_src won't reuse the old cached URI.
    """
    if img is None:
        return img
    return img.rotate(-degrees, expand=True)