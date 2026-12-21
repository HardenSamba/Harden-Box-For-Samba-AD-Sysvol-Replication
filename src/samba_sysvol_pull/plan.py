"""Where a pass reads SYSVOL, and how."""

from __future__ import annotations

from dataclasses import dataclass

from .constants import OPTION
from .holder import Holder
from .reference import Reference
from .settings import Settings


# The method of a pass ("none", "rsync" or "smb"), the host the files come from
# ("" for none), why, and for rsync samba-idmap-sync's ssh port (None: not set).
@dataclass(frozen=True)
class Plan:
    method: str
    host: str
    why: str
    idmap_port: int | None = None


# With a known reference: rsync only from the reference, whose identifiers every
# controller follows; the reference itself reads the holder over SMB.
def with_reference(holder: Holder, reference: Reference) -> Plan:
    if reference.host == holder.host and holder.kind == "windows":
        return Plan("smb", holder.host, "samba-idmap-sync takes the Windows holder "
                    "for the reference; SMB needs none")
    if reference.host == holder.host:
        return Plan("rsync", holder.host, "the PDC emulator holder is the idmap reference",
                    reference.ssh_port)
    if reference.holds:
        return Plan("smb", holder.host, "this controller is the idmap reference: it brings "
                    "SYSVOL from the holder for the other Samba controllers")
    return Plan("rsync", reference.host,
                "from the idmap reference, which brings SYSVOL from the holder",
                reference.ssh_port)


# Files originate on the PDC emulator holder. rsync copies POSIX identifiers as they
# are, so it is used only from the idmap reference; everything else goes over SMB.
def choose(holder: Holder, reference: Reference | None, unknown: str | None,
           settings: Settings) -> Plan:
    if holder.is_self:
        return Plan("none", "", "this controller holds the PDC emulator role: it is the source")
    if settings.method == "smb":
        return Plan("smb", holder.host, f"{OPTION}method = smb")
    if reference is None:
        return Plan("smb", holder.host, f"no idmap reference ({unknown}); SMB needs none")
    return with_reference(holder, reference)
