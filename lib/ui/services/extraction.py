"""Load photos, rotate them upright and run the vision model on them.

Both functions return the same photo dict shape ({filename, image, type,
extraction, error}), so a rotated-only photo can get its extraction added later.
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
    """Load one photo, rotate it upright, run the vision model, return a photo dict.

    model is required (the project's riser_model); otherwise FT-H joints
    would get the HMF prompt. Failures come back as an ERROR dict instead
    of raising, so one bad photo doesn't stop a bulk run.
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
            # Only set on a fresh extraction; used to flag new photos.
            "extracted_at": datetime.now().isoformat(),
        }
    except Exception as e:
        return {
            "filename": photo_path.name, "image": img,
            "type": "ERROR", "extraction": None, "error": str(e),
            "warnings": photo_warnings,
        }


def lazy_load_joint_photos(joint_dir: Path) -> list:
    """Load and rotate every photo in joint_dir, without calling the vision model.

    Run it off the UI thread, Tesseract takes 0.5 to 2 s per photo.
    Bad files come back as ERROR dicts; a missing folder gives [].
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

    # In parallel: each photo is a Drive download plus a Tesseract run.
    photos.extend(parallel_map(load_one, photo_files))
    return photos