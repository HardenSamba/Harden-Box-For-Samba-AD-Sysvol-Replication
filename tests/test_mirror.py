"""The SMB mirror pass against an in-memory holder."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from fakes import GPO, REALM, FakeAcl, FakeSource, holder_tree
from samba_sysvol_pull import mirror_walk
from samba_sysvol_pull.constants import TMP_PREFIX
from samba_sysvol_pull.errors import PullError
from samba_sysvol_pull.mirror import Mirror
from samba_sysvol_pull.stats import Stats

POLICY = REALM + "\\Policies\\" + GPO


# One pass from the fake holder into tmp_path/example.lan.
def run(tmp_path: Path, source: FakeSource, acl: FakeAcl, dry_run: bool = False,
        full: bool = False) -> Stats:
    local = tmp_path / REALM
    local.mkdir(exist_ok=True)
    mirror = Mirror(source, acl, REALM, str(local), None, dry_run=dry_run, full=full)
    return mirror_walk.run(mirror)


# A path under the local realm folder.
def local(tmp_path: Path, *parts: str) -> Path:
    return tmp_path.joinpath(REALM, *parts)


# The temporary files left anywhere under a folder.
def leftovers(root: Path) -> list[str]:
    return [name for _, _, files in os.walk(root) for name in files
            if name.startswith(TMP_PREFIX)]


# A first pass copies the tree, the descriptors and the times, DfsrPrivate aside.
def test_first_pass_copies_tree_and_descriptors(tmp_path: Path) -> None:
    acl = FakeAcl()
    stats = run(tmp_path, FakeSource(holder_tree()), acl)
    gptini = local(tmp_path, "Policies", GPO, "GPT.INI")
    assert gptini.read_bytes() == b"[General]\r\nVersion=3\r\n"
    assert int(gptini.stat().st_mtime) == 1_700_000_000
    assert acl.get(str(gptini)).sddl == "D:GPTINI"
    assert acl.get(str(local(tmp_path))).sddl == "D:ROOT"
    assert acl.get(str(local(tmp_path, "Policies", GPO, "Machine"))).sddl == "D:MACH"
    assert not local(tmp_path, "DfsrPrivate").exists()
    assert (stats.copied, stats.dirs, stats.errors) == (3, 4, 0)
    assert leftovers(tmp_path) == []


# A second pass reads no file and writes no descriptor.
def test_second_pass_changes_nothing(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    sets, reads = acl.sets, source.reads
    stats = run(tmp_path, source, acl)
    assert (stats.copied, stats.dirs, stats.acls, stats.deleted, stats.errors) == (0, 0, 0, 0, 0)
    assert (acl.sets, source.reads) == (sets, reads)


# Content, descriptor and deletion changes on the holder are followed.
def test_changes_on_the_holder_are_followed(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.tree[POLICY + "\\GPT.INI"] = (b"[General]\r\nVersion=4\r\n", "D:GPTINI", 1_700_000_500)
    source.tree[REALM + "\\scripts\\logon.cmd"] = (b"@echo off\r\n", "D:LOGON2", 1_700_000_200)
    del source.tree[POLICY + "\\Machine\\Registry.pol"]
    del source.tree[POLICY + "\\Machine"]
    stats = run(tmp_path, source, acl)
    assert b"Version=4" in local(tmp_path, "Policies", GPO, "GPT.INI").read_bytes()
    assert acl.get(str(local(tmp_path, "scripts", "logon.cmd"))).sddl == "D:LOGON2"
    assert not local(tmp_path, "Policies", GPO, "Machine").exists()
    assert (stats.copied, stats.acls, stats.deleted, stats.errors) == (1, 1, 1, 0)


# Local entries the holder does not have go, excluded names and stray temporary
# files included: an interrupted pass leaves nothing behind for long.
def test_local_extras_deleted_but_excluded_names_kept(tmp_path: Path) -> None:
    local(tmp_path, "DfsrPrivate").mkdir(parents=True)
    local(tmp_path, "Policies", "{DEAD}").mkdir(parents=True)
    local(tmp_path, "stray.txt").write_text("x")
    local(tmp_path, TMP_PREFIX + "12345").write_text("x")
    run(tmp_path, FakeSource(holder_tree()), FakeAcl())
    assert local(tmp_path, "DfsrPrivate").is_dir()
    assert not local(tmp_path, "Policies", "{DEAD}").exists()
    assert not local(tmp_path, "stray.txt").exists()
    assert leftovers(tmp_path) == []


# A holder without a Policies folder is refused, and nothing local is touched.
def test_refuses_holder_without_policies(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.tree = {key: value for key, value in source.tree.items() if "Policies" not in key}
    with pytest.raises(PullError):
        run(tmp_path, source, acl)
    assert local(tmp_path, "Policies", GPO, "GPT.INI").exists()


# A holder whose Policies folder holds no policy is refused.
def test_refuses_empty_policies(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.tree = {key: value for key, value in source.tree.items()
                   if "\\Policies\\" not in key}
    with pytest.raises(PullError):
        run(tmp_path, source, acl)
    assert local(tmp_path, "Policies", GPO, "GPT.INI").exists()


# A folder that cannot be listed keeps all its local entries.
def test_listing_error_deletes_nothing_there(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.fail_list.add(POLICY)
    stats = run(tmp_path, source, acl)
    assert stats.errors == 1
    assert local(tmp_path, "Policies", GPO, "GPT.INI").exists()
    assert local(tmp_path, "Policies", GPO, "Machine", "Registry.pol").exists()


# A file whose descriptor cannot be read keeps its local copy, and leaves no
# temporary file.
def test_unreadable_descriptor_keeps_local_copy(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.tree[POLICY + "\\GPT.INI"] = (b"[General]\r\nVersion=9\r\n", "D:GPTINI", 1_700_009_999)
    source.fail_sd.add(POLICY + "\\GPT.INI")
    stats = run(tmp_path, source, acl)
    assert stats.errors == 1
    assert b"Version=3" in local(tmp_path, "Policies", GPO, "GPT.INI").read_bytes()
    assert leftovers(tmp_path) == []


# A dry run counts what it would do and writes nothing.
def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    acl = FakeAcl()
    stats = run(tmp_path, FakeSource(holder_tree()), acl, dry_run=True)
    assert os.listdir(local(tmp_path)) == []
    assert acl.sets == 0
    assert (stats.copied, stats.dirs) == (3, 4)


# --full fetches every file again and rewrites every descriptor.
def test_full_rewrites_every_acl(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    sets = acl.sets
    stats = run(tmp_path, source, acl, full=True)
    assert stats.copied == 3
    assert acl.sets > sets


# A file that becomes a folder on the holder, and back, follows.
def test_file_replaced_by_folder_and_back(tmp_path: Path) -> None:
    source, acl = FakeSource(holder_tree()), FakeAcl()
    run(tmp_path, source, acl)
    source.tree[REALM + "\\scripts\\logon.cmd"] = ("dir", "D:NOWDIR", 0)
    run(tmp_path, source, acl)
    assert local(tmp_path, "scripts", "logon.cmd").is_dir()
    source.tree[REALM + "\\scripts\\logon.cmd"] = (b"again", "D:AGAIN", 1_700_001_000)
    stats = run(tmp_path, source, acl)
    assert local(tmp_path, "scripts", "logon.cmd").is_file()
    assert stats.errors == 0
