"""The options 0.1 read in smb.conf, as an upgrade lists them."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from samba_sysvol_pull import former_options
from samba_sysvol_pull.constants import DEFAULT_EXCLUDES

SOURCES = Path(__file__).resolve().parent.parent / "src"


# Runs the module as postinst does, in a process of its own (LoadParm keeps what it
# loaded for the whole process), on the given smb.conf text and a file it includes.
def listed(tmp_path: Path, text: str, included: str = "") -> list[str]:
    pytest.importorskip("samba.param")
    (tmp_path / "included.conf").write_text(included)
    path = tmp_path / "smb.conf"
    path.write_text(f"[global]\n\tinclude = {tmp_path / 'included.conf'}\n{text}")
    shown = subprocess.run([sys.executable, "-m", "samba_sysvol_pull.former_options"],
                           env={**os.environ, "SMB_CONF_PATH": str(path),
                                "PYTHONPATH": str(SOURCES)},
                           capture_output=True, text=True, check=True).stdout
    return shown.splitlines()


# Each option set is written as the configuration file takes it, whatever its
# spelling; samba-idmap-sync's and the ones not set are left out.
def test_options_set(tmp_path: Path) -> None:
    assert listed(tmp_path, "\tidmap sync:ssh port = 22\n") == []
    assert listed(tmp_path, "\tSysvol Pull : Method = smb\n\tsysvol pull:exclude =\n") == [
        "method = smb"]


# An included file and a continued line are followed, as 0.1 did.
def test_included_and_continued(tmp_path: Path) -> None:
    assert listed(tmp_path, "\tsysvol pull:ssh port = 2222\n",
                  "\tsysvol pull:exclude = DfsrPrivate, \\\nlocal\n") == [
        "ssh port = 2222", "exclude = DfsrPrivate, local"]


# Only the names the current list lacks are lost, however the former list was written.
def test_lost() -> None:
    former = {"sysvol pull:exclude": "DfsrPrivate local,*.bak"}
    assert former_options.lost(former, DEFAULT_EXCLUDES) == ["local", "*.bak"]
    assert former_options.lost(former, ("DfsrPrivate", "*.bak", "local", "other")) == []
    assert former_options.lost({"sysvol pull:exclude": "DfsrPrivate"}, DEFAULT_EXCLUDES) == []
    assert former_options.lost({"sysvol pull:method": "smb"}, DEFAULT_EXCLUDES) == []
