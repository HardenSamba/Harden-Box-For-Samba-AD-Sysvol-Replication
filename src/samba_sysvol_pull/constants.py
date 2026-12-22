"""Names, paths and defaults shared by every part of samba-sysvol-pull."""

NAME = "samba-sysvol-pull"
CONFIG_DIR = "/etc/hardensamba/samba-sysvol-pull"
CONFIG_FILE = CONFIG_DIR + "/samba-sysvol-pull.conf"
SSH_USER = "samba-sysvol-pull"
SERVE_SOCKET = "/run/samba-sysvol-pull/serve.sock"
LOCK_FILE = "/run/lock/samba-sysvol-pull.lock"
RSYNC = "/usr/bin/rsync"
SSH = "/usr/bin/ssh"
SSHD = "/usr/sbin/sshd"
DEFAULT_PORT = 22
IDMAP_SYNC = "/usr/sbin/samba-idmap-sync"
RSYNC_MODULE = "sysvol"
SYSVOL_SERVICE = "sysvol"
TMP_PREFIX = ".samba-sysvol-pull."
DEFAULT_EXCLUDES = ("DfsrPrivate", "NtFrs_PreExisting___See_EventLog")
EXIT_OK = 0
EXIT_FAIL = 2
