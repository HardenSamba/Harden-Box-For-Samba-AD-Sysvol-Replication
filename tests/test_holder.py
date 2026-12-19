"""The PDC emulator holder, read from a fake directory."""

from __future__ import annotations

from typing import Any

import pytest

from samba_sysvol_pull.errors import PullError
from samba_sysvol_pull.holder import find

ldb = pytest.importorskip("ldb")
DOMAIN = "DC=example,DC=lan"
SITE = "CN=Servers,CN=Default-First-Site-Name,CN=Sites,CN=Configuration," + DOMAIN


# A directory whose objects are a dict keyed by lower-case DN.
class FakeSam(ldb.Ldb):  # type: ignore[misc]
    # Keeps the objects and this controller's name.
    def __init__(self, objects: dict[str, dict[str, list[str]]], me: str) -> None:
        super().__init__()
        self.objects, self.me = objects, me

    # The domain DN.
    def domain_dn(self) -> str:
        return DOMAIN

    # This controller's NTDS Settings DN.
    def get_dsServiceName(self) -> str:
        return f"CN=NTDS Settings,CN={self.me},{SITE}"

    # One object, or "no such object" as ldb says it.
    def search(self, base: Any = None, scope: Any = None, attrs: Any = None) -> list[Any]:
        key = str(base).lower()
        if key not in self.objects:
            raise ldb.LdbError(32, "no such object")
        return [self.objects[key]]


# A directory where DC1 holds the role, with the given operatingSystem.
def sam(os_name: str | None, holder: str = "DC1", me: str = "DC2") -> FakeSam:
    computer = f"CN={holder},OU=Domain Controllers,{DOMAIN}"
    return FakeSam({
        DOMAIN.lower(): {"fSMORoleOwner": [f"CN=NTDS Settings,CN={holder},{SITE}"]},
        f"CN={holder},{SITE}".lower(): {"dNSHostName": [f"{holder}.Example.LAN"],
                                        "serverReference": [computer]},
        computer.lower(): {} if os_name is None else {"operatingSystem": [os_name]},
    }, me)


# A Windows holder is told apart by its operatingSystem.
def test_windows_holder() -> None:
    found = find(sam("Windows Server 2022 Standard"))
    assert (found.kind, found.host, found.is_self) == ("windows", "dc1.example.lan", False)


# A provisioned Samba holder says Samba; a joined one often says nothing.
def test_samba_holders() -> None:
    for os_name in ("Samba-4.25.3", None):
        assert find(sam(os_name)).kind == "samba"


# This controller holding the role is recognised.
def test_self() -> None:
    assert find(sam(None, holder="DC2")).is_self


# A role left on a removed controller is reported, not taken for a holder.
def test_removed_holder() -> None:
    directory = sam("Windows Server 2022 Standard")
    del directory.objects[f"CN=DC1,{SITE}".lower()]
    with pytest.raises(PullError):
        find(directory)
