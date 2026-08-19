"""What the command line reports when it inspected nothing."""

from __future__ import annotations

from pathlib import Path

import pytest

from modulekit import cli

Capture = pytest.CaptureFixture[str]

MODULE = """\
name: samba-example
summary: A module used by the test suite.
version: 1.0.0
language:
  primary: python
installs_on:
- domain-controller
requires:
  samba_ad_domain: true
"""


# A lint path that is not there fails the run rather than passing it, so a
# typo in a CI invocation cannot be read as a clean result.
def test_lint_on_a_missing_path_exits_non_zero(tmp_path: Path, capsys: Capture) -> None:
    code = cli.main(["lint", str(tmp_path / "src")])
    out = capsys.readouterr().out
    assert code == 2
    assert "no such file or directory" in out
    assert "NOT CHECKED" in out


# A missing path is still reported when another path in the same run is fine.
def test_lint_reports_a_missing_path_beside_a_real_one(tmp_path: Path,
                                                       capsys: Capture) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "ok.py").write_text("# Does nothing.\ndef f() -> None:\n    pass\n")
    code = cli.main(["lint", str(tmp_path / "src"), str(tmp_path / "gone")])
    assert code == 2
    out = capsys.readouterr().out
    assert "1 of the given path(s) do not exist" in out
    assert "Inspected 1 file(s), found 0 violation(s)." in out


# A directory holding no Python says so in words that cannot be skim-read as a
# pass, instead of the "0 violation(s)" a clean run prints.
def test_lint_on_an_empty_tree_says_it_checked_nothing(tmp_path: Path,
                                                       capsys: Capture) -> None:
    (tmp_path / "src").mkdir()
    code = cli.main(["lint", str(tmp_path / "src")])
    out = capsys.readouterr().out
    assert code == 0
    assert "NOT CHECKED: inspected 0 files, so nothing was checked." in out
    assert "violation(s)" not in out


# A run that did inspect files keeps the count that a reviewer compares against.
def test_lint_on_a_real_tree_still_reports_the_file_count(tmp_path: Path,
                                                          capsys: Capture) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "ok.py").write_text("# Does nothing.\ndef f() -> None:\n    pass\n")
    code = cli.main(["lint", str(tmp_path / "src")])
    out = capsys.readouterr().out
    assert code == 0
    assert "0 violation(s) across 1 file(s)." in out
    assert "NOT CHECKED" not in out


# A tree with no manifest is not a module, and says so with an exit code
# distinct from the one a non-compliant module earns.
def test_validate_on_a_tree_with_no_manifest_says_not_a_module(tmp_path: Path,
                                                               capsys: Capture) -> None:
    code = cli.main(["validate", str(tmp_path)])
    assert code == 2
    assert capsys.readouterr().out.startswith("NOT A MODULE")


# A module that carries a manifest and breaks the contract still exits 1.
def test_validate_on_a_non_compliant_module_exits_one(tmp_path: Path,
                                                      capsys: Capture) -> None:
    (tmp_path / "samba-example").mkdir()
    (tmp_path / "samba-example" / "MODULE.yaml").write_text(MODULE, encoding="utf-8")
    code = cli.main(["validate", str(tmp_path / "samba-example")])
    assert code == 1
    assert capsys.readouterr().out.startswith("FAIL")


# A path that is not a directory at all is not a module either.
def test_validate_on_a_missing_directory_says_not_a_module(tmp_path: Path,
                                                           capsys: Capture) -> None:
    code = cli.main(["validate", str(tmp_path / "gone")])
    assert code == 2
    assert "is not a directory" in capsys.readouterr().out
