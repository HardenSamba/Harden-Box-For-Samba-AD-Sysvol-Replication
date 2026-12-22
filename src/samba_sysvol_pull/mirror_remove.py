"""A local entry removed, what `exclude` names in it kept at any depth, as rsync does.

Folders are walked through open descriptors, as shutil.rmtree does: a symbolic link is
removed, never followed, even one put in a folder's place during the pass.
"""

from __future__ import annotations

import os
import stat

from .mirror import Mirror, error, excluded, rel

FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


# Removes one entry, found in the open folder `parent` when there is one. Returns the
# path itself when it is gone whole, else the paths gone in it. A dry run removes
# nothing and returns the same.
def remove(mirror: Mirror, path: str, parent: int | None = None) -> list[str]:
    gone: list[str] = []
    try:
        if take(mirror, path, parent, gone):
            return [path]
    except OSError as failure:
        error(mirror, f"cannot delete {rel(mirror, path)}: {failure}")
    return gone


# Removes a file or a link, or a folder once nothing is left in it; False when the
# folder stays, with what is gone in it added to `gone`.
def take(mirror: Mirror, path: str, parent: int | None, gone: list[str]) -> bool:
    name = path if parent is None else os.path.basename(path)
    is_dir = stat.S_ISDIR(os.lstat(name, dir_fd=parent).st_mode)
    if is_dir and not empty(mirror, path, os.open(name, FOLDER, dir_fd=parent), gone):
        return False
    if not mirror.dry_run:
        (os.rmdir if is_dir else os.unlink)(name, dir_fd=parent)
    return True


# Removes the content of an open folder, excluded names aside, and closes it; True
# when nothing is left in it. What is gone is added to `gone`.
def empty(mirror: Mirror, path: str, folder: int, gone: list[str]) -> bool:
    try:
        names = sorted(os.listdir(folder))
        for name in (each for each in names if not excluded(mirror, each)):
            gone += remove(mirror, os.path.join(path, name), folder)
    finally:
        os.close(folder)
    return {os.path.join(path, name) for name in names} <= set(gone)
