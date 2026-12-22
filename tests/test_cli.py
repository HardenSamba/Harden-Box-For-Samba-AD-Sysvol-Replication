"""The command line."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from samba_sysvol_pull.cli import build_parser, main


# Every command parses with its options.
def test_parser() -> None:
    args = build_parser().parse_args(["run", "-n", "--full", "-s", "/etc/samba/smb.conf"])
    assert (args.command, args.dry_run, args.full, args.configfile) == (
        "run", True, True, "/etc/samba/smb.conf")
    assert build_parser().parse_args(["role"]).command == "role"


# --config names this module's file and -s Samba's smb.conf: neither is taken for
# the other.
def test_two_files() -> None:
    for command in ("run", "role"):
        args = build_parser().parse_args([command])
        assert (args.config, args.configfile) == (None, None)
        args = build_parser().parse_args([command, "--config", "/x.conf"])
        assert (args.config, args.configfile) == (Path("/x.conf"), None)
        args = build_parser().parse_args([command, "--configfile", "/smb.conf"])
        assert (args.config, args.configfile) == (None, "/smb.conf")


# run and role refuse to start without root, before touching anything.
def test_run_needs_root() -> None:
    if os.geteuid() == 0:
        pytest.skip("runs as root")
    assert main(["run", "--dry-run"]) == 2
    assert main(["role"]) == 2
