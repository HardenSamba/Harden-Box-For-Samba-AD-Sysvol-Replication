"""Stored NT descriptors, read and written through Samba's VFS layer."""

from __future__ import annotations

from typing import Any

from .constants import SYSVOL_SERVICE
from .domain import Domain


# The local side of the SMB method: reads the descriptor stored in security.NTACL
# and writes one as `samba-tool ntacl sysvolreset` does, so that the POSIX side
# follows this controller's idmap.ldb.
class LocalAcl:
    # The samba_dsdb passdb, whatever smb.conf says, and the system session.
    def __init__(self, domain: Domain) -> None:
        from samba.auth_util import system_session_unix
        from samba.samba3 import param as s3param
        from samba.samba3 import passdb

        s3conf = s3param.get_context()
        s3conf.load(domain.lp.configfile)
        s3conf.set("passdb backend", f"samba_dsdb:{domain.samdb.url}")
        self.lp = domain.lp
        self.passdb = passdb.PDB(s3conf.get("passdb backend"))
        self.session = system_session_unix()
        self.use_ntvfs = "smb" in domain.lp.get("server services")
        self.domain_sid = domain.domain_sid

    # The descriptor stored on a path, or None when it has none.
    def get(self, path: str) -> Any:
        from samba.ntacls import getntacl

        try:
            return getntacl(self.lp, path, self.session, direct_db_access=True)
        except Exception:
            return None

    # Writes a descriptor on a path; an owner that cannot be mapped is left as it is.
    def set(self, path: str, sd: Any) -> None:
        from samba.ntacls import setntacl

        setntacl(self.lp, path, sd, self.domain_sid, self.session, use_ntvfs=self.use_ntvfs,
                 skip_invalid_chown=True, passdb=self.passdb, service=SYSVOL_SERVICE)
