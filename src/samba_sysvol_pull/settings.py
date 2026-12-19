"""The smb.conf options samba-sysvol-pull reads."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .constants import DEFAULT_EXCLUDES, IDMAP_SSH_PORT, OPTION

METHODS = ("auto", "smb")
DEFAULT_PORT = 22


# The options of the [global] section, with the reason for every value that fell
# back to its default.
@dataclass(frozen=True)
class Settings:
    method: str = "auto"
    ssh_port: int = DEFAULT_PORT
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES
    problems: tuple[str, ...] = ()


# "sysvol pull:method", or "auto" and the reason the value given was not used.
def method(lp: Any) -> tuple[str, str | None]:
    text = lp.get(OPTION + "method")
    if text is None:
        return "auto", None
    value = str(text).strip().lower()
    if value in METHODS:
        return value, None
    return "auto", f"{OPTION}method = {text!r} is not one of {', '.join(METHODS)}; auto is used"


# The sshd port of the other controllers: "sysvol pull:ssh port", else
# samba-idmap-sync's, since both reach the same sshd, else 22.
def ssh_port(lp: Any) -> tuple[int, str | None]:
    for name in (OPTION + "ssh port", IDMAP_SSH_PORT):
        text = lp.get(name)
        if text is None:
            continue
        value = str(text).strip()
        if value.isdigit() and 0 < int(value) < 65536:
            return int(value), None
        return DEFAULT_PORT, f"{name} = {text!r} is not a port number; 22 is used"
    return DEFAULT_PORT, None


# The names and patterns neither copied nor deleted.
def excludes(lp: Any) -> tuple[str, ...]:
    text = lp.get(OPTION + "exclude")
    if text is None:
        return DEFAULT_EXCLUDES
    return tuple(item for item in re.split(r"[,\s]+", str(text)) if item)


# Reads every option from the loaded smb.conf.
def read(lp: Any) -> Settings:
    chosen, first = method(lp)
    port, second = ssh_port(lp)
    problems = tuple(item for item in (first, second) if item)
    return Settings(chosen, port, excludes(lp), problems)
