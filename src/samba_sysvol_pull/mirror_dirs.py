"""Folders brought in line with the holder's, and what it no longer has removed."""

from __future__ import annotations

import logging
import os
import stat

from . import mirror_acl, mirror_remove
from .constants import NAME
from .mirror import Mirror, error, excluded, lstat, rel

LOG = logging.getLogger(NAME)


# Makes sure a folder with the holder's descriptor exists at a local path; False
# when it cannot be made.
def ensure(mirror: Mirror, rpath: str, lpath: str) -> bool:
    found = lstat(lpath)
    is_dir = found is not None and stat.S_ISDIR(found.st_mode)
    if not is_dir and not make(mirror, lpath, found is not None):
        return False
    mirror_acl.sync(mirror, rpath, lpath)
    return True


# Creates a folder at a local path, replacing the file found there, or says it would.
def make(mirror: Mirror, lpath: str, occupied: bool) -> bool:
    if mirror.dry_run:
        LOG.info("would create %s", rel(mirror, lpath))
        mirror.stats.dirs += 1
        return True
    try:
        if occupied:
            os.unlink(lpath)
        os.mkdir(lpath, 0o700)
    except OSError as failure:
        error(mirror, f"cannot create {rel(mirror, lpath)}: {failure}")
        return False
    LOG.info("created %s", rel(mirror, lpath))
    mirror.stats.dirs += 1
    return True


# Deletes the local entries of a folder that the holder no longer has, excluded
# names aside.
def delete_extras(mirror: Mirror, ldir: str, keep: set[str]) -> None:
    try:
        names = os.listdir(ldir)
    except (FileNotFoundError, NotADirectoryError):
        return
    for name in sorted(names):
        if name not in keep and not excluded(mirror, name):
            delete(mirror, os.path.join(ldir, name))


# Deletes the folder found where a file goes, or says it would. Raises when it stays:
# the file cannot take its place.
def make_room(mirror: Mirror, lpath: str) -> None:
    found = lstat(lpath)
    if found is not None and stat.S_ISDIR(found.st_mode) and not delete(mirror, lpath):
        raise OSError("the folder in its place holds excluded names, or entries that "
                      "cannot be deleted")


# Deletes one local entry, a folder with its content, or says it would; False when it
# stays. A folder that goes whole is one line and one count; one that stays, for the
# excluded names in it, gives a line and a count for each entry deleted in it.
def delete(mirror: Mirror, path: str) -> bool:
    gone = mirror_remove.remove(mirror, path)
    for each in gone:
        LOG.info("%s %s", "would delete" if mirror.dry_run else "deleted", rel(mirror, each))
        mirror.stats.deleted += 1
    return gone == [path]
