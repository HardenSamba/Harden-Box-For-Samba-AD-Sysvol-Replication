"""Contract 3.1 to 3.3: a module may only declare its own ground."""

from __future__ import annotations

from modulekit import writes

MINIMAL = {
    "name": "samba-example",
    "summary": "A module used by the test suite.",
    "version": "1.0.0",
    "language": {"primary": "python"},
    "installs_on": ["domain-controller"],
    "requires": {"samba_ad_domain": True},
}


# The configuration directory contract 3.3 gives the module is accepted, with
# or without the trailing slash the schema leaves optional.
def test_config_dir_named_after_the_module_is_accepted() -> None:
    for declared in ("/etc/hardensamba/samba-example/", "/etc/hardensamba/samba-example"):
        assert writes.check_config_dir(dict(MINIMAL, writes={"config_dir": declared})) == []


# A directory named after anything but the module is refused, and the message
# names the value that would have been right.
def test_config_dir_under_another_name_is_refused() -> None:
    bad = dict(MINIMAL, writes={"config_dir": "/etc/hardensamba/example/"})
    problems = writes.check_config_dir(bad)
    assert len(problems) == 1
    assert "/etc/hardensamba/samba-example/" in problems[0]
    assert "3.3" in problems[0]


# The smb.conf fragment must carry the module's own name, because samba-dc-role
# includes the whole directory and two modules cannot share a file in it.
def test_smb_fragment_must_be_named_after_the_module() -> None:
    good = dict(MINIMAL, writes={"smb_conf_fragment": "/etc/samba/conf.d/samba-example.conf"})
    bad = dict(MINIMAL, writes={"smb_conf_fragment": "/etc/samba/conf.d/example.conf"})
    assert writes.check_smb_fragment(good) == []
    assert len(writes.check_smb_fragment(bad)) == 1


# A free-form path reaching into another module's configuration directory is
# refused; the module's own directory and unrelated paths are not.
def test_a_path_under_another_modules_directory_is_refused() -> None:
    bad = dict(MINIMAL, writes={"paths": ["/etc/hardensamba/samba-other/thing.conf"]})
    good = dict(MINIMAL, writes={
        "paths": ["/etc/hardensamba/samba-example/thing.conf", "/var/lib/samba-example"]})
    assert len(writes.check_declared_paths(bad)) == 1
    assert writes.check_declared_paths(good) == []


# Only samba-dc-role may declare smb.conf, which is contract 3.1 stated as code.
def test_only_the_owner_may_declare_smb_conf() -> None:
    intruder = dict(MINIMAL, writes={"paths": ["/etc/samba/smb.conf"]})
    owner = dict(MINIMAL, name="samba-dc-role", writes={"paths": ["/etc/samba/smb.conf"]})
    assert len(writes.check_declared_paths(intruder)) == 1
    assert writes.check_declared_paths(owner) == []


# A module listed as an exception to contract 3.1 may declare smb.conf; the list
# names samba-idmap-sync and no other module.
def test_an_exception_may_declare_smb_conf() -> None:
    listed = dict(MINIMAL, name="samba-idmap-sync", writes={"paths": ["/etc/samba/smb.conf"]})
    assert writes.check_declared_paths(listed) == []
    assert writes.SMB_CONF_EXCEPTIONS == frozenset({"samba-idmap-sync"})
