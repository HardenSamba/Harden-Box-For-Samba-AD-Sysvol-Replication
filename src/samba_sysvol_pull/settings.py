"""The smb.conf options samba-sysvol-pull reads."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .constants import DEFAULT_EXCLUDES, OPTION

METHODS = ("auto", "smb")


# The options of the [global] section, with the reason for every value that fell
# back to its default. ssh_port is None when "sysvol pull:ssh port" is not set:
# the port samba-idmap-sync uses is then taken (ssh_port.choose).
@dataclass(frozen=True)
class Settings:
    method: str = "auto"
    ssh_port: int | None = None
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


# "sysvol pull:ssh port", or None and the reason the value given was not used.
def ssh_port(lp: Any) -> tuple[int | None, str | None]:
    name = OPTION + "ssh port"
    text = lp.get(name)
    if text is None:
        return None, None
    value = str(text).strip()
    if value.isascii() and value.isdigit() and 0 < int(value) < 65536:
        return int(value), None
    return None, f"{name} = {text!r} is not a port number; samba-idmap-sync's port is used"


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
