"""The command line."""

from __future__ import annotations

import os

import pytest

from samba_sysvol_pull.cli import build_parser, main


# Every command parses with its options.
def test_parser() -> None:
    args = build_parser().parse_args(["run", "-n", "--full", "-s", "/etc/samba/smb.conf"])
    assert (args.command, args.dry_run, args.full, args.configfile) == (
        "run", True, True, "/etc/samba/smb.conf")
    assert build_parser().parse_args(["role"]).command == "role"


# run and role refuse to start without root, before touching anything.
def test_run_needs_root() -> None:
    if os.geteuid() == 0:
        pytest.skip("runs as root")
    assert main(["run", "--dry-run"]) == 2
    assert main(["role"]) == 2
