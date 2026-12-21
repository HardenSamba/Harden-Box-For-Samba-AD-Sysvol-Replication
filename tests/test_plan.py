"""Where each pass reads SYSVOL, in every case of the design."""

from __future__ import annotations

from samba_sysvol_pull.holder import Holder
from samba_sysvol_pull.plan import choose
from samba_sysvol_pull.reference import Reference
from samba_sysvol_pull.settings import Settings

WINDOWS = Holder(False, "win1.example.lan", "Windows Server 2022 Standard", "windows")
SAMBA = Holder(False, "dc1.example.lan", "Samba-4.25.3", "samba")
SELF = Holder(True, "dc2.example.lan", None, "samba")
NAMED = Reference("dc3.example.lan", False, "setting")


# The method and host chosen for a holder and a reference.
def chosen(holder: Holder, found: Reference | None,
           settings: Settings = Settings()) -> tuple[str, str]:
    plan = choose(holder, found, None if found else "why", settings)
    return plan.method, plan.host


# The holder itself has nothing to do.
def test_this_controller_is_the_holder() -> None:
    assert chosen(SELF, Reference("dc2.example.lan", True, "pdc")) == ("none", "")
    assert chosen(SELF, None) == ("none", "")


# A Samba holder that is the reference is copied with rsync.
def test_samba_holder_that_is_the_reference() -> None:
    assert chosen(SAMBA, Reference("dc1.example.lan", False, "pdc")) == (
        "rsync", "dc1.example.lan")


# With a Windows holder, the named reference reads it over SMB.
def test_windows_holder_this_controller_is_the_reference() -> None:
    found = Reference("dc2.example.lan", True, "setting")
    assert chosen(WINDOWS, found) == ("smb", "win1.example.lan")


# With a Windows holder, the other controllers copy the reference with rsync.
def test_windows_holder_other_controller() -> None:
    assert chosen(WINDOWS, NAMED) == ("rsync", "dc3.example.lan")


# With "reference priority = reference", a Samba holder is relayed the same way.
def test_samba_holder_with_reference_priority() -> None:
    found = Reference("dc2.example.lan", True, "setting")
    assert chosen(SAMBA, found) == ("smb", "dc1.example.lan")
    assert chosen(SAMBA, NAMED) == ("rsync", "dc3.example.lan")


# Without a reference, the holder is read over SMB, whatever it runs.
def test_no_reference_reads_the_holder_over_smb() -> None:
    assert chosen(WINDOWS, None) == ("smb", "win1.example.lan")
    assert chosen(SAMBA, None) == ("smb", "dc1.example.lan")


# A Windows holder is never copied with rsync, even if taken for the reference.
def test_never_rsync_from_a_windows_holder() -> None:
    found = Reference("win1.example.lan", False, "pdc")
    assert chosen(WINDOWS, found) == ("smb", "win1.example.lan")


# "method = smb" reads the holder directly, past the reference.
def test_method_smb() -> None:
    for holder in (WINDOWS, SAMBA):
        assert chosen(holder, NAMED, Settings(method="smb")) == ("smb", holder.host)


# Both rsync plans carry samba-idmap-sync's ssh port, the one of its role line.
def test_rsync_carries_the_idmap_sync_port() -> None:
    holder_is_reference = Reference("dc1.example.lan", False, "pdc", 2200)
    assert choose(SAMBA, holder_is_reference, None, Settings()).idmap_port == 2200
    named = Reference("dc3.example.lan", False, "setting", None)
    assert choose(WINDOWS, named, None, Settings()).idmap_port is None
    relayed = Reference("dc3.example.lan", False, "setting", 2222)
    assert choose(WINDOWS, relayed, None, Settings()).idmap_port == 2222
