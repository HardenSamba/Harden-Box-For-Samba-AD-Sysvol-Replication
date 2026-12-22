"""This module's settings, and Samba's smb.conf and directory, opened as the system."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from . import settings
from .constants import SYSVOL_SERVICE
from .errors import PullError


# Loads smb.conf, the given file or Samba's, and refuses a host that is no AD DC.
def load_lp(configfile: str | None) -> Any:
    from samba.param import LoadParm

    lp = LoadParm()
    if configfile:
        lp.load(configfile)
    else:
        lp.load_default()
    if lp.server_role() != "ROLE_ACTIVE_DIRECTORY_DC":
        raise PullError("this host is not a Samba Active Directory domain controller")
    return lp


# This controller as a pass needs it: this module's settings, from its own file;
# smb.conf, for what belongs to Samba (design 7); the directory opened as the system,
# the realm, its local SYSVOL folder and the domain SID.
class Domain:
    # Reads the settings, then opens smb.conf and the directory, in the process that
    # uses them.
    def __init__(self, config: Path | None = None, configfile: str | None = None) -> None:
        from samba.auth import system_session
        from samba.samdb import SamDB

        self.settings = settings.read(config)
        self.lp = load_lp(configfile)
        sysvol = self.lp.get("path", SYSVOL_SERVICE)
        if not sysvol:
            raise PullError(f"no [{SYSVOL_SERVICE}] share with a path in {self.lp.configfile}")
        self.samdb = SamDB(url=self.lp.samdb_url(), session_info=system_session(), lp=self.lp)
        self.realm = str(self.lp.get("realm")).lower()
        self.local_root = os.path.join(os.path.normpath(str(sysvol)), self.realm)
        self.domain_sid = str(self.samdb.get_domain_sid())
