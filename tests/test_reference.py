"""The idmap reference, read from samba-idmap-sync role."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from samba_sysvol_pull import reference
from samba_sysvol_pull.errors import PullError
from samba_sysvol_pull.reference import Reference


# The JSON line of `samba-idmap-sync role` (Observation.as_dict): ssh_port is always
# a number in 0.3, and null in later versions when it is not set.
def role_line(holder: str, holds: bool, source: str, pdc_holder: str, windows: bool,
              ssh_port: object = 22) -> str:
    return json.dumps({
        "holds": holds, "holder": holder, "version": 7, "originator": None,
        "self_host": "dc2.example.lan", "identity": "S-1-5-21-1-2-3/guid",
        "settings": {"interval_minutes": 30, "role_check_seconds": 30, "ssh_port": ssh_port,
                     "problems": [], "reference": "dc3.example.lan", "priority": "pdc"},
        "source": source, "pdc_holder": pdc_holder, "pdc_windows": windows},
        sort_keys=True) + "\n"


# A fake samba-idmap-sync made of the given shell body.
def fake_tool(tmp_path: Path, body: str) -> str:
    tool = tmp_path / "samba-idmap-sync"
    tool.write_text("#!/bin/sh\n" + body)
    tool.chmod(0o755)
    return str(tool)


# A named reference is read, its name in lower case.
def test_named_reference() -> None:
    line = role_line("DC3.Example.LAN", False, "setting", "win1.example.lan", True)
    assert reference.parse(line) == Reference("dc3.example.lan", False, "setting", 22)


# samba-idmap-sync's ssh port: the number of 0.3, the number or null of later
# versions; anything that is no port number counts as not set.
def test_ssh_port() -> None:
    for given, expected in ((2200, 2200), (None, None), (0, None), (70000, None),
                            ("2200", None), (True, None), (22.5, None)):
        line = role_line("dc1.example.lan", False, "pdc", "dc1.example.lan", False, given)
        assert reference.parse(line).ssh_port == expected
    bare = json.loads(role_line("dc1.example.lan", False, "pdc", "dc1.example.lan", False))
    malformed: tuple[object, ...] = (None, [], "x")
    for settings in malformed:
        bare["settings"] = settings
        assert reference.parse(json.dumps(bare)).ssh_port is None
    del bare["settings"]
    assert reference.parse(json.dumps(bare)).ssh_port is None


# A version before 0.3, whose line has no source, is refused.
def test_before_0_3_is_refused() -> None:
    old = json.loads(role_line("dc1.example.lan", False, "pdc", "", False))
    for key in ("source", "pdc_holder", "pdc_windows"):
        del old[key]
    with pytest.raises(PullError, match="0.3 or later"):
        reference.parse(json.dumps(old))


# Anything but a complete JSON object is refused.
def test_garbage_is_refused() -> None:
    for text in ("", "not json", "[1, 2]", '{"source": "pdc"}'):
        with pytest.raises(PullError):
            reference.parse(text)


# The line of the installed samba-idmap-sync, when there is one, is understood.
def test_matches_the_installed_samba_idmap_sync() -> None:
    observation = pytest.importorskip("samba_idmap_sync.observation")
    idmap_settings = pytest.importorskip("samba_idmap_sync.settings")
    seen = observation.Observation(
        False, "dc3.example.lan", 1 << 48, None, "dc2.example.lan", "S-1-5-21-1-2-3/guid",
        idmap_settings.Settings(reference="dc3.example.lan", priority="reference"),
        "setting", "dc1.example.lan", False)
    line = json.dumps(seen.as_dict(), sort_keys=True)
    assert reference.parse(line) == Reference("dc3.example.lan", False, "setting",
                                              seen.settings.ssh_port)


# read runs the role command and parses its line.
def test_read_runs_role(tmp_path: Path) -> None:
    line = role_line("dc1.example.lan", False, "pdc", "dc1.example.lan", False)
    tool = fake_tool(tmp_path, f'[ "$1" = role ] || exit 9\ncat <<"EOF"\n{line}EOF\n')
    assert reference.read(tool) == (Reference("dc1.example.lan", False, "pdc", 22), None)


# A failed role reading gives its own reason.
def test_failed_role_gives_its_reason(tmp_path: Path) -> None:
    tool = fake_tool(tmp_path, 'echo "samba-idmap-sync: the PDC emulator holder win1 is a '
                     'Windows controller" >&2\nexit 2\n')
    found, why = reference.read(tool)
    assert found is None
    assert why is not None and "is a Windows controller" in why


# A missing samba-idmap-sync is a reason, not a failure.
def test_missing_tool() -> None:
    found, why = reference.read("/nonexistent/samba-idmap-sync")
    assert found is None
    assert why is not None and "not installed" in why
