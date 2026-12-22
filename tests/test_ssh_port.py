"""The sshd port of the rsync method: ours, else samba-idmap-sync's."""

from __future__ import annotations

from pathlib import Path

import pytest

from samba_sysvol_pull import ssh_port


# A fake sshd made of the given shell body.
def fake_sshd(tmp_path: Path, body: str) -> str:
    tool = tmp_path / "sshd"
    tool.write_text("#!/bin/sh\n" + body)
    tool.chmod(0o755)
    return str(tool)


# Our own option wins, even over samba-idmap-sync's port.
def test_own_option_first() -> None:
    assert ssh_port.choose(2222, 2200) == (2222, "samba-sysvol-pull's ssh port")
    assert ssh_port.choose(2222, None) == (2222, "samba-sysvol-pull's ssh port")


# Without it, samba-idmap-sync's port is used: both modules reach the same sshd.
def test_idmap_sync_port_next(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssh_port, "local_port", lambda: pytest.fail("sshd -T was run"))
    assert ssh_port.choose(None, 2200) == (2200, "samba-idmap-sync's ssh port")


# With neither, the local sshd's port, as samba-idmap-sync does, else 22.
def test_local_sshd_last(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssh_port, "local_port", lambda: 2022)
    assert ssh_port.choose(None, None) == (2022, "the port the local sshd listens on")
    monkeypatch.setattr(ssh_port, "local_port", lambda: None)
    assert ssh_port.choose(None, None) == (22, "sshd -T could not be read")


# sshd -T is read for its first port, its exit status aside.
def test_local_port_reads_sshd(tmp_path: Path) -> None:
    tool = fake_sshd(tmp_path, '[ "$1" = -T ] || exit 9\n'
                     'printf "port 2022\\nport 2023\\naddressfamily any\\n"\n')
    assert ssh_port.local_port(tool) == 2022
    tool = fake_sshd(tmp_path, 'echo "listenaddress [::]:22"\necho "port 2024"\nexit 1\n')
    assert ssh_port.local_port(tool) == 2024


# An sshd that is missing, fails, or prints no port number gives None.
def test_local_port_unreadable(tmp_path: Path) -> None:
    assert ssh_port.local_port(str(tmp_path / "missing")) is None
    tool = fake_sshd(tmp_path, 'echo "sshd: no hostkeys available -- exiting." >&2\nexit 1\n')
    assert ssh_port.local_port(tool) is None
    tool = fake_sshd(tmp_path, 'printf "port\\nport ssh\\nport -1\\n"\n')
    assert ssh_port.local_port(tool) is None
