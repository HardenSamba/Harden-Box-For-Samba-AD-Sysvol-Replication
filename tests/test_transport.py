"""The rsync and ssh command lines, and the Policies listing guard."""

from __future__ import annotations

from samba_sysvol_pull import transport
from samba_sysvol_pull.settings import Settings

LISTING = (
    "drwxrwx---          4,096 2026/12/19 10:00:00 .\n"
    "drwxrwx---          4,096 2026/12/19 10:00:00 {31B2F340-016D-11D2-945F-00C04FB984F9}\n"
    "drwxrwx---          4,096 2026/12/19 10:00:00 {6AC1786C-016F-11D2-945F-00C04FB984F9}\n"
    "-rw-r--r--             12 2026/12/19 10:00:00 desktop.ini\n")


# The pass carries content, xattrs, ACLs and numeric owners, from the daemon module.
def test_rsync_command() -> None:
    command = transport.rsync_command("dc1.example.lan", 2222, "example.lan",
                                      "/var/lib/samba/sysvol/example.lan",
                                      Settings(), dry_run=True, full=False)
    for flag in ("--archive", "--xattrs", "--acls", "--numeric-ids", "--delete-after",
                 "--delay-updates", "--dry-run", "--exclude=DfsrPrivate"):
        assert flag in command
    assert command[-2:] == ["dc1.example.lan::sysvol/example.lan/",
                            "/var/lib/samba/sysvol/example.lan/"]
    rsh = next(argument for argument in command if argument.startswith("--rsh="))
    assert "-l samba-sysvol-pull" in rsh and "-p 2222" in rsh and "'" not in rsh


# --full compares by content.
def test_full_uses_checksums() -> None:
    command = transport.rsync_command("dc1", 22, "example.lan", "/x", Settings(), False, True)
    assert "--checksum" in command and "--dry-run" not in command


# The guard lists the source's Policies folder through the same daemon module.
def test_policies_command() -> None:
    command = transport.policies_command("dc3.example.lan", 2200, "example.lan")
    assert "--list-only" in command
    rsh = next(argument for argument in command if argument.startswith("--rsh="))
    assert "-p 2200" in rsh
    assert command[-1] == "dc3.example.lan::sysvol/example.lan/Policies/"


# Only folders count, "." aside.
def test_folders_listed() -> None:
    assert transport.folders_listed(LISTING) == 2
    assert transport.folders_listed(LISTING.splitlines()[0]) == 0
    assert transport.folders_listed("") == 0
