"""One entry of a folder listing on the holder."""

from __future__ import annotations

from dataclasses import dataclass


# A name in a folder listing: whether it is a folder or a reparse point, its size
# and its modification time in whole seconds.
@dataclass(frozen=True)
class Entry:
    name: str
    is_dir: bool
    is_reparse: bool
    size: int
    mtime: int
