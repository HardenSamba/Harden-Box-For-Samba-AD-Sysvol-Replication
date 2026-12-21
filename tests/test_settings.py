"""The smb.conf options."""

from __future__ import annotations

from fakes import FakeLp
from samba_sysvol_pull import settings
from samba_sysvol_pull.constants import DEFAULT_EXCLUDES


# Nothing set: auto, no port of our own, the default exclusions, no problem.
def test_defaults() -> None:
    read = settings.read(FakeLp())
    assert (read.method, read.ssh_port, read.problems) == ("auto", None, ())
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


# samba-idmap-sync's former smb.conf option is no longer read: its port comes from
# its role line (ssh_port.choose).
def test_idmap_sync_option_is_not_read() -> None:
    read = settings.read(FakeLp({"idmap sync:ssh port": "2200"}))
    assert (read.ssh_port, read.problems) == (None, ())
    both = FakeLp({"idmap sync:ssh port": "2200", "sysvol pull:ssh port": "2222"})
    assert settings.read(both).ssh_port == 2222


# A port of our own that is no port number is reported and left out.
def test_wrong_ssh_port() -> None:
    for text in ("ssh", "0", "65536", "²", "-1"):
        wrong = settings.read(FakeLp({"sysvol pull:ssh port": text}))
        assert wrong.ssh_port is None
        assert len(wrong.problems) == 1 and "samba-idmap-sync's port" in wrong.problems[0]
