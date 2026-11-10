"""Widgets: functions that take data and return HTML strings.

No NiceGUI elements, events or state changes here, that's the views' job.
Views usually import from the module itself, e.g. widgets.photo_frame.
"""

from .photo_frame import (
    empty_photo_html, photo_mock_html, photo_counter_html,
    filmstrip_thumbs_html,
)
from .photo_info import photo_info_html
from .warn_strip import warn_strip
from .empty_states import (
    no_photo_loaded, no_findings_yet, no_findings_detected,
    no_files, extraction_error,
)
from .findings_table import editable_findings_table_html
from .findings_header import findings_header
from .stepper import stepper_html
from .sheet_preview import sheet_preview_html
from .xlsx_grid import xlsx_grid_html
from .progress import progress_bar_html, spinner_html

__all__ = [
    "empty_photo_html",
    "photo_mock_html",
    "photo_counter_html",
    "filmstrip_thumbs_html",
    "photo_info_html",
    "warn_strip",
    "no_photo_loaded",
    "no_findings_yet",
    "no_findings_detected",
    "no_files",
    "extraction_error",
    "editable_findings_table_html",
    "findings_header",
    "stepper_html",
    "sheet_preview_html",
    "xlsx_grid_html",
    "progress_bar_html",
    "spinner_html",
]
