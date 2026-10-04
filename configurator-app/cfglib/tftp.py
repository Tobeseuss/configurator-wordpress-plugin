"""Minimal in-request TFTP server (WRQ receive / RRQ send) — port of research/tftpsrv.py."""
import socket
import struct

RRQ, WRQ, DATA, ACK, ERR = 1, 2, 3, 4, 5
BLOCK = 512


class TftpError(Exception):
    pass


class TftpServer:
    """Bind once, run one full transfer per transfer() call."""

    def __init__(self, port=1069):
        self.port = port
        self.sock = None

    def bind(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("0.0.0.0", self.port))
        self.sock.settimeout(0.3)

    def stop(self):
        if self.sock:
            self.sock.close()
            self.sock = None

    def transfer(self, seconds, mode, local_path, remote_name=""):
        """mode: 'recv' (modem pushes to us) or 'send' (modem pulls from us)."""
        if not self.sock:
            raise TftpError("tftp: not bound")
        peer = None
        block = 0
        error = ""
        data_out = b""
        if mode == "recv":
            fh = open(local_path, "wb")
        else:
            with open(local_path, "rb") as f:
                data_out = f.read()
        end = __import__("time").time() + seconds
        try:
            while __import__("time").time() < end:
                try:
                    raw, addr = self.sock.recvfrom(4096)
                except socket.timeout:
                    continue
                if peer is None:
                    peer = addr
                elif addr != peer:
                    continue
                if len(raw) < 4:
                    continue
                op, num = struct.unpack("!HH", raw[:4])
                if op == WRQ:
                    if mode != "recv":
                        error = "unexpected WRQ"
                        break
                    self.sock.sendto(struct.pack("!HH", ACK, 0), peer)
                elif op == DATA:
                    if num == (block + 1) % 65536 or (block == 0 and num == 1):
                        block = num
                        payload = raw[4:]
                        fh.write(payload)
                        self.sock.sendto(struct.pack("!HH", ACK, block), peer)
                        if len(payload) < BLOCK:
                            return True
                    else:
                        self.sock.sendto(struct.pack("!HH", ACK, block), peer)
                elif op == ACK:
                    if num == block:
                        if block * BLOCK >= len(data_out):
                            return True
                        block += 1
                        chunk = data_out[(block - 1) * BLOCK: block * BLOCK]
                        self.sock.sendto(struct.pack("!HH", DATA, block) + chunk, peer)
                elif op == ERR:
                    error = "remote error: " + raw[4:].decode("utf-8", "replace").strip("\x00")
                    break
            if not error:
                error = "no request from modem (timeout)" if peer is None else "transfer stalled (timeout)"
            raise TftpError(error)
        finally:
            if mode == "recv" and fh:
                fh.close()
