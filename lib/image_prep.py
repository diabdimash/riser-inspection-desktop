"""Photo preparation — orientation correction before extraction.

Riser photos arrive at arbitrary rotations depending on how the inspector
held the camera. The vision model reads painted markings far more reliably
when the text is upright, so every photo is auto-rotated on the way in.

Tesseract OCR is required for this: without it detection returns 0 (no
rotation) so the app still runs, but sideways photos are read sideways
and misread. It is looked for on the PATH and then in the folders the
Windows installer uses, which it does not add to the PATH by itself.
The app warns when a project is loaded if Tesseract cannot be found.

Previously lived in ``lib/batch.py``; it was the only part of that module
still in use once the batch UI was retired.
"""

import os

from PIL import Image

_ROTATION_KEYWORDS = {"BOX", "PIN", "RH", "MT", "LP", "H1", "H2",
                      "TI", "TC", "BM", "EC", "RFID", "LC", "AS"}

_TESSERACT_AVAILABLE = None

# Where the Windows installer puts Tesseract.
_WINDOWS_INSTALLS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
)


def _check_tesseract():
    global _TESSERACT_AVAILABLE
    if _TESSERACT_AVAILABLE is not None:
        return _TESSERACT_AVAILABLE
    _TESSERACT_AVAILABLE = False
    try:
        import pytesseract
    except ImportError:
        return False
    try:
        pytesseract.get_tesseract_version()
        _TESSERACT_AVAILABLE = True
        return True
    except Exception:
        pass
    for path in _WINDOWS_INSTALLS:
        if os.path.isfile(path):
            pytesseract.pytesseract.tesseract_cmd = path
            try:
                pytesseract.get_tesseract_version()
                _TESSERACT_AVAILABLE = True
                break
            except Exception:
                continue
    return _TESSERACT_AVAILABLE


def tesseract_found() -> bool:
    """Whether photos can be turned upright before reading."""
    return _check_tesseract()


def detect_text_rotation(image: Image.Image) -> int:
    """Detect the rotation needed to make text upright.

    Uses Tesseract OCR at 4 rotations on a small inverted crop,
    looking for known riser keywords. Returns 0, 90, 180, or 270.

    Returns 0 if Tesseract is not installed or detection fails.
    """
    if not _check_tesseract():
        return 0

    import pytesseract
    from PIL import ImageOps, ImageEnhance

    small = image.copy()
    small.thumbnail((500, 500), Image.LANCZOS)
    w, h = small.size
    crop = small.crop((0, 0, w, int(h * 0.35)))

    best_rot, best_score = 0, -1
    for degrees in [0, 90, 180, 270]:
        rotated = crop.rotate(-degrees, expand=True) if degrees else crop
        inv = ImageOps.invert(rotated.convert("L"))
        enhanced = ImageEnhance.Contrast(inv).enhance(2.5)
        try:
            text = pytesseract.image_to_string(
                enhanced, config="--psm 6 --oem 3"
            ).upper()
        except Exception:
            text = ""
        score = sum(1 for kw in _ROTATION_KEYWORDS if kw in text)
        if score > best_score:
            best_score = score
            best_rot = degrees

    return best_rot if best_score > 0 else 0


def auto_rotate_image(image: Image.Image) -> Image.Image:
    """Detect text rotation and apply it. Returns the rotated image."""
    if image is None:
        return None
    degrees = detect_text_rotation(image)
    if degrees == 0:
        return image
    return image.rotate(-degrees, expand=True)
