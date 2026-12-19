"""Contract rules governing the write surface a manifest declares."""

from __future__ import annotations

from typing import Any

SMB_CONF = "/etc/samba/smb.conf"
SMB_CONF_OWNER = "samba-dc-role"
# The modules allowed to declare smb.conf by an exception to contract 3.1, which
# lists what each may write there.
SMB_CONF_EXCEPTIONS = frozenset({"samba-idmap-sync"})
CONFIG_ROOT = "/etc/hardensamba/"


# Confirms the module claims the configuration directory contract 3.3 gives it
# and no other, since a module writing under a second module's name is the
# collision rule 2.3 exists to prevent.
def check_config_dir(manifest: dict[str, Any]) -> list[str]:
    declared = manifest.get("writes", {}).get("config_dir")
    if not isinstance(declared, str):
        return []
    expected = f"{CONFIG_ROOT}{manifest.get('name', '')}/"
    if declared.rstrip("/") == expected.rstrip("/"):
        return []
    return [f"writes.config_dir is {declared!r}, expected {expected!r} (contract 3.3)"]


# Confirms the smb.conf fragment carries the module's own name, because
# samba-dc-role includes the whole of /etc/samba/conf.d and two modules cannot
# share a file there.
def check_smb_fragment(manifest: dict[str, Any]) -> list[str]:
    declared = manifest.get("writes", {}).get("smb_conf_fragment")
    if not isinstance(declared, str):
        return []
    expected = f"/etc/samba/conf.d/{manifest.get('name', '')}.conf"
    if declared == expected:
        return []
    return [
        f"writes.smb_conf_fragment is {declared!r}, expected {expected!r} (contract 3.2)"]


# Reports a single declared path that reaches into ground another module owns.
def _trespass(path: str, name: str) -> str | None:
    if path == SMB_CONF and name != SMB_CONF_OWNER and name not in SMB_CONF_EXCEPTIONS:
        return f"writes.paths declares {path!r}, owned by {SMB_CONF_OWNER} (contract 3.1)"
    own = f"{CONFIG_ROOT}{name}/"
    if path.startswith(CONFIG_ROOT) and not path.startswith(own):
        return f"writes.paths declares {path!r}, outside {own!r} (contract 3.3)"
    return None


# Confirms no free-form declared path reaches into another module's ground,
# which the schema cannot express because the entries are plain strings.
def check_declared_paths(manifest: dict[str, Any]) -> list[str]:
    name = manifest.get("name", "")
    declared = manifest.get("writes", {}).get("paths", [])
    if not isinstance(declared, list):
        return []
    found = (_trespass(path, name) for path in declared if isinstance(path, str))
    return [problem for problem in found if problem is not None]
