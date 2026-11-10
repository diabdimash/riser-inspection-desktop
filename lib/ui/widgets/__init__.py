"""Widgets layer — reusable presentational HTML builders.

A widget takes data, returns an HTML string. No state mutation, no
NiceGUI elements, no event handlers — those belong to views.

Modules:

* ``photo_frame``      — empty/photo mock, counter, filmstrip thumbs
* ``photo_info``       — info-pill bar (file / type / joint / RFID)
* ``warn_strip``       — warning bullet list under the photo viewer
* ``empty_states``     — standard "nothing to show" placeholders
* ``findings_table``   — editable findings table (Review + Single)
* ``findings_header``  — findings panel header pills
* ``stepper``          — workflow step indicator
* ``sheet_preview``    — sheet preview panel + xlsx tab strip
* ``xlsx_grid``        — xlsx → HTML grid renderer
* ``progress``         — progress bars and inline spinners

Importing ``from lib.ui.widgets import X`` works for any of the
re-exports below; the explicit module form
(``from lib.ui.widgets.photo_frame import …``) also works and is
preferred in views since it makes the dependency explicit at the
import site.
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
