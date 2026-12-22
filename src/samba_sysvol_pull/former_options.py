"""The options version 0.1 read in smb.conf: none is used, but none is lost unseen."""

from __future__ import annotations

from typing import Any

from .settings import EXCLUDE, OPTIONS, split


# The options set in a loaded smb.conf, written as the configuration file takes them.
def lines(lp: Any) -> list[str]:
    found = ((name, lp.get("sysvol pull:" + name)) for name in OPTIONS)
    return [f"{name} = {value}" for name, value in found if value]


# The names of the former exclude list that the current one lacks: a pass would now
# delete the entries they kept.
def lost(lp: Any, excludes: tuple[str, ...]) -> list[str]:
    former = split(lp.get("sysvol pull:" + EXCLUDE) or "")
    return [name for name in former if name not in excludes]


# Prints the options set, one per line, for postinst and install.sh. Samba's own
# reader is used, as 0.1 did: it follows the files smb.conf includes.
def main() -> None:
    from samba.param import LoadParm

    lp = LoadParm()
    lp.load_default()
    for line in lines(lp):
        print(line)


if __name__ == "__main__":
    main()
