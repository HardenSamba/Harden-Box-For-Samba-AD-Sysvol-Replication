"""The format of the configuration file: one "option = value" per line."""

from __future__ import annotations

from pathlib import Path

from .errors import PullError


# An option's name as written in the file, in lower case with single spaces.
def normal(name: str) -> str:
    return " ".join(name.split()).lower()


# Why a line is ignored: it is not "option = value", or names no known option; None
# when it is read.
def refused(line: str, name: str, equals: str, known: tuple[str, ...]) -> str | None:
    if not equals or not name:
        return f"{line!r} is not 'option = value'; it is ignored"
    if name not in known:
        return f"{name!r} is not an option; it is ignored"
    return None


# The options a text sets, an empty value counting as absent, and what is wrong
# with its lines. A line that starts with # or ; is a comment. A line that is not
# an option, an unknown option, or an option set twice is reported with its number;
# the last value set is used.
def parse(text: str, known: tuple[str, ...]) -> tuple[dict[str, str], list[str]]:
    found: dict[str, str] = {}
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped[0] in "#;":
            continue
        written, equals, value = stripped.partition("=")
        name = normal(written)
        wrong = refused(stripped, name, equals, known)
        if wrong is not None:
            problems.append(f"line {number}: {wrong}")
            continue
        if name in found:
            problems.append(f"line {number}: {name} is set again; this value is used")
        found[name] = value.strip()
    return {name: value for name, value in found.items() if value}, problems


# The options of a file and what is wrong with it. A file that cannot be read is
# refused: it can hold an exclude list, without which a pass deletes what that list
# keeps. So is one with a NUL, which Windows tools write in UTF-16: no line of it
# would be known. A byte that is not UTF-8 is read as U+FFFD, and a byte order mark
# is left out.
def read(path: Path, known: tuple[str, ...]) -> tuple[dict[str, str], list[str]]:
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as failure:
        raise PullError(f"cannot read {path}: {failure.strerror}") from failure
    if "\0" in text:
        raise PullError(f"cannot read {path}: it is not UTF-8 text; save it in UTF-8")
    return parse(text, known)
