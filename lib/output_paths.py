"""Where a joint's output files go. Use these helpers rather than building paths by hand.

  output_dir/<short>/
    spreadsheets/   <- for inspectors: xlsx + TRACE_<short>.html
    technical/      <- EXTRACT_/MERIT_<short>.json, TRACE_<short>.md

Older joints have everything flat in <short>/. Writes always use the subfolders;
reads check them first and fall back to the flat layout.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import List


SPREADSHEETS_SUBDIR = "spreadsheets"
TECHNICAL_SUBDIR = "technical"


# --- Folders ---

def joint_dir(output_dir: Path, short: str) -> Path:
    """A joint's output folder."""
    return Path(output_dir) / short


def spreadsheets_dir(output_dir: Path, short: str) -> Path:
    """xlsx files and the HTML trace."""
    return joint_dir(output_dir, short) / SPREADSHEETS_SUBDIR


def technical_dir(output_dir: Path, short: str) -> Path:
    """JSON markers and the markdown trace."""
    return joint_dir(output_dir, short) / TECHNICAL_SUBDIR


# --- Write paths (new layout). The subfolder may not exist yet, so mkdir the parent first. ---

def extract_json_write_path(output_dir: Path, short: str) -> Path:
    """technical/EXTRACT_<short>.json"""
    return technical_dir(output_dir, short) / f"EXTRACT_{short}.json"


def merit_json_write_path(output_dir: Path, short: str) -> Path:
    """technical/MERIT_<short>.json"""
    return technical_dir(output_dir, short) / f"MERIT_{short}.json"


def trace_md_write_path(output_dir: Path, short: str) -> Path:
    """technical/TRACE_<short>.md"""
    return technical_dir(output_dir, short) / f"TRACE_{short}.md"


def trace_html_write_path(output_dir: Path, short: str) -> Path:
    """spreadsheets/TRACE_<short>.html"""
    return spreadsheets_dir(output_dir, short) / f"TRACE_{short}.html"


def xlsx_write_dir(output_dir: Path, short: str) -> Path:
    """Folder the xlsx files go in."""
    return spreadsheets_dir(output_dir, short)


# --- Read paths: wherever the file is, or the new-layout path if it's nowhere ---

def _resolve_read(new_path: Path, legacy_path: Path) -> Path:
    """Whichever path exists, else new_path (so .exists() is just False)."""
    if new_path.exists():
        return new_path
    if legacy_path.exists():
        return legacy_path
    return new_path


def extract_json_read_path(output_dir: Path, short: str) -> Path:
    """EXTRACT_<short>.json, new layout first."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"EXTRACT_{short}.json",
        joint_dir(output_dir, short) / f"EXTRACT_{short}.json",
    )


def merit_json_read_path(output_dir: Path, short: str) -> Path:
    """MERIT_<short>.json, new layout first."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"MERIT_{short}.json",
        joint_dir(output_dir, short) / f"MERIT_{short}.json",
    )


def trace_md_read_path(output_dir: Path, short: str) -> Path:
    """TRACE_<short>.md, new layout first."""
    return _resolve_read(
        technical_dir(output_dir, short) / f"TRACE_{short}.md",
        joint_dir(output_dir, short) / f"TRACE_{short}.md",
    )


# --- Existence checks ---

def xlsx_files(output_dir: Path, short: str) -> List[Path]:
    """All of a joint's xlsx files, new layout first, then flat."""
    paths: List[Path] = []
    new_dir = spreadsheets_dir(output_dir, short)
    if new_dir.is_dir():
        paths.extend(sorted(new_dir.glob("*.xlsx")))
    legacy_dir = joint_dir(output_dir, short)
    if legacy_dir.is_dir():
        # direct children only, or we'd count spreadsheets/ twice
        paths.extend(sorted(
            p for p in legacy_dir.glob("*.xlsx") if p.parent == legacy_dir
        ))
    return paths


def has_xlsx(output_dir: Path, short: str) -> bool:
    """Any xlsx for the joint, either layout."""
    return bool(xlsx_files(output_dir, short))


def has_extract(output_dir: Path, short: str) -> bool:
    """EXTRACT_<short>.json exists, either layout."""
    return extract_json_read_path(output_dir, short).exists()


def has_merit(output_dir: Path, short: str) -> bool:
    """MERIT_<short>.json exists, either layout."""
    return merit_json_read_path(output_dir, short).exists()

# --- Batched status scan for the AppState cache ---
# Same answers as the has_* helpers, but from a few scandir calls. On Google Drive
# every stat is a round trip, so this is ~2-4 slow ops per joint instead of ~10.

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif")


def scan_joint_status(output_dir: Path, source_root: Path, short: str) -> dict:
    """extracted / generated / uploaded flags, photo_count and the named sheets found.

    Missing folders just give False / 0. Each step is skipped once we already know the answer.
    """
    jdir = joint_dir(output_dir, short)
    extract_name = f"EXTRACT_{short}.json"
    merit_name = f"MERIT_{short}.json"
    # the three sheets a joint needs before upload
    sheet_files = {
        f"BOX_{short}.xlsx": "BOX",
        f"PIN_{short}.xlsx": "PIN",
        f"MAIN_TUBE_{short}.xlsx": "MAIN_TUBE",
    }
    sheets = set()

    extracted = generated = uploaded = False
    technical_present = spreadsheets_present = False

    # 1) joint folder: flat-layout files, and whether the subfolders exist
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

    # 2) technical/: EXTRACT / MERIT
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

    # 3) spreadsheets/: only if we haven't already found all three sheets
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

    # 4) photos in the source folder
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
    """scan_joint_status plus the dashboard fields (findings, max_cond, mtimes, new photos...).

    Much slower: it reads EXTRACT json and walks the whole output tree, so run it
    in the background (AppState.prime), not on the UI thread.
    """
    rec = scan_joint_status(output_dir, source_root, short)

    # findings, max condition and photo types, all from one read of EXTRACT json
    findings = 0
    max_cond = 0
    present_types = []
    saved_names = set()
    ext_times = []  # each photo's extracted_at, as epoch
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
            # only photos with a real type count; reconcile decides what "complete" means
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
        # bad JSON etc: treat as no findings
        pass

    # Newest mtime under the output folder, plus newest xlsx (last generated) in the
    # same walk, so the review UI doesn't scan Drive on every render.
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
    # photos extracted after the last generate (0 if never generated)
    rec["review_new"] = (
        sum(1 for t in ext_times if last_generated and t > last_generated)
    )

    # New / missing photos by filename only (no stat per file). A photo replaced
    # in place isn't caught here, reconcile picks that up at extract time.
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
    """Newest xlsx mtime for the joint, either layout, or None if nothing's generated."""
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