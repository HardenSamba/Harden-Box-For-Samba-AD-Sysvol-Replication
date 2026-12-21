"""The rsync method: the mappings first, then the files from the idmap reference."""

from __future__ import annotations

import logging
import os
import subprocess

from . import ssh_port, transport
from .constants import CONFIG_DIR, IDMAP_SYNC, NAME, RSYNC_MODULE
from .domain import Domain
from .errors import PullError

LOG = logging.getLogger(NAME)


# Refuses to start without this controller's key and the trusted host keys.
def check_keys() -> None:
    for name in ("id_ed25519", "known_hosts"):
        if not os.path.isfile(os.path.join(CONFIG_DIR, name)):
            raise PullError(f"{CONFIG_DIR}/{name} is missing")


# Aligns idmap.ldb with the reference: the POSIX identifiers rsync copies must mean
# the same principals here.
def align_idmap(dry_run: bool) -> None:
    if dry_run:
        LOG.info("dry run: '%s sync' skipped", IDMAP_SYNC)
        return
    LOG.info("aligning idmap.ldb with the idmap reference before copying files")
    result = subprocess.run([IDMAP_SYNC, "sync"], check=False)
    if result.returncode != 0:
        raise PullError(f"'{IDMAP_SYNC} sync' exited with {result.returncode}: no file "
                        "copied, since their POSIX identifiers could mean other principals")


# Refuses a source with no policy: a reference that never read the holder would
# otherwise be mirrored here, deletions included.
def check_policies(host: str, port: int, domain: Domain) -> None:
    result = subprocess.run(transport.policies_command(host, port, domain.realm),
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"exit status {result.returncode}"
        raise PullError(f"cannot list {domain.realm}/Policies on {host}, ssh port {port}: "
                        f"{reason}")
    if transport.folders_listed(result.stdout) == 0:
        raise PullError(f"{host} holds no policy in {domain.realm}/Policies: refusing to "
                        "mirror what looks like an empty SYSVOL")


# One rsync pass from the given host into the local SYSVOL folder of the realm,
# over the sshd port of this module's option, else samba-idmap-sync's.
def pull(domain: Domain, host: str, idmap_port: int | None, dry_run: bool,
         full: bool) -> None:
    check_keys()
    port, origin = ssh_port.choose(domain.settings.ssh_port, idmap_port)
    align_idmap(dry_run)
    check_policies(host, port, domain)
    command = transport.rsync_command(host, port, domain.realm, domain.local_root,
                                      domain.settings, dry_run, full)
    LOG.info("rsync from %s::%s/%s/ over ssh port %d (%s)", host, RSYNC_MODULE,
             domain.realm, port, origin)
    result = subprocess.run(command, check=False)
    if result.returncode == 24:
        LOG.warning("some files vanished on %s during the transfer; "
                    "the next pass takes them into account", host)
    elif result.returncode != 0:
        raise PullError(f"rsync exited with {result.returncode}")
