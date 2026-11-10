#!/usr/bin/env python3
"""make_folders_from_excel.py — create folders named after column A of a spreadsheet.

Edit the two variables below (or override with --xlsx / --dest on the command line).
Dry-run by default; pass --apply to actually create the folders.

Usage
-----
    # Edit DEFAULT_XLSX and DEFAULT_DEST in this file, then:
    python make_folders_from_excel.py                    # preview only
    python make_folders_from_excel.py --apply            # preview + create after confirm

    # Or pass everything on the command line:
    python make_folders_from_excel.py --xlsx "C:\\path\\to\\file.xlsx" --dest "D:\\folders" --apply
    python make_folders_from_excel.py --start-row 14 --column 1
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple

from openpyxl import load_workbook


# EDIT THESE  — defaults used when --xlsx / --dest are not passed on the CLI.
# Raw strings (r"…") so backslashes are treated literally on Windows.
DEFAULT_XLSX = ""   # the project config workbook, e.g. C:/Projects/Rig A/Rig_A_config.xlsx
DEFAULT_DEST = ""   # the folder the joint folders go in
DEFAULT_START_ROW = 14   # data starts on this row (1-indexed, matches Excel's row numbers)
DEFAULT_COLUMN    = 1    # 1 = A, 2 = B, 11 = K, etc.

_INVALID_FS_CHARS = set('<>:"/\\|?*')


def read_folder_names(xlsx_path: str, start_row: int,
                      column: int) -> List[Tuple[int, str]]:
    """Read (row_number, name) pairs from `column` starting at `start_row`.
    Stops at the first blank cell so trailing empty rows in the sheet don't
    create stray folders."""
    wb = load_workbook(xlsx_path, data_only=True, read_only=True)
    ws = wb.active
    rows: List[Tuple[int, str]] = []
    for ridx, row in enumerate(
        ws.iter_rows(min_row=start_row, values_only=True), start=start_row
    ):
        if column - 1 >= len(row):
            break
        cell = row[column - 1]
        if cell is None:
            break
        name = str(cell).strip()
        if not name:
            break
        rows.append((ridx, name))
    wb.close()
    return rows


def _name_issues(name: str) -> List[str]:
    """Surface anything that's likely to make folder creation fail."""
    issues: List[str] = []
    bad = sorted({c for c in name if c in _INVALID_FS_CHARS})
    if bad:
        issues.append(f"invalid char(s): {''.join(bad)}")
    if any(ord(c) < 32 for c in name):
        issues.append("control character(s) in name")
    if name.endswith(" ") or name.endswith("."):
        issues.append("trailing space or dot (Windows strips these)")
    return issues


def preview(rows: List[Tuple[int, str]], dest_path: Path) -> int:
    """Print what we'd do. Returns the number of folders that would actually
    be created (excludes already-existing and obviously-bad names)."""
    print(f"\nDestination : {dest_path}")
    print(f"Spreadsheet rows read: {len(rows)} (column value, starting at the configured row)\n")

    will_create = 0
    already = 0
    bad = 0
    for ridx, name in rows:
        target = dest_path / name
        issues = _name_issues(name)
        flags: List[str] = []
        if issues:
            flags.extend(issues)
            bad += 1
        if target.exists():
            flags.append("already exists, will skip")
            already += 1
        if not issues and not target.exists():
            will_create += 1
        flag_str = f"   [{' | '.join(flags)}]" if flags else ""
        print(f"  row {ridx:4d}: {name}{flag_str}")

    print()
    print(f"  to create:     {will_create}")
    print(f"  already exist: {already}")
    print(f"  with issues:   {bad}")
    return will_create


def create_folders(rows: List[Tuple[int, str]], dest_path: Path) -> None:
    """Actually create the folders. Skips ones that already exist; reports
    each failure individually rather than bailing on the first error."""
    dest_path.mkdir(parents=True, exist_ok=True)
    created = 0
    skipped = 0
    failed: List[Tuple[str, str]] = []
    for _ridx, name in rows:
        target = dest_path / name
        try:
            target.mkdir(parents=False, exist_ok=False)
            print(f"  created : {target}")
            created += 1
        except FileExistsError:
            print(f"  exists  : {target}")
            skipped += 1
        except (OSError, ValueError) as e:
            print(f"  FAILED  : {target}   ({e})")
            failed.append((name, str(e)))

    print(f"\n  created: {created}   already existed: {skipped}   failed: {len(failed)}")
    if failed:
        print("\n  Failures:")
        for name, err in failed:
            print(f"    • {name}: {err}")


def main() -> None:
    p = argparse.ArgumentParser(
        description="Create folders named after column A of an Excel file."
    )
    p.add_argument("--xlsx", default=DEFAULT_XLSX, help="input spreadsheet path")
    p.add_argument("--dest", default=DEFAULT_DEST, help="parent folder for the new folders")
    p.add_argument("--start-row", type=int, default=DEFAULT_START_ROW,
                   help="first row to read (1-indexed; default %(default)s)")
    p.add_argument("--column", type=int, default=DEFAULT_COLUMN,
                   help="column to read (1=A, 2=B, ...; default %(default)s)")
    p.add_argument("--apply", action="store_true",
                   help="actually create folders (default: dry-run)")
    args = p.parse_args()

    xlsx = Path(args.xlsx)
    if not xlsx.is_file():
        print(f"Spreadsheet not found: {xlsx}")
        sys.exit(1)
    dest = Path(args.dest)

    print(f"Reading {xlsx}")
    print(f"  start row {args.start_row}, column {args.column}")
    rows = read_folder_names(str(xlsx), args.start_row, args.column)
    if not rows:
        print("  no folder names found — exiting")
        return

    to_create = preview(rows, dest)

    if not args.apply:
        print("\nDry-run — pass --apply to create the folders.")
        return
    if to_create == 0:
        print("\nNothing to create.")
        return

    confirm = input(
        f'\nCreate {to_create} folder(s) under {dest}?  type "y" to proceed: '
    ).strip().lower()
    if confirm != "y":
        print("Aborted — no folders created.")
        return

    create_folders(rows, dest)


if __name__ == "__main__":
    main()