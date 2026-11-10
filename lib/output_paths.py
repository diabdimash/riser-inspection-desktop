"""Output directory layout for a joint.

Each joint's output folder is organized into two subfolders:

  output_dir/<short>/
    spreadsheets/        ← inspector-facing — xlsx + HTML trace
      <short>_BOX.xlsx
      <short>_PIN.xlsx
      <short>_MAIN_TUBE.xlsx
      TRACE_<short>.html
    technical/           ← system files — JSON markers + markdown trace
      EXTRACT_<short>.json
      MERIT_<short>.json
      TRACE_<short>.md

Joints created before this layout (pre-2026-05) had all files directly
in <short>/. The read helpers below check the new layout first and
fall back to the legacy flat layout, so existing data continues to
work without migration. New writes always use the new layout —
eventually old joints get re-saved (via re-extraction or re-generation)
and migrate naturally.

State checks read existence only and consult both layouts. A joint
with an old flat layout still shows up as "extracted" / "generated"
/ "uploaded" correctly.

Single source of truth
~~~~~~~~~~~~~~~~~~~~~~
Every call site that touches these paths goes through this module.
That way the layout can change again in the future by editing one file.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import List


SPREADSHEETS_SUBDIR = "spreadsheets"
TECHNICAL_SUBDIR = "technical"


# ─── Directory paths ──────────────────────────────────────────────

def joint_dir(output_dir: Path, short: str) -> Path:
    """Root output folder for one joint."""
    return Path(output_dir) / short


def spreadsheets_dir(output_dir: Path, short: str) -> Path:
    """Inspector-facing folder — xlsx files and HTML trace."""
    return joint_dir(output_dir, short) / SPREADSHEETS_SUBDIR


def technical_dir(output_dir: Path, short: str) -> Path:
    """System folder — JSON state markers and markdown trace."""
    return joint_dir(output_dir, short) / TECHNICAL_SUBDIR


# ─── Write paths (always new layout) ──────────────────────────────
#
# Callers should mkdir(parents=True, exist_ok=True) on the parent
# before writing, since the subdirectories may not exist yet.

def extract_json_write_path(output_dir: Path, short: str) -> Path:
    """Where new EXTRACT_<short>.json gets written."""
    return technical_dir(output_dir, short) / f"EXTRACT_{short}.json"


def merit_json_write_path(output_dir: Path, short: str) -> Path:
    """Where new MERIT_<short>.json gets written."""
    return technical_dir(output_dir, short) / f"MERIT_{short}.json"


def trace_md_write_path(output_dir: Path, short: str) -> Path:
    """Where new TRACE_<short>.md (technical audit) gets written."""
    return technical_dir(output_dir, short) / f"TRACE_{short}.md"


def trace_html_write_path(output_dir: Path, short: str) -> Path:
    """Where new TRACE_<short>.html (inspector-facing) gets written."""
    return spreadsheets_dir(output_dir, short) / f"TRACE_{short}.html"


def xlsx_write_dir(output_dir: Path, short: str) -> Path:
    """Directory xlsx files get written to."""
    return spreadsheets_dir(output_dir, short)


# ─── Read paths (check new layout first, fall back to legacy) ────
#
# These return the path where the file actually lives, OR the new
# path if it doesn't exist anywhere — so callers can do .exists() and
# get the right answer in either case.

def _resolve_read(new_path: Path, legacy_path: Path) -> Path:
    """Return whichever path exists; otherwise return new_path so
    .exists() correctly returns False without misleading the caller."""
    if new_path.exists():
        return new_path
    if legacy_path.exists():
        return legacy_path
    return new_path


def extract_json_read_path(output_dir: Path, short: str) -> Path:
    """Locate EXTRACT_<short>.json — new layout first, legacy fallback."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"EXTRACT_{short}.json",
        joint_dir(output_dir, short) / f"EXTRACT_{short}.json",
    )


def merit_json_read_path(output_dir: Path, short: str) -> Path:
    """Locate MERIT_<short>.json — new layout first, legacy fallback."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"MERIT_{short}.json",
        joint_dir(output_dir, short) / f"MERIT_{short}.json",
    )


def trace_md_read_path(output_dir: Path, short: str) -> Path:
    """Locate TRACE_<short>.md — new layout first, legacy fallback."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"TRACE_{short}.md",
        joint_dir(output_dir, short) / f"TRACE_{short}.md",
    )


# ─── Existence + listing helpers (used by state markers) ─────────

def xlsx_files(output_dir: Path, short: str) -> List[Path]:
    """List all xlsx files for a joint across both new and legacy layouts.

    Returns paths in deterministic order (new layout first, then
    legacy). Empty list if none exist.
    """
    paths: List[Path] = []
    new_dir = spreadsheets_dir(output_dir, short)
    if new_dir.is_dir():
        paths.extend(sorted(new_dir.glob("*.xlsx")))
    legacy_dir = joint_dir(output_dir, short)
    if legacy_dir.is_dir():
        # Only direct children, not files in subdirs (that would
        # double-count the new layout files)
        paths.extend(sorted(
            p for p in legacy_dir.glob("*.xlsx") if p.parent == legacy_dir
        ))
    return paths


def has_xlsx(output_dir: Path, short: str) -> bool:
    """True if any xlsx file exists for the joint (either layout)."""
    return bool(xlsx_files(output_dir, short))


def has_extract(output_dir: Path, short: str) -> bool:
    """True if EXTRACT_<short>.json exists in either layout."""
    return extract_json_read_path(output_dir, short).exists()


def has_merit(output_dir: Path, short: str) -> bool:
    """True if MERIT_<short>.json exists in either layout."""
    return merit_json_read_path(output_dir, short).exists()

# ─── Batched single-scan status (used by the AppState status cache) ──
#
# scan_joint_status answers the SAME questions as has_extract /
# has_xlsx / has_merit plus the source photo count, but derives them
# all from a small number of os.scandir() listings instead of repeated
# stat/exists/glob calls. On a local disk the difference is negligible;
# on a Google-Drive virtual filesystem (where every stat is a metadata
# round-trip) it is the difference between ~10 slow ops per joint and
# ~2-4. AppState memoises the result so routine UI interaction
# (navigation, search, filtering) reads RAM instead of disk.
#
# Semantics intentionally MIRROR the has_* helpers above (new layout
# first, legacy flat layout as a fallback) so swapping a call site
# from has_* to a cached record does not change any answer.

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")


def scan_joint_status(output_dir: Path, source_root: Path, short: str) -> dict:
    """One-shot scan of a joint's output + source folders.

    Returns ``{"extracted", "generated", "uploaded", "photo_count"}``.

    * ``extracted`` — EXTRACT_<short>.json present (technical/ or legacy root)
    * ``generated`` — any *.xlsx present (spreadsheets/ or legacy root)
    * ``uploaded``  — MERIT_<short>.json present (technical/ or legacy root)
    * ``photo_count`` — image files directly in source_root/<short>/

    Never raises on missing/absent folders — a joint with no output dir
    simply comes back all-False / zero. Each branch short-circuits once
    a marker is found so a fully-processed joint costs fewer listings.
    """
    jdir = joint_dir(output_dir, short)
    extract_name = f"EXTRACT_{short}.json"
    merit_name = f"MERIT_{short}.json"
    # The three deliverable sheets a joint needs before it can be
    # uploaded. Detected here (cheap, cached) so readiness can be judged
    # from the warmed record instead of a per-joint disk walk.
    sheet_files = {
        f"BOX_{short}.xlsx": "BOX",
        f"PIN_{short}.xlsx": "PIN",
        f"MAIN_TUBE_{short}.xlsx": "MAIN_TUBE",
    }
    sheets = set()

    extracted = generated = uploaded = False
    technical_present = spreadsheets_present = False

    # 1) Top level of the joint's output dir: legacy flat markers +
    #    detect whether the new-layout subfolders exist.
    try:
        with os.scandir(jdir) as it:
            for e in it:
                name = e.name
                if e.is_dir():
                    if name == TECHNICAL_SUBDIR:
                        technical_present = True
                    elif name == SPREADSHEETS_SUBDIR:
                        spreadsheets_present = True
                else:
                    if name == extract_name:
                        extracted = True
                    elif name == merit_name:
                        uploaded = True
                    elif name.lower().endswith(".xlsx"):
                        generated = True
                        if name in sheet_files:
                            sheets.add(sheet_files[name])
    except (FileNotFoundError, NotADirectoryError):
        pass

    # 2) technical/ subfolder — EXTRACT / MERIT markers (new layout).
    if technical_present and not (extracted and uploaded):
        try:
            with os.scandir(technical_dir(output_dir, short)) as it:
                for e in it:
                    if e.name == extract_name:
                        extracted = True
                    elif e.name == merit_name:
                        uploaded = True
        except (FileNotFoundError, NotADirectoryError):
            pass

    # 3) spreadsheets/ subfolder — xlsx presence + the three named
    #    sheets (new layout). Scan when generation is unconfirmed OR the
    #    full sheet set isn't yet accounted for.
    if spreadsheets_present and (not generated or len(sheets) < 3):
        try:
            with os.scandir(spreadsheets_dir(output_dir, short)) as it:
                for e in it:
                    if e.name.lower().endswith(".xlsx"):
                        generated = True
                        if e.name in sheet_files:
                            sheets.add(sheet_files[e.name])
        except (FileNotFoundError, NotADirectoryError):
            pass

    # 4) Source folder photo count.
    photo_count = 0
    try:
        with os.scandir(Path(source_root) / short) as it:
            for e in it:
                if e.is_file() and e.name.lower().endswith(_IMAGE_EXTS):
                    photo_count += 1
    except (FileNotFoundError, NotADirectoryError):
        pass

    return {
        "extracted": extracted,
        "generated": generated,
        "uploaded": uploaded,
        "photo_count": photo_count,
        "sheets": sorted(sheets),
    }


def scan_joint_detail(output_dir: Path, source_root: Path, short: str) -> dict:
    """Full per-joint record for the dashboard table.

    Returns everything scan_joint_status does (extracted / generated /
    uploaded / photo_count) PLUS the three dashboard-only fields:

    * ``findings``   — total findings across all photos (read from the
                       EXTRACT_<short>.json content)
    * ``max_cond``   — highest condition number among those findings
    * ``last_mtime`` — newest file mtime under the joint's output dir
                       (epoch float), or None if the joint has no output

    This is HEAVIER than scan_joint_status: it reads file *content* and
    walks the output tree recursively. It is meant to be warmed in a
    background pass (AppState.prime) so the dashboard's _compute_rows
    reads RAM instead of doing this work per joint on the UI thread.
    Semantics mirror the dashboard's previous inline disk logic exactly.
    """
    rec = scan_joint_status(output_dir, source_root, short)

    # findings + max condition + present photo types from the extraction
    # JSON content (single read serves all three).
    findings = 0
    max_cond = 0
    present_types = []
    saved_names = set()
    ext_times = []  # epoch of each photo's extraction (v6 extracted_at)
    try:
        data = json.loads(
            extract_json_read_path(output_dir, short).read_text(encoding="utf-8")
        )
        seen = set()
        for p in data.get("photos", []):
            saved_names.add(p.get("filename"))
            ex = p.get("extraction") or {}
            fs = ex.get("findings", []) or []
            findings += len(fs)
            for f in fs:
                try:
                    max_cond = max(max_cond, int(f.get("condition") or 0))
                except (TypeError, ValueError):
                    pass
            # A photo "counts" toward a side only if its extraction
            # succeeded and resolved to a real type (not ERROR/UNKNOWN).
            # We report the raw set of present types here; the judgment
            # of which set is "complete" lives in the domain layer
            # (reconcile.EXPECTED_TYPES) so this path stays UI-agnostic.
            if p.get("extraction"):
                t = (p.get("type") or "").upper()
                if t and t not in ("ERROR", "UNKNOWN"):
                    seen.add(t)
            stamp = p.get("extracted_at")
            if stamp:
                try:
                    ext_times.append(datetime.fromisoformat(stamp).timestamp())
                except (ValueError, TypeError):
                    pass
        present_types = sorted(seen)
    except (FileNotFoundError, NotADirectoryError):
        pass
    except Exception:
        # Malformed JSON etc. — treat as no findings, never raise.
        pass

    # last activity = newest mtime anywhere under the joint's output dir.
    # We also capture the newest *.xlsx mtime in the SAME walk (the
    # "last generated" milestone) so the review UI's new-vs-reviewed
    # check can read it from this cached record instead of doing its own
    # Drive scandir on every render — that uncached scan was freezing
    # joint-switching on Google Drive.
    last_mtime = None
    last_generated = None
    try:
        newest = 0.0
        newest_xlsx = 0.0
        for f in joint_dir(output_dir, short).rglob("*"):
            if f.is_file():
                m = f.stat().st_mtime
                if m > newest:
                    newest = m
                if f.name.lower().endswith(".xlsx") and m > newest_xlsx:
                    newest_xlsx = m
        if newest > 0.0:
            last_mtime = newest
        if newest_xlsx > 0.0:
            last_generated = newest_xlsx
    except (FileNotFoundError, NotADirectoryError):
        pass

    rec["findings"] = findings
    rec["max_cond"] = max_cond
    rec["last_mtime"] = last_mtime
    rec["last_generated"] = last_generated
    rec["present_types"] = present_types
    # review_new — photos extracted AFTER the last sheet generation, i.e.
    # waiting to be reviewed + folded into a regenerate. Zero if nothing
    # has been generated yet (no milestone to be "since").
    rec["review_new"] = (
        sum(1 for t in ext_times if last_generated and t > last_generated)
    )

    # New / missing source detection — cheap (filename sets only, NO
    # per-file stat). Only meaningful once the joint has an extraction
    # (saved_names present):
    #   new_photos      — image files in the folder not yet in EXTRACT
    #                     (photos arrived since the last extraction and
    #                     are waiting to be processed)
    #   missing_sources — a saved photo whose source file is now gone
    # The stat-based "replaced in place" case is intentionally NOT
    # checked here (it would cost a stat per photo on every scan); it's
    # caught at extract time by reconcile.
    new_photos = 0
    missing_sources = 0
    if saved_names:
        folder_names = set()
        try:
            with os.scandir(Path(source_root) / short) as it:
                for e in it:
                    if e.is_file() and e.name.lower().endswith(_IMAGE_EXTS):
                        folder_names.add(e.name)
        except (FileNotFoundError, NotADirectoryError):
            folder_names = set()
        new_photos = len(folder_names - saved_names)
        missing_sources = len(saved_names - folder_names)
    rec["new_photos"] = new_photos
    rec["missing_sources"] = missing_sources
    return rec


def last_generated_mtime(output_dir: Path, short: str):
    """Newest *.xlsx mtime for a joint (epoch float), or None if no sheet
    has been generated yet.

    This is the "last finalized" milestone for new-photo detection: a
    photo extracted after this time arrived since the sheets were last
    made. Checks both the new spreadsheets/ subfolder and the legacy
    joint root.
    """
    newest = None
    for d in (spreadsheets_dir(output_dir, short), joint_dir(output_dir, short)):
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.is_file() and e.name.lower().endswith(".xlsx"):
                        m = e.stat().st_mtime
                        if newest is None or m > newest:
                            newest = m
        except (FileNotFoundError, NotADirectoryError):
            pass
    return newest