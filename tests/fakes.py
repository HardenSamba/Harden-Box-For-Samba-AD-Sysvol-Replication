"""In-memory stand-ins for the holder's share, the local descriptors and smb.conf."""

from __future__ import annotations

import os
from typing import Any

from samba_sysvol_pull.entry import Entry

REALM = "example.lan"
GPO = "{31B2F340-016D-11D2-945F-00C04FB984F9}"


# A descriptor that renders as the SDDL it was given.
class FakeSd:
    # Keeps the SDDL.
    def __init__(self, sddl: str) -> None:
        self.sddl = sddl

    # The SDDL, whatever the domain SID.
    def as_sddl(self, sid: Any = None) -> str:
        return self.sddl


# A holder's SYSVOL: {"realm\\Policies\\x": ("dir" or bytes, sddl, mtime)}, with
# paths whose listing or descriptor fails.
class FakeSource:
    # Copies the tree, so that a test can change it between passes.
    def __init__(self, tree: dict[str, tuple[Any, str, int]]) -> None:
        self.tree = dict(tree)
        self.fail_list: set[str] = set()
        self.fail_sd: set[str] = set()
        self.reads = 0

    # The entries of one folder, as SmbSource lists them.
    def entries(self, path: str) -> list[Entry]:
        if path in self.fail_list or self.tree.get(path, ("",))[0] != "dir":
            raise OSError("NT_STATUS_ACCESS_DENIED")
        prefix = path + "\\"
        return [Entry(key[len(prefix):], content == "dir", False,
                      0 if content == "dir" else len(content), mtime)
                for key, (content, _, mtime) in self.tree.items()
                if key.startswith(prefix) and "\\" not in key[len(prefix):]]

    # The content of one file.
    def read(self, path: str) -> bytes:
        self.reads += 1
        return bytes(self.tree[path][0])

    # The descriptor of one entry.
    def sd(self, path: str) -> FakeSd:
        if path in self.fail_sd:
            raise OSError("NT_STATUS_ACCESS_DENIED")
        return FakeSd(self.tree[path][1])


# Local descriptors keyed by inode, so that a rename keeps them, as an xattr does.
class FakeAcl:
    # No descriptor yet.
    def __init__(self) -> None:
        self.store: dict[tuple[int, int], Any] = {}
        self.sets = 0

    # The descriptor stored on a path, or None.
    def get(self, path: str) -> Any:
        try:
            found = os.lstat(path)
        except FileNotFoundError:
            return None
        return self.store.get((found.st_dev, found.st_ino))

    # Stores a descriptor on a path.
    def set(self, path: str, sd: Any) -> None:
        found = os.lstat(path)
        self.sets += 1
        self.store[(found.st_dev, found.st_ino)] = sd


# smb.conf as LoadParm reads it: an option's value, or None when it is not set.
class FakeLp(dict[str, str]):
    # The value of an option of [global].
    def get(self, name: str, service: Any = None) -> Any:  # type: ignore[override]
        return super().get(name)


# A holder's SYSVOL with one policy, a logon script, and a DfsrPrivate folder.
def holder_tree() -> dict[str, tuple[Any, str, int]]:
    gpo = REALM + "\\Policies\\" + GPO
    return {
        REALM: ("dir", "D:ROOT", 0),
        REALM + "\\Policies": ("dir", "D:POL", 0),
        gpo: ("dir", "D:GPO", 0),
        gpo + "\\GPT.INI": (b"[General]\r\nVersion=3\r\n", "D:GPTINI", 1_700_000_000),
        gpo + "\\Machine": ("dir", "D:MACH", 0),
        gpo + "\\Machine\\Registry.pol": (b"PReg\x01\x00\x00\x00", "D:REG", 1_700_000_100),
        REALM + "\\scripts": ("dir", "D:SCRIPTS", 0),
        REALM + "\\scripts\\logon.cmd": (b"@echo off\r\n", "D:LOGON", 1_700_000_200),
        REALM + "\\DfsrPrivate": ("dir", "D:DFSR", 0),
        REALM + "\\DfsrPrivate\\secret": (b"x", "D:X", 1),
    }
