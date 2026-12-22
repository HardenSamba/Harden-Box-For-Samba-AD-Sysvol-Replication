"""Command line entry point."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from . import commands, relay
from .constants import CONFIG_FILE, EXIT_FAIL, NAME, SERVE_SOCKET
from .errors import PullError

LOG = logging.getLogger(NAME)


# The files run and role read: this module's configuration, and Samba's smb.conf.
# --config is an option of its own, so that argparse never takes it for --configfile.
def add_files(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", type=Path,
                        help=f"the module's configuration file (default: {CONFIG_FILE})")
    parser.add_argument("-s", "--configfile", metavar="SMB_CONF",
                        help="the smb.conf Samba itself runs with; no setting of the "
                        "module is read there (default: Samba's)")


# The arguments of the run command.
def add_run(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    run = subparsers.add_parser("run", help="run one pass now (what the timer starts)")
    add_files(run)
    run.add_argument("-n", "--dry-run", action="store_true",
                     help="print what would change and change nothing")
    run.add_argument("--full", action="store_true",
                     help="compare every file by content and rewrite every ACL")


# The parser of every command.
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=NAME, description="Copy SYSVOL to this Samba controller, with its permissions.")
    parser.add_argument("-v", "--verbose", action="store_true", help="print debug messages")
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_run(subparsers)
    role = subparsers.add_parser("role", help="print the PDC emulator holder, the idmap "
                                 "reference and where this controller reads SYSVOL")
    add_files(role)
    relay_parser = subparsers.add_parser("relay", help="forced command of the SSH account")
    relay_parser.add_argument("--socket", default=SERVE_SOCKET, help=argparse.SUPPRESS)
    return parser


# Runs run or role as root; a failure becomes one journal line and exit status 2.
def dispatch(args: argparse.Namespace) -> int:
    if os.geteuid() != 0:
        LOG.error("%s %s must run as root", NAME, args.command)
        return EXIT_FAIL
    try:
        if args.command == "run":
            return commands.run(args.config, args.configfile, args.dry_run, args.full)
        return commands.role(args.config, args.configfile)
    except PullError as failure:
        LOG.error("%s", failure)
    except KeyboardInterrupt:
        LOG.error("interrupted")
    return EXIT_FAIL


# Parses the arguments and runs the command; relay runs unprivileged, without logging.
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "relay":
        return relay.relay(str(args.socket))
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(levelname)s: %(message)s", stream=sys.stderr)
    return dispatch(args)
