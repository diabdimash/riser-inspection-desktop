"""Turns photos upright before extraction, since the model misreads sideways text.

Needs Tesseract. Without it nothing gets rotated (the app warns on project load).
We check PATH and then the default install folders, because the Windows
installer doesn't add itself to PATH.
"""

import os

from PIL import Image

_ROTATION_KEYWORDS = {"BOX", "PIN", "RH", "MT", "LP", "H1", "H2",
                      "TI", "TC", "BM", "EC", "RFID", "LC", "AS"}

_TESSERACT_AVAILABLE = None

# default Tesseract install locations on Windows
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
    """Return 0, 90, 180 or 270: the rotation that makes the most riser keywords readable.

    Returns 0 if Tesseract is missing or nothing matched.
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
    """Rotate the photo upright if we can tell which way is up."""
    if image is None:
        return None
    degrees = detect_text_rotation(image)
    if degrees == 0:
        return image
    return image.rotate(-degrees, expand=True)
