"""One entry's descriptor brought in line with the holder's."""

from __future__ import annotations

import logging
from typing import Any

from .constants import NAME
from .mirror import Mirror, error, rel

LOG = logging.getLogger(NAME)


# True when the local descriptor already says what the holder's says.
def same(mirror: Mirror, lpath: str, sd: Any) -> bool:
    if mirror.full:
        return False
    current = mirror.acl.get(lpath)
    return current is not None and bool(current.as_sddl(mirror.sid) == sd.as_sddl(mirror.sid))


# Writes the holder's descriptor on a local entry, or says it would.
def apply(mirror: Mirror, lpath: str, sd: Any) -> None:
    if mirror.dry_run:
        LOG.info("would set the ACL of %s", rel(mirror, lpath))
        mirror.stats.acls += 1
        return
    try:
        mirror.acl.set(lpath, sd)
    except Exception as failure:
        error(mirror, f"cannot set the ACL of {rel(mirror, lpath)}: {failure}")
        return
    LOG.info("ACL set on %s", rel(mirror, lpath))
    mirror.stats.acls += 1


# Reads the holder's descriptor of an entry, and applies it here when it differs.
def sync(mirror: Mirror, rpath: str, lpath: str) -> None:
    try:
        sd = mirror.source.sd(rpath)
    except Exception as failure:
        error(mirror, f"cannot read the descriptor of {rel(mirror, lpath)} on the holder: "
              f"{failure}")
        return
    if not same(mirror, lpath, sd):
        apply(mirror, lpath, sd)
