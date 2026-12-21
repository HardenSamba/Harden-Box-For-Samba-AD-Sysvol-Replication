"""The sshd port the rsync method reaches the other controllers on."""

from __future__ import annotations

import subprocess

from .constants import DEFAULT_PORT, OPTION, SSHD


# The port the local sshd listens on, read with sshd -T as samba-idmap-sync reads
# it, or None when it cannot be read.
def local_port(tool: str = SSHD) -> int | None:
    try:
        shown = subprocess.run([tool, "-T"], capture_output=True, text=True, timeout=10,
                               stdin=subprocess.DEVNULL, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    rows = (line.split() for line in shown.splitlines())
    ports = [row[1] for row in rows if len(row) == 2 and row[0] == "port"
             and row[1].isascii() and row[1].isdigit()]
    return int(ports[0]) if ports else None


# The port and where it comes from: "sysvol pull:ssh port", else samba-idmap-sync's
# ssh port, since both modules reach the same sshd, else the port the local sshd
# listens on, which samba-idmap-sync then uses too, else 22.
def choose(own: int | None, idmap: int | None) -> tuple[int, str]:
    if own is not None:
        return own, OPTION + "ssh port"
    if idmap is not None:
        return idmap, "samba-idmap-sync's ssh port"
    local = local_port()
    if local is not None:
        return local, "the port the local sshd listens on"
    return DEFAULT_PORT, "sshd -T could not be read"
