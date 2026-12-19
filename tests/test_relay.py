"""The relay: standard input and output joined to a unix socket, both ways at once."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")


# Runs `samba-sysvol-pull relay` on the given socket with the given input.
def relay(path: str, payload: bytes) -> subprocess.CompletedProcess[bytes]:
    env = dict(os.environ, PYTHONPATH=SRC)
    return subprocess.run([sys.executable, "-m", "samba_sysvol_pull", "relay", "--socket", path],
                          input=payload, capture_output=True, timeout=20, env=env, check=False)


# Answers one connection as the rsync daemon would start: a greeting, then, once
# the client is done, the last bytes it sent.
def serve_once(server: socket.socket, received: list[bytes]) -> None:
    conn, _ = server.accept()
    with conn:
        conn.sendall(b"@RSYNCD: 31.0\n")
        chunks = list(iter(lambda: conn.recv(65536), b""))
        received.append(b"".join(chunks))
        conn.sendall(b"echo:" + received[0][-4:])


# 300 kB go through one way while the greeting comes back the other.
def test_relay_round_trip(tmp_path: Path) -> None:
    path = str(tmp_path / "serve.sock")
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(path)
    server.listen(1)
    received: list[bytes] = []
    thread = threading.Thread(target=serve_once, args=(server, received))
    thread.start()
    payload = os.urandom(300_000) + b"DONE"
    result = relay(path, payload)
    thread.join(timeout=5)
    server.close()
    assert result.returncode == 0, result.stderr
    assert received == [payload]
    assert result.stdout == b"@RSYNCD: 31.0\necho:DONE"


# No socket: exit status 2 and a reason.
def test_relay_without_socket() -> None:
    result = relay("/nonexistent.sock", b"")
    assert result.returncode == 2
    assert b"cannot reach" in result.stderr
