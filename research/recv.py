#!/usr/bin/env python3
"""Tiny TCP receiver: saves one incoming stream to a file. Used to pull files off the ONT via busybox nc."""
import socket, sys

port = int(sys.argv[1]) if len(sys.argv) > 1 else 9999
out = sys.argv[2] if len(sys.argv) > 2 else "pulled.bin"

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", port))
srv.listen(1)
srv.settimeout(45)
print(f"[i] listening on :{port} -> {out}", flush=True)
conn, addr = srv.accept()
print(f"[i] connected from {addr}", flush=True)
conn.settimeout(5)
data = b""
while True:
    try:
        chunk = conn.recv(65536)
        if not chunk:
            break
        data += chunk
    except socket.timeout:
        break
conn.close(); srv.close()
open(out, "wb").write(data)
print(f"[i] saved {len(data)} bytes to {out}", flush=True)
