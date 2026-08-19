"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from modulekit import checks, manifest, writes

EXIT_CODES = """exit codes:
  0  the checks ran and found nothing to report
  1  the checks ran and the subject broke a rule
  2  there was nothing to check: a path that does not exist, or a tree
     that carries no MODULE.yaml and so is not a module at all"""


# Collects every contract violation the checks can find in a loaded manifest.
def _problems(module_dir: Path, data: dict[str, Any]) -> list[str]:
    problems = manifest.schema_errors(data)
    problems += checks.check_no_aggregator_dependency(data)
    problems += checks.check_layout(module_dir)
    problems += checks.check_name_consistency(module_dir, data)
    problems += checks.check_provenance(module_dir)
    problems += writes.check_config_dir(data)
    problems += writes.check_smb_fragment(data)
    problems += writes.check_declared_paths(data)
    return problems


# Runs every contract check against a module and prints a report: 2 when the
# tree is not a module at all, 1 when it is one and breaks the contract.
def validate(module_dir: Path) -> int:
    try:
        data = manifest.load(module_dir)
    except FileNotFoundError as exc:
        print(f"NOT A MODULE  {exc}, so nothing was validated")
        return 2
    except ValueError as exc:
        print(f"FAIL  {exc}")
        return 1
    problems = _problems(module_dir, data)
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
        prog="modulekit", description="HardenSamba module contract validator",
        epilog=EXIT_CODES, formatter_class=argparse.RawDescriptionHelpFormatter)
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
