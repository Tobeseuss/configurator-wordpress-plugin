#!/usr/bin/env python3
"""Minimal TFTP server (WRQ/receive only) to pull files from the ONT.

Usage: python tftpsrv.py [port=69]
Busybox client: tftp -p -l /var/ct.xml -r ct.xml <PC-IP>
"""
import socket, sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 69

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("0.0.0.0", PORT))
sock.settimeout(60)
print(f"[i] TFTP server on udp:{PORT}, waiting for WRQ ...", flush=True)

data, addr = sock.recvfrom(1024)
opcode = int.from_bytes(data[:2], "big")
if opcode != 2:  # WRQ
    print(f"[!] expected WRQ, got opcode {opcode}"); sys.exit(1)
parts = data[2:].split(b"\x00")
remote_name, mode = parts[0].decode(), parts[1].decode()
print(f"[i] WRQ from {addr}: file={remote_name!r} mode={mode!r}", flush=True)

# ack block 0 from a new ephemeral socket (per RFC)
xfer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
xfer.bind(("0.0.0.0", 0))
xfer.settimeout(8)

block = 0
out = b""
while True:
    ack = b"\x00\x04" + block.to_bytes(2, "big")
    xfer.sendto(ack, addr)
    try:
        pkt, _ = xfer.recvfrom(4096)
    except socket.timeout:
        # re-ack
        continue
    op = int.from_bytes(pkt[:2], "big")
    blk = int.from_bytes(pkt[2:4], "big")
    if op != 3:
        print(f"[!] unexpected opcode {op}"); break
    if blk != (block + 1) % 65536:
        continue  # duplicate
    block = blk
    out += pkt[4:]
    if len(pkt[4:]) < 512:
        xfer.sendto(b"\x00\x04" + block.to_bytes(2, "big"), addr)
        break

name = "pulled_" + remote_name.replace("/", "_")
open(name, "wb").write(out)
print(f"[i] saved {len(out)} bytes -> {name}", flush=True)
