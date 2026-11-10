"""Create a folder for every joint in a project's _config.xlsx.

Same as the Dashboard's "Create joint folders" button, for use without
opening the app. Shows what it would do first; nothing is created until
you add --apply.

    python make_joint_folders.py "C:\\path\\to\\project\\_config.xlsx"
    python make_joint_folders.py "C:\\path\\to\\project\\_config.xlsx" --apply

The folders go next to the config file, one per joint, named as the
joint is written in the config's Short# column.
"""

import argparse
import sys

from lib.joint_folders import create_joint_folders, plan_joint_folders
from lib.project import load_project


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a folder for every joint in a project's config.")
    parser.add_argument("config", help="the project's _config.xlsx")
    parser.add_argument("--apply", action="store_true", help="create the folders (otherwise only show what would be done)")
    args = parser.parse_args()

    try:
        project = load_project(args.config)
    except FileNotFoundError as e:
        print(e)
        return 1
    if not project.joint_dict:
        print("No joints found in the config (looked for a Short# / Serial table).")
        return 1

    plan = plan_joint_folders(project)
    print(f"Project folder: {plan.root}")
    print(f"Joints in the config: {len(project.joint_dict)}")
    print(f"  to create:      {len(plan.to_create)}")
    print(f"  already there:  {len(plan.existing)}")
    for name, why in plan.invalid:
        print(f"  can't create {name!r}: {why}")
    if plan.to_create:
        print("  new: " + ", ".join(plan.to_create))

    if not args.apply:
        print("\nNothing created. Run again with --apply to create them.")
        return 0
    if not plan.to_create:
        print("\nNothing to create.")
        return 0

    result = create_joint_folders(project)
    print(f"\nCreated {len(result.created)} folder(s).")
    for name, err in result.failed:
        print(f"  failed {name}: {err}")
    return 1 if result.failed else 0


if __name__ == "__main__":
    sys.exit(main())
