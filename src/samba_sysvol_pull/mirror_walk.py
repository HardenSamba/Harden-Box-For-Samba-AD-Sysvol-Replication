"""The SMB mirror pass: the guards, then the tree, folder by folder."""

from __future__ import annotations

import logging
import os

from . import mirror_acl, mirror_dirs, mirror_files
from .constants import NAME
from .entry import Entry
from .errors import PullError
from .mirror import Mirror, error, excluded, rel
from .stats import Stats

LOG = logging.getLogger(NAME)
EMPTY = "refusing to mirror what looks like an empty SYSVOL"


# The holder's top entries, refused when there is no Policies folder holding a
# policy: an empty SYSVOL would otherwise be mirrored here, deletions included.
def guarded_top(mirror: Mirror) -> list[Entry]:
    try:
        top = list(mirror.source.entries(mirror.remote_root))
    except Exception as failure:
        raise PullError(f"cannot list {mirror.remote_root} on the holder: {failure}") from failure
    policies = next((e for e in top if e.is_dir and e.name.lower() == "policies"), None)
    if policies is None:
        raise PullError(f"the holder has no {mirror.remote_root}\\Policies folder: {EMPTY}")
    try:
        content = list(mirror.source.entries(mirror.remote_root + "\\" + policies.name))
    except Exception as failure:
        raise PullError(f"cannot list the holder's Policies folder: {failure}") from failure
    if not any(entry.is_dir for entry in content):
        raise PullError(f"the holder's Policies folder holds no policy: {EMPTY}")
    return top


# Runs the pass: the guards, the realm folder's descriptor, then the whole tree.
def run(mirror: Mirror) -> Stats:
    if not os.path.isdir(mirror.local_root):
        raise PullError(f"{mirror.local_root} does not exist")
    top = guarded_top(mirror)
    mirror_acl.sync(mirror, mirror.remote_root, mirror.local_root)
    walk(mirror, mirror.remote_root, mirror.local_root, top)
    return mirror.stats


# The entries of a folder on the holder, or None, logged, when it cannot be listed.
def listed(mirror: Mirror, rdir: str, ldir: str) -> list[Entry] | None:
    try:
        return list(mirror.source.entries(rdir))
    except Exception as failure:
        error(mirror, f"cannot list {rel(mirror, ldir)} on the holder: {failure}; "
              "nothing deleted there")
        return None


# Brings one folder in line with the holder's; one that cannot be listed keeps all
# its local entries.
def walk(mirror: Mirror, rdir: str, ldir: str, entries: list[Entry] | None = None) -> None:
    found = listed(mirror, rdir, ldir) if entries is None else entries
    if found is None:
        return
    kept = sorted((entry for entry in found if entry.name not in (".", "..")
                   and not excluded(mirror, entry.name)), key=lambda entry: entry.name)
    for entry in kept:
        visit(mirror, entry, rdir + "\\" + entry.name, os.path.join(ldir, entry.name))
    mirror_dirs.delete_extras(mirror, ldir, {entry.name for entry in kept})


# Brings one entry in line: a folder and its content, or a file. Junctions and links
# on the holder are skipped.
def visit(mirror: Mirror, entry: Entry, rpath: str, lpath: str) -> None:
    if entry.is_reparse:
        LOG.warning("skipped %s: a junction or link on the holder", rel(mirror, lpath))
    elif entry.is_dir:
        if mirror_dirs.ensure(mirror, rpath, lpath):
            walk(mirror, rpath, lpath)
    else:
        mirror_files.sync(mirror, entry, rpath, lpath)
