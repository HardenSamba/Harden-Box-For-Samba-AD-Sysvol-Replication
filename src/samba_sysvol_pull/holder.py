"""The PDC emulator holder, read from the local directory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import PullError


# The holder of the PDC emulator role: whether it is this controller, its DNS name
# in lower case, its operatingSystem, and "samba" or "windows".
@dataclass(frozen=True)
class Holder:
    is_self: bool
    host: str
    operating_system: str | None
    kind: str


# Two DNs compared as the directory compares them: case and spaces after commas aside.
def same_dn(left: str, right: str) -> bool:
    return [part.strip().lower() for part in left.split(",")] == [
        part.strip().lower() for part in right.split(",")]


# samba-idmap-sync's rule: Windows always sets an operatingSystem that starts with
# "Windows"; Samba writes "Samba-<version>" when provisioning, often nothing on a join.
def runs_windows(operating_system: str | None) -> bool:
    return (operating_system or "").strip().lower().startswith("windows")


# The role owner's NTDS Settings DN, this controller's, and the owner's server object.
def owner_server(samdb: Any) -> tuple[str, str, Any]:
    import ldb

    try:
        found = samdb.search(base=samdb.domain_dn(), scope=ldb.SCOPE_BASE,
                             attrs=["fSMORoleOwner"])
        if not found or "fSMORoleOwner" not in found[0]:
            raise PullError("the domain object has no fSMORoleOwner")
        owner = str(found[0]["fSMORoleOwner"][0])
        server = samdb.search(base=ldb.Dn(samdb, owner).parent(), scope=ldb.SCOPE_BASE,
                              attrs=["dNSHostName", "serverReference"])
    except ldb.LdbError as failure:
        raise PullError(f"cannot read the PDC emulator holder: {failure}") from failure
    if not server or "dNSHostName" not in server[0]:
        raise PullError(f"{owner} has no server object with a dNSHostName "
                        "(was the role left on a removed controller?)")
    return owner, str(samdb.get_dsServiceName()), server[0]


# The operatingSystem of the computer object a server object references, if any.
def operating_system(samdb: Any, server: Any) -> str | None:
    import ldb

    if "serverReference" not in server:
        return None
    try:
        computer = samdb.search(base=str(server["serverReference"][0]),
                                scope=ldb.SCOPE_BASE, attrs=["operatingSystem"])
    except ldb.LdbError:
        return None
    if not computer or "operatingSystem" not in computer[0]:
        return None
    return str(computer[0]["operatingSystem"][0])


# Reads the PDC emulator holder from the fSMORoleOwner of the domain object.
def find(samdb: Any) -> Holder:
    owner, mine, server = owner_server(samdb)
    system = operating_system(samdb, server)
    kind = "windows" if runs_windows(system) else "samba"
    return Holder(same_dn(owner, mine), str(server["dNSHostName"][0]).lower(), system, kind)
