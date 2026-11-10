"""Create a folder for every joint in a project's config, ready for photos.

The joints are the "Short#" column of the project's _config.xlsx, the
same list the app works from, and each folder is named exactly as the
joint is written there. Folders that already exist are left alone, and
nothing is ever deleted or renamed.

Used by the Dashboard's "Create joint folders" button and by
``make_joint_folders.py`` on the command line.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

_INVALID_CHARS = set('<>:"/\\|?*')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


@dataclass
class FolderPlan:
    """What creating the joint folders would do, before anything is made."""

    root: Path
    to_create: List[str] = field(default_factory=list)
    existing: List[str] = field(default_factory=list)
    invalid: List[Tuple[str, str]] = field(default_factory=list)  # (name, why)


@dataclass
class FolderResult:
    created: List[str] = field(default_factory=list)
    existing: List[str] = field(default_factory=list)
    failed: List[Tuple[str, str]] = field(default_factory=list)  # (name, error)


def name_problem(name: str) -> str:
    """Why Windows would refuse a folder of this name, or "" if it is fine."""
    bad = sorted({c for c in name if c in _INVALID_CHARS})
    if bad:
        return "contains " + " ".join(bad)
    if any(ord(c) < 32 for c in name):
        return "contains a control character"
    if name.endswith((" ", ".")):
        return "ends with a space or a dot"
    if name.split(".")[0].upper() in _RESERVED:
        return "is a name Windows reserves"
    if name.startswith(("_", ".")):
        return "starts with _ or . (the app skips such folders)"
    return ""


def plan_joint_folders(project) -> FolderPlan:
    """Which joint folders are missing from the project folder."""
    root = Path(project.project_root)
    plan = FolderPlan(root=root)
    for short in project.joint_dict:
        name = str(short).strip()
        problem = name_problem(name)
        if problem:
            plan.invalid.append((name, problem))
        elif (root / name).is_dir():
            plan.existing.append(name)
        else:
            plan.to_create.append(name)
    return plan


def create_joint_folders(project) -> FolderResult:
    """Create the missing joint folders. Never deletes or renames anything."""
    plan = plan_joint_folders(project)
    result = FolderResult(existing=list(plan.existing))
    for name in plan.to_create:
        try:
            (plan.root / name).mkdir(exist_ok=False)
            result.created.append(name)
        except FileExistsError:
            result.existing.append(name)
        except OSError as e:
            result.failed.append((name, str(e)))
    return result
