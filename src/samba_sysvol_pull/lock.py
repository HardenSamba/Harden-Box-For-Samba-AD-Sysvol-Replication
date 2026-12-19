"""One pass at a time."""

from __future__ import annotations

import fcntl
import os

from .constants import LOCK_FILE
from .errors import PullError


# An exclusive lock on the lock file, held for one pass, taken without waiting.
class Lock:
    # Takes the lock, or fails at once when another pass holds it.
    def __enter__(self) -> Lock:
        os.makedirs(os.path.dirname(LOCK_FILE), exist_ok=True)
        self.fd = os.open(LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            raise PullError("another pass is running") from None
        return self

    # Releases the lock.
    def __exit__(self, *exc: object) -> None:
        os.close(self.fd)
