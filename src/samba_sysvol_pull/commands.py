"""The run and role commands."""

from __future__ import annotations

import logging

from . import describe, plan, reference, rsync_pull, smb_pull, ssh_port
from .constants import EXIT_OK, NAME
from .domain import Domain
from .holder import Holder, find
from .lock import Lock

LOG = logging.getLogger(NAME)


# Logs every option that fell back to its default.
def warn(domain: Domain) -> None:
    for problem in domain.settings.problems:
        LOG.warning("%s", problem)


# Prints the holder, the idmap reference, where this controller reads SYSVOL and,
# for rsync, over which sshd port.
def role(configfile: str | None) -> int:
    domain = Domain(configfile)
    warn(domain)
    holder = find(domain.samdb)
    found, unknown = reference.read()
    chosen = plan.choose(holder, found, unknown, domain.settings)
    print(describe.holder_line(holder))
    print(describe.reference_line(found, unknown))
    print(describe.plan_line(chosen))
    if chosen.method == "rsync":
        port, origin = ssh_port.choose(domain.settings.ssh_port, chosen.idmap_port)
        print(describe.port_line(port, origin))
    print(f"local SYSVOL: {domain.local_root}")
    return EXIT_OK


# The plan of this pass; samba-idmap-sync is asked only when its answer matters.
def plan_pass(domain: Domain, holder: Holder) -> plan.Plan:
    found: reference.Reference | None = None
    unknown: str | None = None
    if not holder.is_self and domain.settings.method == "auto":
        found, unknown = reference.read()
    if found is None and unknown is not None:
        LOG.warning("no idmap reference: %s", unknown)
    return plan.choose(holder, found, unknown, domain.settings)


# Runs one pass under the lock.
def run(configfile: str | None, dry_run: bool, full: bool) -> int:
    with Lock():
        domain = Domain(configfile)
        warn(domain)
        holder = find(domain.samdb)
        chosen = plan_pass(domain, holder)
        LOG.info("%s", describe.holder_line(holder))
        LOG.info("%s", describe.plan_line(chosen))
        if chosen.method == "rsync":
            rsync_pull.pull(domain, chosen.host, chosen.idmap_port, dry_run, full)
        elif chosen.method == "smb":
            smb_pull.pull(domain, chosen.host, dry_run, full)
    return EXIT_OK
