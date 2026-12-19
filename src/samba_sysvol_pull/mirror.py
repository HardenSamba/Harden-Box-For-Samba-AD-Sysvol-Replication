"""The state of one SMB mirror pass, and the helpers every step shares."""

from __future__ import annotations

import fnmatch
import logging
import os
from dataclasses import dataclass, field
from typing import Any

from .constants import DEFAULT_EXCLUDES, NAME
from .stats import Stats

LOG = logging.getLogger(NAME)


# One pass: the holder's share and its realm folder, the local descriptors and the
# local realm folder, the domain SID for SDDL, the excluded names, the mode, and
# what changed. A folder that cannot be listed keeps its entries, and a file that
# cannot be read keeps its local copy: an error never turns into a deletion.
@dataclass
class Mirror:
    source: Any
    acl: Any
    remote_root: str
    local_root: str
    sid: Any
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES
    dry_run: bool = False
    full: bool = False
    stats: Stats = field(default_factory=Stats)


# A local path relative to the realm folder, for messages.
def rel(mirror: Mirror, path: str) -> str:
    relative = os.path.relpath(path, mirror.local_root)
    return os.path.basename(mirror.local_root) if relative == "." else relative


# True when a name matches an excluded pattern, case aside.
def excluded(mirror: Mirror, name: str) -> bool:
    lowered = name.lower()
    return any(fnmatch.fnmatchcase(lowered, pattern.lower()) for pattern in mirror.excludes)


# Logs an error and counts it: the pass goes on, and fails at its end.
def error(mirror: Mirror, message: str) -> None:
    LOG.error("%s", message)
    mirror.stats.errors += 1


# The local entry at a path, without following a link, or None.
def lstat(path: str) -> os.stat_result | None:
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
