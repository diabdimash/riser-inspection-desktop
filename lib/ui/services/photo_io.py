"""Photo I/O service — PIL image conversion and rotation.

Pure functions: take a PIL.Image, return a transformed result. No state,
no UI dependencies. Used by views to display images and respond to
manual rotation, and by other services that need to feed PIL images
into HTML output.
"""

import base64
import io
import logging
from PIL import Image

logger = logging.getLogger(__name__)


def pil_to_src(img: Image.Image, max_size: int = 900) -> str:
    """Convert a PIL image to a base64 ``data:`` URI suitable for use
    as an ``<img src=…>`` value.

    Resizes (preserving aspect ratio) so the longest edge is at most
    ``max_size`` pixels. JPEG-encoded at quality 85.

    Result memoization
    ------------------
    Encoding (thumbnail + JPEG encode + base64) is CPU-heavy on a
    full-resolution riser photo, and the review tab can call this from a
    timer-driven refresh — so the SAME image gets re-encoded on every
    tick, on the event-loop thread, which janks/freezes the UI. We cache
    the finished data-URI ON the image object, keyed by the parameters
    that affect the output (max_size, size, mode). Re-rendering the same
    photo then returns instantly; a genuinely new image (new extraction,
    or a rotation — ``rotate_image`` returns a NEW object) has no cache
    and is encoded exactly once. The cache lives and dies with the image
    object, so there's no stale-id risk and no global state to manage.

    Mode handling: JPEG can't store alpha or palette modes. RGBA / LA
    images are flattened onto a white background using their own alpha
    as a mask so transparent regions render as white rather than failing
    the encode (or going black on some PIL builds). Palette ('P') images
    go through RGBA so any transparency in their palette is honored.
    CMYK / I / F / 1 modes fall through to a plain convert.
    """
    if img is None:
        return ""

    # Cache key = everything that changes the encoded bytes. img.size and
    # img.mode are cheap to read and guard against an in-place change to
    # the same object; max_size guards against a caller asking for a
    # different target size.
    sig = (max_size, img.size, img.mode)
    cached = getattr(img, "_pil_to_src_cache", None)
    if cached is not None and cached[0] == sig:
        return cached[1]

    # Work on a copy so the caller's cached image is never mutated by
    # thumbnail()/convert() — its identity and contents must stay stable
    # (other renders, rotation, re-extract all rely on it).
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

    # Memoize on the source image. Wrapped in try/except because some
    # exotic PIL subclasses can be slotted/immutable; if we can't attach
    # the attribute we simply don't cache (correctness over speed).
    try:
        img._pil_to_src_cache = (sig, src)
    except Exception:
        pass
    return src


def rotate_image(img: Image.Image, degrees: int) -> Image.Image:
    """Rotate ``img`` by ``degrees`` clockwise (90 / 180 / 270 / -90 …).

    Returns a new image with ``expand=True`` so the canvas grows to
    fit the rotated content (i.e. a portrait photo rotated 90° becomes
    landscape, no cropping).

    PIL's ``rotate`` is counter-clockwise so we negate ``degrees`` —
    callers can think in clockwise terms ("rotate +90 to fix a photo
    lying on its left side").

    The returned image is a NEW object with no ``_pil_to_src_cache``, so
    pil_to_src re-encodes it once (correctly) rather than serving the
    pre-rotation data URI.
    """
    if img is None:
        return img
    return img.rotate(-degrees, expand=True)