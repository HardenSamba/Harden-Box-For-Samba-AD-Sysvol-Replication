"""What a pass of the SMB method changed."""

from __future__ import annotations

from dataclasses import dataclass


# The changes and errors of one pass.
@dataclass
class Stats:
    copied: int = 0
    dirs: int = 0
    acls: int = 0
    deleted: int = 0
    errors: int = 0

    # One line for the journal.
    def summary(self) -> str:
        return (f"{self.copied} files copied, {self.dirs} folders created, "
                f"{self.acls} ACLs updated, {self.deleted} entries deleted, "
                f"{self.errors} errors")
