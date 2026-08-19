from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Tuple

from .report import check_file


# Expands the given paths into the list of .py files to check and the list of
# paths that do not exist, dropping any file whose path contains an excluded
# fragment (e.g. vendored dirs).
def iter_files(paths: List[str], exclude: List[str]) -> Tuple[List[Path], List[str]]:
    found: List[Path] = []
    missing: List[str] = []
    for raw in paths:
        target = Path(raw)
        if target.is_dir():
            found.extend(sorted(target.rglob("*.py")))
        elif target.suffix == ".py" and target.is_file():
            found.append(target)
        elif not target.exists():
            missing.append(raw)
    kept = [p for p in found if not any(x in p.as_posix() for x in exclude)]
    return kept, missing


# Parses the command-line flags into a namespace.
def _parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HardenSamba coding standard checker")
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--max-line", type=int, default=100)
    parser.add_argument("--max-functions", type=int, default=5)
    parser.add_argument("--max-classes", type=int, default=1)
    parser.add_argument("--max-func-lines", type=int, default=20)
    parser.add_argument("--max-nesting", type=int, default=2)
    parser.add_argument("--require-headers", action="store_true")
    parser.add_argument("--exclude", action="append", default=[])
    return parser.parse_args(argv)


# Builds the numeric limits dict from the parsed args.
def _limits_from(args: argparse.Namespace) -> Dict[str, int]:
    return {
        "max_line": args.max_line,
        "max_functions": args.max_functions,
        "max_classes": args.max_classes,
        "max_func_lines": args.max_func_lines,
        "max_nesting": args.max_nesting,
    }


# Reports what the run inspected and returns the exit status: 2 when a given
# path does not exist, 1 when a file broke a rule, 0 otherwise.
def _summarise(violations: List[str], files: List[Path], missing: List[str]) -> int:
    for path in missing:
        print(f"{path}: no such file or directory")
    if violations:
        print("\n".join(violations))
    if missing:
        print(f"\nNOT CHECKED: {len(missing)} of the given path(s) do not exist. "
              f"Inspected {len(files)} file(s), found {len(violations)} violation(s).")
        return 2
    if not files:
        print("\nNOT CHECKED: inspected 0 files, so nothing was checked.")
        return 0
    print(f"\n{len(violations)} violation(s) across {len(files)} file(s).")
    return 1 if violations else 0


# Runs the checker over every file and prints the violation summary.
def main(argv: List[str] | None = None) -> int:
    args = _parse_args(argv)
    limits = _limits_from(args)
    files, missing = iter_files(args.paths or ["src"], list(args.exclude))
    violations: List[str] = []
    for path in files:
        violations.extend(check_file(path, limits, args.require_headers))
    return _summarise(violations, files, missing)
