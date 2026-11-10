# `lib/ui/` architecture

Layered UI for the Riser Inspection app, split per the original plan.
Public entry point is `lib.ui.build_ui` (top-level shell). Each tab
exposes a single `build_<tab>(state)` function returning a `refresh()`
callback that the shell invokes on project (re)load.

```
lib/ui/
├── __init__.py                build_ui, start_app, public re-exports
├── helpers.py                 Deprecated shim — re-exports for old call sites
│
├── state/                     ── Runtime state + persistence ──────────────
│   ├── app_state.py           AppState class (project / joints / merit_auth)
│   ├── joint_state.py         JointState class (per-joint photos + flags)
│   └── persistence.py         save_extraction / load_extraction / ensure_loaded
│
├── theme/                     ── Design system ──────────────────────────────
│   ├── tokens.py              Python constants for colours + spacing
│   ├── badges.py              cond_badge / status_pill / status_dot
│   ├── icons.py               All SVG icon constants — single source of truth
│   ├── status.py              STATUS_LABELS dict
│   └── css/
│       ├── __init__.py        Concatenates _*.py modules into one CSS string
│       ├── _base.py           Reset, typography, buttons, panel
│       ├── _rail.py           Joint rail + filter chips + search
│       ├── _stepper.py        Workflow stepper (4 steps)
│       ├── _photo.py          Photo frame, filmstrip, info pills, warn strip
│       ├── _fullscreen.py     Fullscreen image viewer
│       ├── _findings.py       Findings panel + edit row + generate CTA
│       ├── _excel.py          Sheet preview tab strip + Excel grid
│       ├── _bulk.py           Bulk extract panel (placeholder — inline styles)
│       ├── _review.py         Review tab residual (.review-shell)
│       ├── _dashboard.py      Dashboard tab
│       ├── _upload.py         Upload tab
│       ├── _reports.py        Reports tab
│       └── _single.py         Single tab
│
├── services/                  ── Business operations ─────────────────────
│   ├── photo_io.py            pil_to_src, rotate_image, image loading
│   ├── extraction.py          extract_one_photo, lazy-load joint photos
│   ├── sheets.py              generate_joint_sheets
│   ├── reports.py             write_excel_report
│   ├── collectors.py          collect_alerts / joints / activity / findings
│   ├── warnings.py            get_warnings (derive warnings from extraction)
│   └── excel_preview.py       Theme palette resolution for xlsx grid
│
├── widgets/                   ── Reusable HTML builders ────────────────────
│   ├── findings_table.py      editable_findings_table_html (Review + Single)
│   ├── findings_header.py     Findings panel header pills
│   ├── photo_frame.py         empty_photo / photo_mock / counter / filmstrip
│   ├── photo_info.py          Info-pill bar (file / type / joint / RFID)
│   ├── xlsx_grid.py           xlsx → faux-Excel HTML grid
│   ├── stepper.py             Workflow step indicator
│   ├── sheet_preview.py       Sheet preview panel + xlsx tab strip
│   ├── empty_states.py        Standard "nothing here" placeholders
│   ├── warn_strip.py          Yellow warning strip under photo
│   └── progress.py            Progress bars, inline spinners
│
└── views/                     ── Pages / tabs ────────────────────────────
    ├── dashboard/
    │   ├── view.py            Layout + ctx population
    │   └── handlers.py        wire(state, ctx) — sort / filter / export / refresh
    │
    ├── review/                Heaviest tab — full panel split
    │   ├── view.py            115-line orchestrator
    │   ├── rail.py            Joint rail + filter chips + search
    │   ├── photo_panel.py     Photo viewer + filmstrip + info bar
    │   ├── findings_panel.py  Findings table + Save + Generate CTA
    │   ├── bulk_panel.py      Bulk extract (auto-rotate + extract)
    │   ├── fullscreen.py      Fullscreen image dialog (zoom + pan)
    │   └── handlers.py        wire(state, ctx) — refresh / select_joint /
    │                          render_active / nav / save / generate / bulk
    │
    ├── single/                Two modes share this tab — split by mode
    │   ├── view.py            Layout + closure orchestration
    │   ├── single_mode.py     Single-photo workflow HTML builders
    │   ├── joint_mode.py      Joint workflow HTML builders
    │   └── handlers.py        switch_mode + small shared helpers
    │
    ├── reports/               Clear panel boundaries — full split
    │   ├── view.py            Slim layout (~120 lines)
    │   ├── kpi_strip.py       Top KPI strip
    │   ├── alerts_panel.py    Condition alerts + empty states
    │   ├── activity_panel.py  Recent activity feed
    │   ├── reports_list.py    Previous reports grouped by date
    │   └── handlers.py        wire(state, ctx) — refresh / generate /
    │                          open-photo / open-report
    │
    └── upload/
        ├── view.py            Layout + refresh closure (refresh stays
        │                      in view.py because it's mostly
        │                      layout state-flipping)
        └── handlers.py        do_login / do_upload (extracted)
```

## Conventions

* **Widgets** return HTML strings. No NiceGUI elements, no events,
  no state mutation.
* **Services** do the heavy lifting (vision-model calls, file I/O, Excel writes)
  and never touch UI primitives.
* **Views** own layout + event wiring. Each tab keeps its mutable
  view-local state in a `ctx` dict that's passed to `handlers.wire()`.
* **CSS** lives only in `theme/css/`. Inline styles are tolerated only
  for one-off positioning (e.g. width:200px on a specific input).
* **Icons** must come from `theme/icons.py`. Don't redefine SVG inline
  in panel files.

## Why view files are the size they are

The `dashboard`, `reports`, and `review` views all delegate event
wiring to a `handlers.py` `wire(state, ctx)` function. `view.py` builds
the visible layout, populates `ctx` with UI element references and
view-local mutable state, then calls `handlers.wire(state, ctx)` and
returns the resulting `refresh` callback.

`single/view.py` is still the largest file (~1800 lines) because the
two modes (single-photo vs joint, with ~20 mode-specific UI element
refs each and per-mode mutable state dicts) share a deep closure that
would need a full `ctx`-dict refactor — same pattern that's applied
in `views/review/handlers.py` — to fully extract its workflow handlers
(`on_extract`, `on_generate`, `on_extract_joint`, `on_generate_joint`,
etc.) into module-level functions.
The `single_mode.py` and `joint_mode.py` files hold the per-mode pure
HTML builders, and `handlers.py` holds the mode toggle and small
cross-mode helpers; the workflow handlers themselves currently remain
as inner functions inside `build_single`.

`upload/view.py` keeps its `refresh` closure for the same reason —
`refresh` flips visibility classes on a dozen layout elements and is
small enough that extracting it wouldn't pay back the threading cost.
The non-trivial handlers (`do_login`, `do_upload`) ARE extracted to
`handlers.py`.
