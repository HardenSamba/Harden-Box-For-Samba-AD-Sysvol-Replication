"""The module's own configuration file."""

from __future__ import annotations

from pathlib import Path

import pytest

from samba_sysvol_pull import settings
from samba_sysvol_pull.constants import CONFIG_FILE, DEFAULT_EXCLUDES
from samba_sysvol_pull.errors import PullError

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "conf" / "samba-sysvol-pull.conf"


# Reads the given text as the configuration file.
def read(tmp_path: Path, text: str) -> settings.Settings:
    path = tmp_path / "samba-sysvol-pull.conf"
    path.write_text(text, encoding="utf-8")
    return settings.read(path)


# The file the package ships sets every option to its default, and so reads as an
# empty one, without a problem.
def test_shipped_file(tmp_path: Path) -> None:
    assert settings.read(SHIPPED) == settings.Settings() == read(tmp_path, "")
    assert settings.Settings().excludes == DEFAULT_EXCLUDES
    names = [line.partition("=")[0].strip() for line in SHIPPED.read_text().splitlines()
             if line and not line.startswith("#")]
    assert tuple(names) == settings.OPTIONS


# The package and install.sh put the file where the code reads it.
def test_installed_where_it_is_read() -> None:
    line = f"conf/{SHIPPED.name} {str(Path(CONFIG_FILE).parent).lstrip('/')}/\n"
    assert line in (ROOT / "debian" / "samba-sysvol-pull.install").read_text()
    assert SHIPPED.name in (ROOT / "install.sh").read_text()


# Names and the method are read in any case and spacing, exclusions split on commas
# and spaces, and an empty value is the default.
def test_values(tmp_path: Path) -> None:
    found = read(tmp_path, "# comment\n  ; other\nMethod = SMB\nSSH   Port=2222\n"
                           "exclude = DfsrPrivate, *.bak old\n")
    assert found == settings.Settings("smb", 2222, ("DfsrPrivate", "*.bak", "old"))
    assert read(tmp_path, "method =\nssh port =\nexclude =\n") == settings.Settings()
    assert read(tmp_path, "exclude = ,\n").excludes == DEFAULT_EXCLUDES


# A method that does not exist, such as "rsync", falls back to auto.
def test_unknown_method(tmp_path: Path) -> None:
    found = read(tmp_path, "method = rsync\n")
    assert found.method == "auto"
    assert found.problems == ("method = 'rsync' is not one of auto, smb; auto is used",)


# A port of our own that is no port number is reported and left out.
def test_wrong_ssh_port(tmp_path: Path) -> None:
    for text in ("ssh", "0", "65536", "\u00b2", "-1", "22 # sshd", "9" * 5000):
        wrong = read(tmp_path, f"ssh port = {text}\n")
        assert wrong.ssh_port is None
        assert wrong.problems == (f"ssh port = {text!r} is not a port number; "
                                  "samba-idmap-sync's port is used",)
    assert read(tmp_path, "ssh port = 65535\n").ssh_port == 65535


# A line that is no option, an unknown option, the names smb.conf used included, and
# an option set twice are reported with their line number; the last value is used.
def test_file_problems(tmp_path: Path) -> None:
    found = read(tmp_path, "[global]\nsysvol pull:method = smb\nssh port = 22\n"
                           "ssh port = 2222\n= smb\n")
    assert (found.method, found.ssh_port) == ("auto", 2222)
    assert found.problems == (
        "line 1: '[global]' is not 'option = value'; it is ignored",
        "line 2: 'sysvol pull:method' is not an option; it is ignored",
        "line 4: ssh port is set again; this value is used",
        "line 5: '= smb' is not 'option = value'; it is ignored")


# Without the package's file the defaults are used, and it says so. A file that is
# named and missing, or that cannot be read, stops the pass: it can hold an exclude
# list.
def test_missing_or_unreadable(tmp_path: Path) -> None:
    usual = tmp_path / "usual.conf"
    assert settings.read(usual=usual) == settings.Settings(
        problems=(f"{usual} does not exist; the defaults are used",))
    usual.write_text("method = smb\n", encoding="utf-8")
    assert settings.read(usual=usual) == settings.Settings("smb")
    for named in (tmp_path / "none.conf", tmp_path):
        with pytest.raises(PullError, match=f"^cannot read {named}: "):
            settings.read(named, usual)
    link = tmp_path / "link.conf"
    link.symlink_to(tmp_path / "none.conf")
    for unreadable in (tmp_path, link):
        with pytest.raises(PullError, match=f"^cannot read {unreadable}: "):
            settings.read(usual=unreadable)


# A byte that is not UTF-8 spoils only its own line, and a byte order mark is left
# out; in an exclude list it stops the pass, since the name would match nothing, and
# so does a file in UTF-16, of which no line would be known.
def test_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "latin1.conf"
    path.write_bytes(b"\xef\xbb\xbfmethod = smb\n# r\xe9glages\nssh port = \xff\n")
    found = settings.read(path)
    assert (found.method, found.ssh_port, len(found.problems)) == ("smb", None, 1)
    path.write_bytes("exclude = Fran\u00e7ais\n".encode("latin-1"))
    with pytest.raises(PullError, match="is not UTF-8"):
        settings.read(path)
    for encoding in ("utf-16", "utf-16-le", "utf-16-be"):
        path.write_text("exclude = local\n", encoding=encoding)
        with pytest.raises(PullError, match="not UTF-8 text"):
            settings.read(path)
    path.write_text("exclude = Fran\u00e7ais\n", encoding="utf-8")
    assert settings.read(path).excludes == ("Fran\u00e7ais",)
