"""The holder's sysvol share, read over SMB with this controller's machine account."""

from __future__ import annotations

from typing import Any

from .constants import SYSVOL_SERVICE
from .entry import Entry
from .errors import PullError


# The machine account's credentials, with Kerberos and SMB signing required.
def machine_credentials(lp: Any) -> Any:
    from samba.credentials import MUST_USE_KERBEROS, SMB_SIGNING_REQUIRED, Credentials

    creds = Credentials()
    creds.guess(lp)
    creds.set_machine_account(lp)
    creds.set_kerberos_state(MUST_USE_KERBEROS)
    creds.set_smb_signing(SMB_SIGNING_REQUIRED)
    return creds


# The sysvol share of one host: folder listings, file content, and the owner, group
# and DACL of each entry. The SACL would need SeSecurityPrivilege on the holder.
class SmbSource:
    # Connects to \\host\sysvol with the machine account.
    def __init__(self, lp: Any, host: str) -> None:
        from samba.dcerpc import security
        from samba.samba3 import libsmb_samba_internal as libsmb
        from samba.samba3 import param as s3param

        s3_lp = s3param.get_context()
        s3_lp.load(lp.configfile)
        try:
            self.conn = libsmb.Conn(host, SYSVOL_SERVICE, lp=s3_lp, creds=machine_credentials(lp))
        except Exception as failure:
            raise PullError(f"cannot open \\\\{host}\\{SYSVOL_SERVICE} over SMB: "
                            f"{failure}") from failure
        self.directory = int(libsmb.FILE_ATTRIBUTE_DIRECTORY)
        self.reparse = int(libsmb.FILE_ATTRIBUTE_REPARSE_POINT)
        self.attribs = int(libsmb.FILE_ATTRIBUTE_DIRECTORY | libsmb.FILE_ATTRIBUTE_SYSTEM
                           | libsmb.FILE_ATTRIBUTE_HIDDEN | libsmb.FILE_ATTRIBUTE_ARCHIVE)
        self.sinfo = int(security.SECINFO_OWNER | security.SECINFO_GROUP
                         | security.SECINFO_DACL)

    # The entries of one folder, "." and ".." aside.
    def entries(self, path: str) -> list[Entry]:
        return [Entry(str(item["name"]), bool(int(item["attrib"]) & self.directory),
                      bool(int(item["attrib"]) & self.reparse), int(item.get("size") or 0),
                      int(item.get("mtime") or 0))
                for item in self.conn.list(path, attribs=self.attribs)
                if str(item["name"]) not in (".", "..")]

    # The content of one file.
    def read(self, path: str) -> bytes:
        return bytes(self.conn.loadfile(path))

    # The security descriptor of one entry.
    def sd(self, path: str) -> Any:
        return self.conn.get_acl(path, sinfo=self.sinfo)
