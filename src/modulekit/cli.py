"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from modulekit import checks, manifest


# Runs every contract check against a module and prints a report.
def validate(module_dir: Path) -> int:
    try:
        data = manifest.load(module_dir)
    except (FileNotFoundError, ValueError) as exc:
        print(f"FAIL  {exc}")
        return 1
    problems = manifest.schema_errors(data)
    problems += checks.check_no_aggregator_dependency(data)
    problems += checks.check_layout(module_dir)
    problems += checks.check_name_consistency(module_dir, data)
    problems += checks.check_provenance(module_dir)
    if problems:
        print(f"FAIL  {len(problems)} contract violation(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"PASS  {data['name']} {data['version']} complies with contract 1.0")
    return 0


# Runs the coding standard checker over the given paths.
def lint(paths: list[str]) -> int:
    from modulekit.norms.cli import main as norms_main

    return norms_main(paths + ["--require-headers"])


# Prints the manifest schema so a maintainer can read every field.
def describe() -> int:
    with manifest.SCHEMA_PATH.open(encoding="utf-8") as handle:
        print(json.dumps(json.load(handle), indent=2))
    return 0


# Parses arguments and dispatches to a subcommand.
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="modulekit", description="HardenSamba module contract validator")
    sub = parser.add_subparsers(dest="command", required=True)
    validate_cmd = sub.add_parser("validate", help="check a module against the contract")
    validate_cmd.add_argument("path", nargs="?", default=Path("."), type=Path)
    sub.add_parser("manifest", help="print the manifest schema")
    lint_cmd = sub.add_parser("lint", help="check the coding standard")
    lint_cmd.add_argument("paths", nargs="*", default=["src"])
    args = parser.parse_args(argv)
    if args.command == "validate":
        return validate(args.path)
    if args.command == "lint":
        return lint(args.paths)
    return describe()


if __name__ == "__main__":
    sys.exit(main())
