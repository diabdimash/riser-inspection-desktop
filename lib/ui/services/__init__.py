"""Services layer — operations the app can perform.

Each module owns one cohesive operation set. Callers import explicit
submodules (``from .services import sheets``, then ``sheets.generate_joint_sheets(...)``)
rather than re-exporting at the package level — keeps it obvious where
each operation lives.

Modules:

* ``photo_io``      — pil_to_src, rotate_image (PIL transforms)
* ``warnings``      — get_warnings (derive flat warnings list from extraction)
* ``extraction``    — extract_one_photo, lazy_load_joint_photos
                      (load + Tesseract-rotate + optional vision API call)
* ``sheets``        — generate_joint_sheets (build BOX/PIN/MAIN_TUBE Excel files)
* ``reports``       — write_excel_report (daily Excel report)
* ``collectors``    — collect_alerts, collect_joints, collect_activity,
                      collect_all_findings (pure derivations from AppState)
* ``excel_preview`` — get_excel_preview (read back generated sheets as rows)
* ``trace``         — write_trace, JointResult, PhotoResult (audit-log writer)

Orchestration model
-------------------

There is no single "orchestrator" file. The workflow is driven by user
actions in the UI; each view's handler calls the relevant service:

  user clicks 'Generate' on a joint in the Review tab
      → views/review/handlers.py
      → services.sheets.generate_joint_sheets(state, short)
         → fill.build_fill / build_rh_side_fill / build_maintube_fill
         → writer.write_filled_sheet
         → services.trace.write_trace (best-effort audit log)

  user clicks 'Extract' / 'Auto-rotate' in the Review bulk panel
      → views/review/bulk_panel.py
      → services.extraction.extract_one_photo / lazy_load_joint_photos

  user clicks 'Generate report'
      → views/reports/...
      → services.reports.write_excel_report

  user clicks 'Upload to Merit' on a joint
      → views/upload/handlers.py
      → writer.read_filled_sheet (reads back the generated xlsx)
      → payload.build_merit_payload
      → POSTs to Merit

A previous version of the app had a ``pipeline.py`` module that wrapped
all of the above into ``process_joint``/``process_batch`` functions for
a Drive-scan-and-process workflow. That orchestrator was removed when
the UI moved to a per-action flow; what remained of pipeline.py was
moved into ``services.trace`` (audit log) and ``writer.read_filled_sheet``
(Excel readback).
"""