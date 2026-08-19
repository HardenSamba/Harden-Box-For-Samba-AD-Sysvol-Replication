"""Loading and schema validation of MODULE.yaml."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "module.schema.json"


# Reads MODULE.yaml from a module directory, refusing a tree that holds no
# manifest: absence means this is not a module, not that it fails the contract.
def load(module_dir: Path) -> dict[str, Any]:
    if not module_dir.is_dir():
        raise FileNotFoundError(f"{module_dir} is not a directory")
    path = module_dir / "MODULE.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"no MODULE.yaml at the root of {module_dir}")
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("MODULE.yaml must contain a mapping")
    return data


# Returns schema violations as human-readable strings.
def schema_errors(manifest: dict[str, Any]) -> list[str]:
    with SCHEMA_PATH.open(encoding="utf-8") as handle:
        schema = json.load(handle)
    validator = Draft202012Validator(schema)
    errors: list[str] = []
    for error in sorted(validator.iter_errors(manifest), key=lambda e: list(e.path)):
        location = ".".join(str(part) for part in error.path) or "(root)"
        errors.append(f"{location}: {error.message}")
    return errors
