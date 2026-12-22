"""One file brought in line with the holder's: content and descriptor together."""

from __future__ import annotations

import contextlib
import logging
import os
import stat
import tempfile
from typing import Any

from . import mirror_acl, mirror_dirs
from .constants import NAME, TMP_PREFIX
from .entry import Entry
from .mirror import Mirror, error, lstat, rel

LOG = logging.getLogger(NAME)


# Writes content beside its target under a temporary name, synced to disk.
def write_temp(lpath: str, data: bytes) -> str:
    descriptor, tmp = tempfile.mkstemp(prefix=TMP_PREFIX, dir=os.path.dirname(lpath))
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        os.unlink(tmp)
        raise
    return tmp


# Puts a new file in place, its descriptor and time set on the new inode first, so
# that clients never see the file without its permissions. A folder in its place goes
# first; one that stays, for the excluded names in it, refuses the file.
def install(mirror: Mirror, tmp: str, lpath: str, entry: Entry, sd: Any) -> None:
    mirror.acl.set(tmp, sd)
    if entry.mtime:
        os.utime(tmp, (entry.mtime, entry.mtime), follow_symlinks=False)
    mirror_dirs.make_room(mirror, lpath)
    os.rename(tmp, lpath)


# Writes and installs one downloaded file; on failure the local copy stays.
def put(mirror: Mirror, entry: Entry, lpath: str, data: bytes, sd: Any) -> bool:
    try:
        tmp = write_temp(lpath, data)
    except OSError as failure:
        error(mirror, f"cannot write {rel(mirror, lpath)}: {failure}")
        return False
    try:
        install(mirror, tmp, lpath, entry, sd)
    except Exception as failure:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        error(mirror, f"cannot install {rel(mirror, lpath)}: {failure}")
        return False
    return True


# Downloads a file and its descriptor and replaces the local copy with them; a file
# that cannot be read keeps its local copy.
def fetch(mirror: Mirror, entry: Entry, rpath: str, lpath: str) -> None:
    if mirror.dry_run:
        try:
            mirror_dirs.make_room(mirror, lpath)
        except OSError as failure:
            error(mirror, f"could not install {rel(mirror, lpath)}: {failure}")
            return
        LOG.info("would copy %s", rel(mirror, lpath))
        mirror.stats.copied += 1
        return
    try:
        data, sd = mirror.source.read(rpath), mirror.source.sd(rpath)
    except Exception as failure:
        error(mirror, f"cannot read {rel(mirror, lpath)} on the holder: {failure}; "
              "local copy kept")
        return
    if put(mirror, entry, lpath, data, sd):
        LOG.info("copied %s", rel(mirror, lpath))
        mirror.stats.copied += 1


# Fetches a file whose size or time differs, or every file with --full; an unchanged
# file only has its descriptor checked.
def sync(mirror: Mirror, entry: Entry, rpath: str, lpath: str) -> None:
    found = lstat(lpath)
    unchanged = (found is not None and stat.S_ISREG(found.st_mode)
                 and found.st_size == entry.size and int(found.st_mtime) == entry.mtime)
    if unchanged and not mirror.full:
        mirror_acl.sync(mirror, rpath, lpath)
    else:
        fetch(mirror, entry, rpath, lpath)
