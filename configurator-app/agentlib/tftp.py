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
        """mode: 'recv' (modem pushes to us) or 'send' (modem pulls from us).

        RFC1350: UDP is unreliable — the last packet is re-sent on timeout
        (retransmit), otherwise a single lost packet kills the whole transfer.
        """
        if not self.sock:
            raise TftpError("tftp: not bound")
        import time
        peer = None
        block = 0
        error = ""
        data_out = b""
        last_packet = b""      # last packet sent (for retransmit)
        last_time = 0.0
        retries = 0
        if mode == "recv":
            fh = open(local_path, "wb")
        else:
            with open(local_path, "rb") as f:
                data_out = f.read()
        end = time.time() + seconds

        def _send(pkt):
            nonlocal last_packet, last_time, retries
            self.sock.sendto(pkt, peer)
            last_packet = pkt
            last_time = time.time()
            retries = 0

        try:
            while time.time() < end:
                if peer is not None and last_packet and time.time() - last_time >= 1.0:
                    if retries >= 10:
                        error = "transfer stalled (no response after retransmits)"
                        break
                    self.sock.sendto(last_packet, peer)
                    last_time = time.time()
                    retries += 1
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
                    _send(struct.pack("!HH", ACK, 0))
                elif op == RRQ:
                    # the modem wants the file from us (restore) — first block (or a repeated RRQ → re-send the current block).
                    if mode != "send":
                        error = "unexpected RRQ"
                        break
                    if block == 0:
                        block = 1
                        _send(struct.pack("!HH", DATA, block) + data_out[:BLOCK])
                    elif last_packet:
                        self.sock.sendto(last_packet, peer)
                        last_time = time.time()
                elif op == DATA:
                    if num == (block + 1) % 65536 or (block == 0 and num == 1):
                        block = num
                        payload = raw[4:]
                        fh.write(payload)
                        _send(struct.pack("!HH", ACK, block))
                        if len(payload) < BLOCK:
                            return True
                    else:
                        _send(struct.pack("!HH", ACK, block))
                elif op == ACK:
                    if num == block:
                        if block * BLOCK >= len(data_out):
                            return True
                        block += 1
                        chunk = data_out[(block - 1) * BLOCK: block * BLOCK]
                        _send(struct.pack("!HH", DATA, block) + chunk)
                    elif last_packet and num < block:
                        # duplicate ACK — re-send the last packet.
                        self.sock.sendto(last_packet, peer)
                        last_time = time.time()
                elif op == ERR:
                    error = "remote error: " + raw[4:].decode("utf-8", "replace").strip("\x00")
                    break
            if not error:
                error = "no request from modem (timeout)" if peer is None else "transfer stalled (timeout)"
            raise TftpError(error)
        finally:
            if mode == "recv" and fh:
                fh.close()
