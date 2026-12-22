"""The settings, from the module's own file, which Samba never reads (design 7)."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from . import config_file
from .constants import CONFIG_FILE, DEFAULT_EXCLUDES
from .errors import PullError

METHOD = "method"
SSH_PORT = "ssh port"
EXCLUDE = "exclude"
OPTIONS = (METHOD, SSH_PORT, EXCLUDE)
METHODS = ("auto", "smb")
MOST_PORT = 65535


# The method, the other controllers' sshd port and the names left alone, with the
# reason for every value that fell back to its default. ssh_port is None when it is
# not set: the port samba-idmap-sync uses is then taken (ssh_port.choose).
@dataclass(frozen=True)
class Settings:
    method: str = "auto"
    ssh_port: int | None = None
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES
    problems: tuple[str, ...] = ()


# The method, or auto and the reason the value given was not used.
def method(options: Mapping[str, str]) -> tuple[str, str | None]:
    text = options.get(METHOD, "auto")
    if text.lower() in METHODS:
        return text.lower(), None
    return "auto", f"{METHOD} = {text!r} is not one of {', '.join(METHODS)}; auto is used"


# The ssh port, or None and the reason the value given was not used.
def ssh_port(options: Mapping[str, str]) -> tuple[int | None, str | None]:
    text = options.get(SSH_PORT)
    if text is None:
        return None, None
    if re.fullmatch("[0-9]{1,5}", text) and 0 < int(text) <= MOST_PORT:
        return int(text), None
    return None, f"{SSH_PORT} = {text!r} is not a port number; samba-idmap-sync's port is used"


# The names in a list separated by commas or spaces.
def split(text: str) -> tuple[str, ...]:
    return tuple(item for item in re.split(r"[,\s]+", text) if item)


# The names and patterns neither copied nor deleted, or the default ones. A list
# with a byte that is not UTF-8 is refused: a name in it would match nothing, and a
# pass would delete what it keeps.
def excludes(options: Mapping[str, str]) -> tuple[str, ...]:
    text = options.get(EXCLUDE, "")
    if "\ufffd" in text:
        raise PullError(f"{EXCLUDE} = {text!r} is not UTF-8: save the configuration file "
                        "in UTF-8")
    return split(text) or DEFAULT_EXCLUDES


# Reads the configuration file: the one named, which must exist, or the package's,
# whose absence means the defaults (a link to a missing file is not an absence). The
# problems of the file come before those of the values.
def read(named: Path | None = None, usual: Path = Path(CONFIG_FILE)) -> Settings:
    if named is None and not os.path.lexists(usual):
        return Settings(problems=(f"{usual} does not exist; the defaults are used",))
    options, problems = config_file.read(named or usual, OPTIONS)
    chosen, first = method(options)
    port, second = ssh_port(options)
    problems += [item for item in (first, second) if item]
    return Settings(chosen, port, excludes(options), tuple(problems))
