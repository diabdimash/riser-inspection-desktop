# `lib/ui/` architecture

The UI starts at `lib.ui.build_ui`. Each tab has a `build_<tab>(state)`
that returns a `refresh()`, and the shell calls it when a project loads.

```
lib/ui/
├── __init__.py                build_ui, start_app, re-exports
├── helpers.py                 old shim, re-exports for old imports
│
├── state/                     runtime state and saving
│   ├── app_state.py           AppState (project / joints / merit_auth)
│   ├── joint_state.py         JointState (photos and flags for one joint)
│   └── persistence.py         save_extraction / load_extraction / ensure_loaded
│
├── theme/                     look and feel
│   ├── tokens.py              colours and spacing as Python constants
│   ├── badges.py              cond_badge / status_pill / status_dot
│   ├── icons.py               all the SVG icons
│   ├── status.py              STATUS_LABELS
│   └── css/
│       ├── __init__.py        joins the _*.py files into one CSS string
│       ├── _base.py           reset, typography, buttons, panel
│       ├── _rail.py           joint rail, filter chips, search
│       ├── _stepper.py        workflow stepper (4 steps)
│       ├── _photo.py          photo frame, filmstrip, info pills, warn strip
│       ├── _fullscreen.py     fullscreen photo viewer
│       ├── _findings.py       findings panel, edit rows, Generate button
│       ├── _excel.py          sheet preview tabs and Excel grid
│       ├── _bulk.py           bulk extract panel (empty, uses inline styles)
│       ├── _review.py         Review tab layout (.review-shell)
│       ├── _dashboard.py      Dashboard tab
│       ├── _upload.py         Upload tab
│       ├── _reports.py        Reports tab
│       └── _single.py         Single tab
│
├── services/                  the actual work
│   ├── photo_io.py            pil_to_src, rotate_image, image loading
│   ├── extraction.py          extract_one_photo, lazy-loading joint photos
│   ├── sheets.py              generate_joint_sheets
│   ├── reports.py             write_excel_report
│   ├── collectors.py          collect_alerts / joints / activity / findings
│   ├── warnings.py            get_warnings for an extraction
│   └── excel_preview.py       theme colours for the xlsx grid
│
├── widgets/                   HTML builders used by several views
│   ├── findings_table.py      editable findings table (Review + Single)
│   ├── findings_header.py     findings panel header pills
│   ├── photo_frame.py         empty_photo / photo_mock / counter / filmstrip
│   ├── photo_info.py          info pills (file / type / joint / RFID)
│   ├── xlsx_grid.py           xlsx as an Excel-looking HTML grid
│   ├── stepper.py             workflow steps
│   ├── sheet_preview.py       sheet preview panel and tabs
│   ├── empty_states.py        "nothing here" placeholders
│   ├── warn_strip.py          yellow warning strip under the photo
│   └── progress.py            progress bars, spinners
│
└── views/                     the tabs
    ├── dashboard/
    │   ├── view.py            layout, fills ctx
    │   └── handlers.py        wire(state, ctx): sort / filter / export / refresh
    │
    ├── review/
    │   ├── view.py            puts the panels together
    │   ├── rail.py            joint rail, filter chips, search
    │   ├── photo_panel.py     photo viewer, filmstrip, info bar
    │   ├── findings_panel.py  findings table, Save, Generate
    │   ├── bulk_panel.py      bulk extract (auto-rotate + extract)
    │   ├── fullscreen.py      fullscreen photo dialog (zoom + pan)
    │   └── handlers.py        wire(state, ctx): refresh / select_joint /
    │                          render_active / nav / save / generate / bulk
    │
    ├── single/                two modes in one tab
    │   ├── view.py            layout and the workflow handlers
    │   ├── single_mode.py     single-photo HTML builders
    │   ├── joint_mode.py      joint HTML builders
    │   └── handlers.py        switch_mode and small shared helpers
    │
    ├── reports/
    │   ├── view.py            layout
    │   ├── kpi_strip.py       KPI strip at the top
    │   ├── alerts_panel.py    condition alerts and empty states
    │   ├── activity_panel.py  recent activity
    │   ├── reports_list.py    previous reports by date
    │   └── handlers.py        wire(state, ctx): refresh / generate /
    │                          open-photo / open-report
    │
    └── upload/
        ├── view.py            layout and refresh
        └── handlers.py        do_login / do_upload
```

## Conventions

* Widgets return HTML strings. No NiceGUI elements, events or state changes.
* Services do the work (vision model calls, files, Excel) and never touch the UI.
* Views do layout and events. Each tab keeps its own state in a `ctx`
  dict and passes it to `handlers.wire()`.
* CSS goes in `theme/css/`. Inline styles only for one-off tweaks, like
  the width of one input.
* Icons come from `theme/icons.py`, don't paste SVG into panel files.

## View file sizes

Dashboard, Reports and Review build the layout in `view.py`, put element
refs and state in `ctx`, then call `handlers.wire(state, ctx)`, which
returns the `refresh` callback.

`single/view.py` is still the biggest file (about 1800 lines). Its two
modes share one big closure, so the workflow handlers (`on_extract`,
`on_generate`, `on_extract_joint`, `on_generate_joint` and so on) are
still inner functions of `build_single`. Moving them out needs the same
`ctx` refactor Review got. The HTML builders are already in
`single_mode.py` and `joint_mode.py`.

`upload/view.py` keeps `refresh` inline because it mostly just shows and
hides layout elements. `do_login` and `do_upload` are in `handlers.py`.
