"""The smb.conf options."""

from __future__ import annotations

from fakes import FakeLp
from samba_sysvol_pull import settings
from samba_sysvol_pull.constants import DEFAULT_EXCLUDES


# Nothing set: auto, port 22, the default exclusions, no problem.
def test_defaults() -> None:
    read = settings.read(FakeLp())
    assert (read.method, read.ssh_port, read.problems) == ("auto", 22, ())
    assert read.excludes == DEFAULT_EXCLUDES


# Values are read whatever their case, and exclusions split on commas and spaces.
def test_values() -> None:
    read = settings.read(FakeLp({"sysvol pull:method": "SMB", "sysvol pull:ssh port": "2222",
                                 "sysvol pull:exclude": "DfsrPrivate, *.bak"}))
    assert (read.method, read.ssh_port) == ("smb", 2222)
    assert read.excludes == ("DfsrPrivate", "*.bak")


# A method that does not exist, such as the former "rsync", falls back to auto.
def test_unknown_method() -> None:
    read = settings.read(FakeLp({"sysvol pull:method": "rsync"}))
    assert read.method == "auto"
    assert len(read.problems) == 1


# The ssh port falls back to samba-idmap-sync's, which a value of our own overrides.
def test_ssh_port_falls_back_to_idmap_sync() -> None:
    assert settings.read(FakeLp({"idmap sync:ssh port": "2200"})).ssh_port == 2200
    both = FakeLp({"idmap sync:ssh port": "2200", "sysvol pull:ssh port": "2222"})
    assert settings.read(both).ssh_port == 2222
    wrong = settings.read(FakeLp({"idmap sync:ssh port": "ssh"}))
    assert (wrong.ssh_port, len(wrong.problems)) == (22, 1)
