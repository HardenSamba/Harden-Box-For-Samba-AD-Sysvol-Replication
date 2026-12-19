"""The forced command of the SSH account: the connection joined to the serve socket."""

from __future__ import annotations

import contextlib
import os
import signal
import socket
import sys

from .constants import EXIT_FAIL, EXIT_OK, NAME


# Copies standard input to the socket until it ends, then half-closes the socket.
def upstream(sock: socket.socket) -> None:
    with contextlib.suppress(OSError):
        for data in iter(lambda: os.read(0, 65536), b""):
            sock.sendall(data)
    with contextlib.suppress(OSError):
        sock.shutdown(socket.SHUT_WR)


# Copies the socket to standard output until the server closes it.
def downstream(sock: socket.socket) -> None:
    for data in iter(lambda: sock.recv(65536), b""):
        view = memoryview(data)
        while view:
            view = view[os.write(1, view):]


# Stops the child that copies standard input, which may still wait on the client.
def finish(child: int) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.kill(child, signal.SIGTERM)
    os.waitpid(child, 0)


# Joins standard input and output to the serve socket: a child process copies one
# way and this one the other, so that neither direction waits on the other.
def relay(path: str) -> int:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(path)
    except OSError as failure:
        print(f"{NAME} relay: cannot reach {path}: {failure}", file=sys.stderr)
        return EXIT_FAIL
    child = os.fork()
    if child == 0:
        upstream(sock)
        os._exit(EXIT_OK)
    try:
        downstream(sock)
    except OSError:
        return EXIT_FAIL
    finally:
        finish(child)
    return EXIT_OK
