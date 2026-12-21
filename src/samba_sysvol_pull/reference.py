"""The idmap reference, as samba-idmap-sync reads it."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass

from .constants import IDMAP_SYNC
from .errors import PullError


# The idmap reference: its DNS name in lower case, whether it is this controller,
# where it comes from: "pdc" (the holder) or "setting" (samba-idmap-sync's
# reference option), and the sshd port samba-idmap-sync reaches the other
# controllers on, None when its ssh port is not set: it then uses the local sshd's.
@dataclass(frozen=True)
class Reference:
    host: str
    holds: bool
    source: str
    ssh_port: int | None = None


# The JSON object on the last line `samba-idmap-sync role` printed.
def json_line(text: str) -> dict[str, object]:
    lines = text.strip().splitlines()
    try:
        data = json.loads(lines[-1]) if lines else None
    except ValueError as failure:
        raise PullError(f"'{IDMAP_SYNC} role' printed no JSON line: {failure}") from failure
    if not isinstance(data, dict):
        raise PullError(f"'{IDMAP_SYNC} role' printed no JSON object")
    return data


# samba-idmap-sync's ssh port in the settings of its role line: always a number in
# 0.3, which read it from smb.conf; later, null when it is not set in its own
# configuration file. Anything that is no port number counts as null.
def ssh_port_of(data: dict[str, object]) -> int | None:
    found = data.get("settings")
    port = found.get("ssh_port") if isinstance(found, dict) else None
    if isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536:
        return port
    return None


# The reference in the role line of samba-idmap-sync 0.3 or later.
def parse(text: str) -> Reference:
    data = json_line(text)
    if "source" not in data:
        raise PullError(f"'{IDMAP_SYNC} role' does not say where the reference comes "
                        "from: samba-idmap-sync 0.3 or later is needed")
    try:
        return Reference(str(data["holder"]).lower().rstrip("."), bool(data["holds"]),
                         str(data["source"]), ssh_port_of(data))
    except KeyError as missing:
        raise PullError(f"'{IDMAP_SYNC} role' printed no {missing}") from None


# What `samba-idmap-sync role` printed, or why it could not say.
def run_role(tool: str) -> str:
    if not os.access(tool, os.X_OK):
        raise PullError(f"{tool} is not installed")
    try:
        result = subprocess.run([tool, "role"], capture_output=True, text=True,
                                timeout=120, check=False)
    except (OSError, subprocess.SubprocessError) as failure:
        raise PullError(f"'{tool} role' could not run: {failure}") from failure
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"exit status {result.returncode}"
        raise PullError(f"'{tool} role' failed: {reason}")
    return result.stdout


# The idmap reference, or None and the reason none could be read.
def read(tool: str = IDMAP_SYNC) -> tuple[Reference | None, str | None]:
    try:
        return parse(run_role(tool)), None
    except PullError as failure:
        return None, str(failure)
