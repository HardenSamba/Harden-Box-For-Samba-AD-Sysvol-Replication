"""The run and role commands: a former exclude list is never lost unseen."""

from __future__ import annotations

import contextlib
import logging
from types import SimpleNamespace

import pytest

from samba_sysvol_pull import commands
from samba_sysvol_pull.errors import PullError
from samba_sysvol_pull.holder import Holder
from samba_sysvol_pull.settings import Settings

FORMER = {"sysvol pull:exclude": "DfsrPrivate, local"}


# Replaces the lock, the directory and the pulls: a controller with the given
# settings and smb.conf options, that holds the PDC emulator role or not. Returns the
# list the pulls that ran are added to.
def controller(monkeypatch: pytest.MonkeyPatch, settings: Settings, options: dict[str, str],
               is_self: bool = False) -> list[str]:
    pulled: list[str] = []
    domain = SimpleNamespace(settings=settings, lp=options, samdb=None, local_root="/sysvol")
    holder = Holder(is_self, "dc1.example.lan", "Samba-4.22", "samba")
    monkeypatch.setattr(commands, "Lock", contextlib.nullcontext)
    monkeypatch.setattr(commands, "Domain", lambda config, configfile: domain)
    monkeypatch.setattr(commands, "find", lambda samdb: holder)
    monkeypatch.setattr(commands.reference, "read", lambda: (None, "not installed"))
    monkeypatch.setattr(commands.smb_pull, "pull", lambda *args: pulled.append("smb"))
    return pulled


# A pass that would delete what the former list kept is refused before it starts; a
# dry run and role only say so.
def test_former_excludes_refused(monkeypatch: pytest.MonkeyPatch,
                                 caplog: pytest.LogCaptureFixture) -> None:
    pulled = controller(monkeypatch, Settings(), FORMER)
    with pytest.raises(PullError, match="lacks local: a pass could delete"):
        commands.run(None, None, dry_run=False, full=False)
    assert pulled == []
    for command in (lambda: commands.run(None, None, dry_run=True, full=False),
                    lambda: commands.role(None, None)):
        caplog.clear()
        assert command() == 0
        assert [record.levelno for record in caplog.records
                if "lacks local" in record.getMessage()] == [logging.WARNING]
    assert pulled == ["smb"]


# A pass runs once the configuration file has the names, or smb.conf has no list, and
# the holder, which copies nothing, never fails.
def test_former_excludes_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = Settings(excludes=("DfsrPrivate", "local"))
    assert controller(monkeypatch, kept, FORMER) == []
    assert commands.run(None, None, dry_run=False, full=False) == 0
    pulled = controller(monkeypatch, Settings(), {"sysvol pull:method": "smb"})
    assert (commands.run(None, None, dry_run=False, full=False), pulled) == (0, ["smb"])
    pulled = controller(monkeypatch, Settings(), FORMER, is_self=True)
    assert (commands.run(None, None, dry_run=False, full=False), pulled) == (0, [])
