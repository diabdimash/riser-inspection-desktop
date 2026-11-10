"""Sheet preview panel widget.

Renders a panel with:

* A tab strip listing every generated xlsx file for the joint
  (BOX / PIN / MAIN_TUBE).
* The Excel grid for the currently active tab (delegated to
  :mod:`widgets.xlsx_grid`).
* A "Uploaded · read-only" badge in the header when the joint has
  been pushed to Merit (so the user can't accidentally regenerate
  files that are already live).
* A staleness hint when the user has edited findings since the
  sheets were generated — the Regenerate button gets an accent dot
  and the sub-text explains the situation.

Tab clicks emit ``window.__sheet_tab(name)`` — the view registers a
``ui.on("sheet_tab_change", …)`` handler that updates state and re-renders.

Pure function — no NiceGUI imports.
"""

from ..state import AppState

from .xlsx_grid import xlsx_grid_html


def is_findings_stale(state: AppState, short: str) -> bool:
    """Return True if EXTRACT_<short>.json is newer than any of the
    generated sheets (i.e. user edited findings after the last
    generate, so the sheets no longer reflect the saved findings).

    Returns False when no extraction file exists, no sheets exist,
    or the extraction is older than every sheet on disk. Comparison
    uses filesystem mtimes — saving edits via ``save_extraction``
    bumps EXTRACT's mtime, generating sheets bumps the xlsx mtimes,
    so the comparison aligns with user intent.
    """
    if not state.project:
        return False
    from ...output_paths import (
        extract_json_read_path, spreadsheets_dir, joint_dir,
    )
    extract = extract_json_read_path(state.project.output_dir, short)
    if not extract.exists():
        return False
    try:
        extract_mtime = extract.stat().st_mtime
    except Exception:
        return False
    sheet_mtimes = []
    new_dir = spreadsheets_dir(state.project.output_dir, short)
    legacy_dir = joint_dir(state.project.output_dir, short)
    for tag in ("BOX", "PIN", "MAIN_TUBE"):
        # Check new layout first, then legacy
        for parent in (new_dir, legacy_dir):
            f = parent / f"{tag}_{short}.xlsx"
            if f.exists():
                try:
                    sheet_mtimes.append(f.stat().st_mtime)
                except Exception:
                    pass
                break  # found this tag, don't double-count
    if not sheet_mtimes:
        return False
    # Stale if EXTRACT is even slightly newer than the OLDEST sheet —
    # any edit after a generate run bumps EXTRACT past every sheet
    # written before that edit. Allow a small slack (250ms) to absorb
    # filesystem rounding on Windows / network drives.
    return extract_mtime > min(sheet_mtimes) + 0.25


def sheet_preview_html(state: AppState, short: str,
                       active_tab: str = "",
                       is_uploaded: bool = False) -> str:
    """Render the sheet preview panel for joint ``short``.

    :param state:       AppState (used for ``project.output_dir``).
    :param short:       joint short number.
    :param active_tab:  one of ``"BOX"``, ``"PIN"``, ``"MAIN_TUBE"``;
                        falls back to the first available tab when
                        empty or unknown.
    :param is_uploaded: when True, header shows a lock badge instead
                        of a Regenerate button — uploaded sheets are
                        Merit artefacts and must not be overwritten.

    Returns ``""``-or-error placeholder HTML when no sheets exist yet.
    """
    from ...output_paths import spreadsheets_dir, joint_dir

    def _xlsx_path(tag: str):
        """Locate a sheet file: try new layout (spreadsheets/) then legacy."""
        new_p = spreadsheets_dir(state.project.output_dir, short) / f"{tag}_{short}.xlsx"
        if new_p.exists():
            return new_p
        legacy_p = joint_dir(state.project.output_dir, short) / f"{tag}_{short}.xlsx"
        if legacy_p.exists():
            return legacy_p
        return new_p  # default, .exists() will be False

    sheets = [s for s in ("BOX", "PIN", "MAIN_TUBE")
              if _xlsx_path(s).exists()]
    if not sheets:
        return (
            '<div class="panel-header">'
            '<h2>Sheet preview</h2>'
            '<span class="sub">No sheets generated yet</span>'
            '</div>'
            '<div style="padding:24px;text-align:center;color:var(--muted);">'
            'No xlsx files were generated.</div>'
        )

    if active_tab not in sheets:
        active_tab = sheets[0]

    # Tab strip — each tab emits sheet_tab_change with the sheet name
    tabs = []
    for s in sheets:
        cls = "sheet-tab active" if s == active_tab else "sheet-tab"
        tabs.append(
            f'<button class="{cls}" type="button" '
            f'onclick="window.__sheet_tab && window.__sheet_tab(\'{s}\')">'
            f'<span class="sheet-tab-name">{s}</span>'
            f'<span class="sheet-tab-file">{s}_{short}.xlsx</span>'
            f'</button>'
        )

    # Right-side header content depends on uploaded + staleness state:
    #   - uploaded: small "Uploaded · read-only" lock badge, no button
    #   - not uploaded, sheets fresh: Regenerate button + neutral
    #     "Generated · N files" sub-label
    #   - not uploaded, findings edited since last generate: Regenerate
    #     button gets an accent dot + "Findings edited · click Regenerate"
    #     sub-label so the user knows the sheets are out of date.
    if is_uploaded:
        sub_label = (
            f'<span class="sub">Generated · {len(sheets)} file'
            f'{"s" if len(sheets) != 1 else ""}</span>'
        )
        right_action = (
            '<div class="right">'
            '<span class="upload-lock-badge">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            'style="width:11px;height:11px;">'
            '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
            '<path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
            'Uploaded · read-only</span>'
            '</div>'
        )
    else:
        stale = is_findings_stale(state, short)
        if stale:
            sub_label = (
                '<span class="sub sheet-stale-sub">'
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                'stroke-width="2.2" stroke-linecap="round" '
                'stroke-linejoin="round" '
                'style="width:11px;height:11px;vertical-align:-1px;'
                'margin-right:4px;">'
                '<circle cx="12" cy="12" r="10"/>'
                '<line x1="12" y1="8" x2="12" y2="12"/>'
                '<line x1="12" y1="16" x2="12.01" y2="16"/></svg>'
                'Findings edited · click Regenerate'
                '</span>'
            )
            btn_class = "btn sm positive sheet-regen-stale"
            btn_label = (
                '<span class="sheet-regen-dot"></span>Regenerate'
            )
        else:
            sub_label = (
                f'<span class="sub">Generated · {len(sheets)} file'
                f'{"s" if len(sheets) != 1 else ""}</span>'
            )
            btn_class = "btn sm positive"
            btn_label = "Regenerate"
        right_action = (
            '<div class="right">'
            f'<button type="button" class="{btn_class} js-regen" '
            'style="min-width:96px;justify-content:center;" '
            'onclick="this.classList.add(\'is-loading\'); '
            'window.__regenerate && window.__regenerate()">'
            f'{btn_label}'
            '</button>'
            '</div>'
        )

    grid = xlsx_grid_html(_xlsx_path(active_tab))

    return (
        '<div class="panel-header">'
        '<h2>Sheet preview</h2>'
        f'{sub_label}'
        f'{right_action}'
        '</div>'
        f'<div class="sheet-tabs-bar">{"".join(tabs)}</div>'
        f'{grid}'
    )