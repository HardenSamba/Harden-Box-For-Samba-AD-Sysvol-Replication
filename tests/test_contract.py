"""Contract validator tests."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from modulekit import checks, manifest

MINIMAL = {
    "name": "samba-example",
    "summary": "A module used by the test suite.",
    "version": "1.0.0",
    "language": {"primary": "python"},
    "installs_on": ["domain-controller"],
    "requires": {"samba_ad_domain": True},
}


# A minimal well-formed manifest passes schema validation.
def test_minimal_manifest_is_valid() -> None:
    assert manifest.schema_errors(MINIMAL) == []


# A name that is not lowercase-hyphenated is rejected (contract 11.1).
def test_name_must_be_hyphenated_lowercase() -> None:
    assert any("name" in error
               for error in manifest.schema_errors(dict(MINIMAL, name="SambaExample")))


# Depending on the aggregator is refused (contract 1.4).
def test_aggregator_dependency_is_refused() -> None:
    bad = dict(MINIMAL,
               requires={"modules": [{"name": "hardensamba", "strength": "depends"}]})
    assert checks.check_no_aggregator_dependency(bad)


# A declared inter-module dependency is accepted (contract 1.3).
def test_declared_module_dependency_is_allowed() -> None:
    good = dict(MINIMAL,
                requires={"modules": [{"name": "samba-adws", "strength": "depends"}]})
    assert manifest.schema_errors(good) == []
    assert checks.check_no_aggregator_dependency(good) == []


# An undeclared manifest field is rejected rather than ignored.
def test_unknown_field_is_rejected() -> None:
    assert manifest.schema_errors(dict(MINIMAL, surprise="value"))


# Loading fails clearly when the manifest is absent.
def test_missing_manifest_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        manifest.load(tmp_path)


# The manifest round-trips through YAML.
def test_manifest_round_trip(tmp_path: Path) -> None:
    (tmp_path / "MODULE.yaml").write_text(yaml.safe_dump(MINIMAL), encoding="utf-8")
    assert manifest.load(tmp_path)["name"] == "samba-example"


# A provenance marker in any source file is reported.
def test_provenance_marker_is_flagged(tmp_path: Path) -> None:
    (tmp_path / "notes.md").write_text("obtained by decompiling the binary", encoding="utf-8")
    assert checks.check_provenance(tmp_path)


# A clean tree reports nothing.
def test_clean_tree_passes_provenance(tmp_path: Path) -> None:
    (tmp_path / "notes.md").write_text("Implemented from [MS-ADDM].", encoding="utf-8")
    assert checks.check_provenance(tmp_path) == []

# modulekit: allow-provenance-marker
