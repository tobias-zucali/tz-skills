#!/usr/bin/env python3
"""Offline setup, validation and preview-first project migration."""

import argparse
import json
import sys
from pathlib import Path

from workflow_core import WorkflowError, config, defaults, safe_path, yaml
from validate_workflow import inspect
from migrate_workflow import apply_changes, plan_migration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("setup", "check", "migrate"))
    parser.add_argument("--root", default=".")
    parser.add_argument("--config", default="track-tasks.yaml")
    parser.add_argument("--layout", choices=("human", "development"), default="human")
    parser.add_argument("--from-config")
    parser.add_argument("--decisions", help="JSON mapping of reviewed plain closures")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if args.command == "setup":
        value = yaml.safe_dump(defaults(args.layout), allow_unicode=True, sort_keys=False)
        destination = safe_path(root, args.config)
        if destination.exists() and destination.read_text() != value:
            raise WorkflowError("configuration exists; use migration for changes")
        print(value, end="")
        if args.apply and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(value)
        return 0
    if args.command == "check":
        report = inspect(root, args.config)
        if report["errors"]:
            print("\n".join(report["errors"]), file=sys.stderr)
            return 1
        print(f"Validated {report['projects']} specs, {len(report['active'])} active issues, and {len(report['closed'])} closed issues.")
        return 0
    reviews = json.loads(Path(args.decisions).read_text()) if args.decisions else {}
    summary, changes, original = plan_migration(root, args.config, reviews, args.from_config)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["unresolved"]:
        return 2
    if args.apply:
        apply_changes(root, changes, original, config(root, args.config)["exclude"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (WorkflowError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
