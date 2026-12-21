"""The lines the role command prints."""

from __future__ import annotations

from samba_sysvol_pull import describe
from samba_sysvol_pull.reference import Reference


# A named reference is said to come from samba-idmap-sync's option, whatever file
# holds it (smb.conf in 0.3, its own configuration file later).
def test_reference_line() -> None:
    named = Reference("dc3.example.lan", False, "setting", None)
    assert describe.reference_line(named, None) == (
        "idmap reference: dc3.example.lan (samba-idmap-sync's reference option)")
    holder = Reference("dc1.example.lan", True, "pdc", 22)
    assert describe.reference_line(holder, None) == (
        "idmap reference: dc1.example.lan (the PDC emulator holder, this controller)")
    assert describe.reference_line(None, "x is not installed") == (
        "idmap reference: none (x is not installed)")


# The port line gives the port and where it comes from.
def test_port_line() -> None:
    assert describe.port_line(2200, "samba-idmap-sync's ssh port") == (
        "ssh port: 2200 (samba-idmap-sync's ssh port)")
