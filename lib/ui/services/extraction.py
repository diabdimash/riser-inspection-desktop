"""Extraction service — operations that turn a photo file (or PIL image)
into an :class:`Extraction` plus its associated photo dict.

Two main entry points:

* :func:`extract_one_photo` — async; loads one photo, applies Tesseract
  auto-rotation, calls the vision API, returns a photo dict containing
  the rotated image + the extraction.

* :func:`lazy_load_joint_photos` — sync; loads every photo in a joint
  directory and applies Tesseract rotation only (NO vision-model call). Used by
  views that want to show photos quickly so the user can verify the
  rotation before paying for extraction.

Both produce the same shape of photo dict::

    {"filename": str, "image": PIL.Image | None,
     "type": "UNKNOWN" | "ERROR" | "BOX" | …,
     "extraction": Extraction | None,
     "error": str  # only on the ERROR path
    }

so callers can mutate one in place to add an extraction later (e.g. a
two-stage "auto-rotate first, extract on click" workflow).
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path

from PIL import Image

from ...extraction import extract_from_image

logger = logging.getLogger(__name__)


async def extract_one_photo(photo_path: Path, api_key: str,
                            model: str) -> dict:
    """Load a single photo from disk, auto-rotate via Tesseract, run the
    vision API on it, and return a photo dict (see module docstring).

    ``model`` selects which joint type's vision prompt is used (HMF /
    FTH) and is required — pass the project's ``riser_model`` so
    FT-H joints get the FT-H prompt (zones A–D, DPG location
    vocabulary, etc.). A missing model would silently fall back to
    HMF, which would produce subtly wrong extractions for FT-H
    projects (no DPG, no zone D).

    Auto-rotate is retried up to 3 times. Every other failure returns
    an ``"ERROR"`` photo dict with the exception message in ``error``;
    we never raise out of this function so a single bad photo doesn't
    abort a bulk operation.
    """
    if not model:
        raise ValueError(
            "extract_one_photo requires an explicit 'model' argument; "
            "pass the project's riser_model."
        )
    from ...image_prep import auto_rotate_image

    photo_warnings = []

    try:
        img = Image.open(str(photo_path))
        img.load()
        img = img.copy()
    except Exception as e:
        return {
            "filename": photo_path.name, "image": None,
            "type": "ERROR", "extraction": None, "error": str(e),
            "warnings": photo_warnings,
        }

    rotation_failed = False
    for attempt in range(3):
        try:
            img = auto_rotate_image(img)
            break
        except Exception:
            if attempt == 2:
                logger.warning(
                    "Auto-rotate failed for %s after 3 attempts",
                    photo_path.name,
                )
                rotation_failed = True
    if rotation_failed:
        photo_warnings.append(
            "Auto-rotate failed after 3 attempts; "
            "photo used at original orientation."
        )

    try:
        ex = await asyncio.get_event_loop().run_in_executor(
            None, extract_from_image, img, api_key, model
        )
        return {
            "filename": photo_path.name, "image": img,
            "type": (ex.photo_type or "UNKNOWN").upper(),
            "extraction": ex,
            "warnings": photo_warnings,
            # When THIS photo's extraction was produced. Used to tell
            # newly-arrived photos from ones already reviewed/generated.
            # Stamped only on a fresh extraction; the incremental merge
            # preserves it for kept photos (never re-stamps).
            "extracted_at": datetime.now().isoformat(),
        }
    except Exception as e:
        return {
            "filename": photo_path.name, "image": img,
            "type": "ERROR", "extraction": None, "error": str(e),
            "warnings": photo_warnings,
        }


def lazy_load_joint_photos(joint_dir: Path) -> list:
    """Load every photo file in ``joint_dir`` and apply Tesseract
    auto-rotation. Does NOT call the vision API — extraction stays
    ``None`` on each returned photo dict.

    Designed to run in a thread executor so the UI doesn't freeze on
    slow Tesseract calls — Tesseract probes the image at four
    rotations on a small thumbnail, so wall time is roughly
    ``photos × 0.5–2 s``.

    Returns ``[]`` for missing / empty directories — never raises.
    Errors loading individual files become ``"ERROR"`` photo dicts so
    a single corrupt file doesn't drop the rest.
    """
    from ...image_prep import auto_rotate_image

    photos = []
    if not joint_dir.exists():
        return photos
    photo_files = sorted([
        f for f in joint_dir.iterdir()
        if f.suffix.lower() in (
            ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"
        )
    ])
    from ...slow_io import parallel_map

    def load_one(pf):
        photo_warnings = []
        try:
            img = Image.open(str(pf))
            img.load()
            img = img.copy()
            try:
                img = auto_rotate_image(img)
            except Exception:
                logger.warning(
                    "Auto-rotate failed for %s — using image as-is",
                    pf.name,
                )
                photo_warnings.append(
                    "Auto-rotate failed; photo used at original orientation."
                )
            return {
                "filename": pf.name,
                "image": img,
                "type": "UNKNOWN",
                "extraction": None,
                "warnings": photo_warnings,
            }
        except Exception as e:
            logger.exception("Could not open %s", pf)
            return {
                "filename": pf.name,
                "image": None,
                "type": "ERROR",
                "extraction": None,
                "error": str(e),
                "warnings": photo_warnings,
            }

    # Several at a time: on Google Drive each photo is a download, and the
    # auto-rotate check is a separate program, so one after another is
    # needlessly slow.
    photos.extend(parallel_map(load_one, photo_files))
    return photos