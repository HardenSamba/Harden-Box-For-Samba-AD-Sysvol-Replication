"""Contract rules that a JSON Schema cannot express."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

FORBIDDEN_DEPENDENCY = "hardensamba"
REQUIRED_FILES = ("README.md", "MODULE.yaml")
REQUIRED_DIRS = ("tests",)

# A file carrying this marker is exempt: it discusses the rule rather than breaks it.
ALLOW_MARKER = "modulekit: allow-provenance-marker"

SCANNED_SUFFIXES = frozenset(
    (".py", ".md", ".txt", ".yaml", ".yml", ".toml", ".cfg", ".sh", ".ps1")
)

# Markers revealing a forbidden provenance (contract 10.3).
PROVENANCE_PATTERNS = (
    r"ilspy|dnspy|dotpeek|reflector",
    r"decompil|disassembl|reverse[ -]?engineer",
    r"\b[A-Za-z0-9_]+\.cs\b",
)


# Rejects any dependency on the aggregator (contract 1.4).
def check_no_aggregator_dependency(manifest: dict[str, Any]) -> list[str]:
    modules = manifest.get("requires", {}).get("modules", [])
    if any(entry.get("name") == FORBIDDEN_DEPENDENCY for entry in modules):
        return [f"a module must never depend on {FORBIDDEN_DEPENDENCY} (contract 1.4)"]
    return []


# Verifies the repository layout required by contract 13.
def check_layout(module_dir: Path) -> list[str]:
    problems = [f"missing required file: {name}"
                for name in REQUIRED_FILES if not (module_dir / name).is_file()]
    problems += [f"missing required directory: {name}"
                 for name in REQUIRED_DIRS if not (module_dir / name).is_dir()]
    return problems


# Confirms the module name matches its directory and its Debian source package.
def check_name_consistency(module_dir: Path, manifest: dict[str, Any]) -> list[str]:
    name = manifest.get("name", "")
    problems: list[str] = []
    if module_dir.resolve().name != name:
        problems.append(f"manifest name {name!r} differs from the directory name")
    control = module_dir / "debian" / "control"
    if control.is_file():
        match = re.search(r"^Source:\s*(\S+)",
                          control.read_text(encoding="utf-8", errors="replace"), re.M)
        if match and match.group(1) != name:
            problems.append(
                f"debian/control Source is {match.group(1)!r}, expected {name!r}")
    return problems


# Flags provenance markers forbidden by contract 10.3.
def check_provenance(module_dir: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted(module_dir.rglob("*")):
        if not _is_scannable(path):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if ALLOW_MARKER in text:
            continue
        if any(re.search(pattern, text, re.I) for pattern in PROVENANCE_PATTERNS):
            problems.append(
                f"{path.relative_to(module_dir)}: forbidden provenance marker (contract 10.3)")
    return problems


# True when a path is a source file worth scanning.
def _is_scannable(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() not in SCANNED_SUFFIXES:
        return False
    return ".git" not in path.parts

# modulekit: allow-provenance-marker
