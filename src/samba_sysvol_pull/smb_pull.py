"""The SMB method: files and descriptors from the holder, the POSIX side derived here."""

from __future__ import annotations

import logging

from . import mirror_walk
from .constants import NAME
from .domain import Domain
from .errors import PullError
from .local_acl import LocalAcl
from .mirror import Mirror
from .smb_source import SmbSource

LOG = logging.getLogger(NAME)


# One SMB pass from the holder into the local SYSVOL folder of the realm.
def pull(domain: Domain, host: str, dry_run: bool, full: bool) -> None:
    from samba.dcerpc import security

    mirror = Mirror(SmbSource(domain.lp, host), LocalAcl(domain), domain.realm,
                    domain.local_root, security.dom_sid(domain.domain_sid),
                    domain.settings.excludes, dry_run, full)
    stats = mirror_walk.run(mirror)
    LOG.info("%s%s", "dry run: " if dry_run else "", stats.summary())
    if stats.errors:
        raise PullError(f"{stats.errors} entries could not be brought in line; see above")
