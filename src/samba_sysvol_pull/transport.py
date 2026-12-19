"""The ssh and rsync command lines of the rsync method."""

from __future__ import annotations

from .constants import CONFIG_DIR, RSYNC, RSYNC_MODULE, SSH, SSH_USER, TMP_PREFIX
from .settings import Settings


# ssh as rsync's remote shell: this module's key and known_hosts only, ed25519 only.
def ssh_command(port: int) -> list[str]:
    return [SSH, "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "HostKeyAlgorithms=ssh-ed25519",
            "-o", f"UserKnownHostsFile={CONFIG_DIR}/known_hosts",
            "-o", "GlobalKnownHostsFile=/dev/null", "-o", "IdentitiesOnly=yes",
            "-o", f"IdentityFile={CONFIG_DIR}/id_ed25519", "-o", "ConnectTimeout=15",
            "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4",
            "-p", str(port), "-l", SSH_USER]


# The rsync pass: content, xattrs (security.NTACL), POSIX ACLs and numeric owners,
# from the source's read-only daemon module, reached over SSH.
def rsync_command(host: str, realm: str, local_root: str, settings: Settings,
                  dry_run: bool, full: bool) -> list[str]:
    command = [RSYNC, "--archive", "--xattrs", "--acls", "--numeric-ids",
               "--delete-after", "--delay-updates", "--timeout=600", "--itemize-changes",
               "--rsh=" + " ".join(ssh_command(settings.ssh_port))]
    command += ["--checksum"] if full else []
    command += ["--dry-run"] if dry_run else []
    command += [f"--exclude={pattern}" for pattern in settings.excludes]
    command.append(f"--exclude={TMP_PREFIX}*")
    return command + [f"{host}::{RSYNC_MODULE}/{realm}/", local_root.rstrip("/") + "/"]


# The listing of the source's Policies folder, read before anything changes here.
def policies_command(host: str, realm: str, settings: Settings) -> list[str]:
    return [RSYNC, "--list-only", "--timeout=60",
            "--rsh=" + " ".join(ssh_command(settings.ssh_port)),
            f"{host}::{RSYNC_MODULE}/{realm}/Policies/"]


# The number of folders an `rsync --list-only` listing shows, "." aside.
def folders_listed(listing: str) -> int:
    rows = (line.split(None, 4) for line in listing.splitlines())
    return sum(1 for row in rows if len(row) == 5 and row[0].startswith("d") and row[4] != ".")
