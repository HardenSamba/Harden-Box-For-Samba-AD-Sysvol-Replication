"""The run and role commands."""

from __future__ import annotations

import logging
from pathlib import Path

from . import describe, former_options, plan, reference, rsync_pull, smb_pull, ssh_port
from .constants import EXIT_OK, NAME
from .domain import Domain
from .errors import PullError
from .holder import Holder, find
from .lock import Lock

LOG = logging.getLogger(NAME)


# Logs what is wrong with the configuration file, and the defaults used instead.
def warn(domain: Domain) -> None:
    for problem in domain.settings.problems:
        LOG.warning("%s", problem)


# Refuses a pass that would delete what only the exclude list 0.1 read in smb.conf
# kept (design 7); only says so when nothing would be written.
def check_former_excludes(domain: Domain, writes: bool) -> None:
    lost = former_options.lost(domain.lp, domain.settings.excludes)
    if not lost:
        return
    message = ("smb.conf still sets sysvol pull:exclude, which is no longer read, and exclude "
               f"in the configuration file lacks {', '.join(lost)}: a pass could delete "
               "entries kept so far. Add these names there, or delete the option from smb.conf")
    if writes:
        raise PullError(message)
    LOG.warning("%s", message)


# Prints the holder, the idmap reference, where this controller reads SYSVOL and,
# for rsync, over which sshd port.
def role(config: Path | None, configfile: str | None) -> int:
    domain = Domain(config, configfile)
    warn(domain)
    holder = find(domain.samdb)
    found, unknown = reference.read()
    chosen = plan.choose(holder, found, unknown, domain.settings)
    if chosen.method != "none":
        check_former_excludes(domain, writes=False)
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
def run(config: Path | None, configfile: str | None, dry_run: bool, full: bool) -> int:
    with Lock():
        domain = Domain(config, configfile)
        warn(domain)
        holder = find(domain.samdb)
        chosen = plan_pass(domain, holder)
        LOG.info("%s", describe.holder_line(holder))
        LOG.info("%s", describe.plan_line(chosen))
        if chosen.method != "none":
            check_former_excludes(domain, writes=not dry_run)
        if chosen.method == "rsync":
            rsync_pull.pull(domain, chosen.host, chosen.idmap_port, dry_run, full)
        elif chosen.method == "smb":
            smb_pull.pull(domain, chosen.host, dry_run, full)
    return EXIT_OK
