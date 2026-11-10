"""Backward-compat shim — re-exports moved helpers from ``services``.

Originally ``helpers.py`` was the catch-all utility module: image
conversion, Excel preview, warning collection. Those each have their
own home now under ``services/`` (one file per concern, see
``services/__init__.py``).

This module exists so old imports keep working::

    from .helpers import pil_to_src, rotate_image, get_warnings, get_excel_preview

still resolves. New code should import from the explicit service module
instead — ``from .services.photo_io import pil_to_src``, etc.
"""

from .services.photo_io import pil_to_src, rotate_image
from .services.warnings import get_warnings
from .services.excel_preview import get_excel_preview

__all__ = [
    "pil_to_src",
    "rotate_image",
    "get_warnings",
    "get_excel_preview",
]
