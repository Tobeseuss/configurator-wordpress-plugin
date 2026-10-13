"""Minimal telnet client for Huawei WAP CLI (port of research/wapcli.py)."""
import socket
import re
import time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240

PROMPTS = [
    "WAP(Dopra Linux) #", "WAP(DOPRA Linux) #", "SU_WAP>", "WAP>", "WAP(DOPRA)>",
    "Login:", "login:", "Password:", "password:",
]



def _huawei_su_response(chall):
    """v0.15.0 — su challenge-response password for V3R016-era Huawei ONTs
    (HG8245H and friends). Algorithm: adiaz_32 / z3rg, verified live in the
    field (research/HG8245H-RESEARCH.md). Challenge = 8 chars of 0-9A-Z;
    the reply is an 8-char printable password."""
    import hashlib as _hl
    if len(chall) != 8:
        return ""
    pre = bytearray(8)
    for i in range(8):
        c = ord(chall[i])
        pre[i] = (c << 1) if c <= 0x47 else (c >> 1)
    h = _hl.md5(bytes(pre)).digest()
    out = bytearray(8)
    for i in range(8):
        b = h[i]
        t2 = ((b >> 1) * 0xB60B60B7) >> 37
        t1 = (t2 << 3) - (t2 << 1)
        t3 = (t1 << 4) - t1
        t0 = (b - t3 + 0x21) & 0xFF
        out[i] = 0x3E if t0 == 0x3F else t0
    return bytes(out).decode("ascii")


class TelnetError(Exception):
    pass


class TelnetClient:
    def __init__(self, host, port=23, log_cb=None):
        self.host = host
        self.port = port
        self.log_cb = log_cb
        self.sock = None
        self.carry = b""

    def _log(self, direction, text):
        if self.log_cb:
            self.log_cb("{} {}".format(direction, text[:400]))

    def connect(self, timeout=10):
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def _negotiate(self, data):
        out = bytearray()
        replies = bytearray()
        i, n = 0, len(data)
        while i < n:
            b = data[i]
            if b != IAC:
                out.append(b)
                i += 1
                continue
            if i + 1 >= n:
                self.carry = data[i:]
                break
            c = data[i + 1]
            if c == IAC:
                out.append(IAC)
                i += 2
            elif c in (DO, DONT, WILL, WONT):
                if i + 2 >= n:
                    self.carry = data[i:]
                    break
                opt = data[i + 2]
                if c == DO:
                    replies += bytes([IAC, WONT, opt])
                elif c == WILL:
                    replies += bytes([IAC, DONT, opt])
                i += 3
            elif c == SB:
                j = data.find(bytes([IAC, SE]), i)
                if j == -1:
                    self.carry = data[i:]
                    break
                i = j + 2
            else:
                i += 2
        if replies and self.sock:
            self.sock.sendall(bytes(replies))
        return bytes(out)

    def read(self, total=2.0, idle_gap=0.5):
        if not self.sock:
            return ""
        end = time.time() + total
        last = time.time()
        got_any = False
        acc = b""
        self.sock.settimeout(0.25)
        while time.time() < end:
            if got_any and time.time() - last >= idle_gap:
                break
            try:
                d = self.sock.recv(4096)
                if not d:
                    self.close()
                    break
                acc += d
                got_any = True
                last = time.time()
            except socket.timeout:
                pass
            except OSError:
                self.close()
                break
        clean = self._negotiate(self.carry + acc)
        self.carry = b""
        text = clean.decode("utf-8", "replace")
        if text and self.log_cb:
            self._log("<RX", text.strip()[:600])
        return text

    def read_until(self, patterns, timeout=12.0):
        end = time.time() + timeout
        acc = ""
        while time.time() < end:
            acc += self.read(0.7, 0.5)
            for p in patterns:
                if p in acc:
                    return acc, p
        return acc, None

    def send_line(self, line=""):
        if not self.sock:
            raise TelnetError("telnet: not connected")
        self._log("TX>", line)
        self.sock.sendall(line.encode("utf-8", "replace") + b"\r\n")

    def login(self, user, password):
        banner, _ = self.read_until(["Login:", "login:", "WAP>", "SU_WAP>"], 12.0)
        if "WAP>" in banner or "SU_WAP>" in banner:
            return banner
        self.send_line(user)
        out, _ = self.read_until(["assword", "WAP>", "rror", "rong", "nvalid"], 10.0)
        if "assword" in out:
            self.send_line(password)
            out2, _ = self.read_until(["WAP>", "SU_WAP>", "ogin:", "rror", "rong", "nvalid", "ail"], 12.0)
            if "WAP>" not in out2:
                raise TelnetError("telnet login rejected")
            return banner + out + out2
        return banner + out

    def run(self, cmd, timeout=20.0):
        self.send_line(cmd)
        out, _ = self.read_until(PROMPTS, timeout)
        if out.startswith(cmd):
            out = out[len(cmd):]
        for p in ("WAP(Dopra Linux) #", "WAP(DOPRA Linux) #", "SU_WAP>", "WAP>"):
            out = out.replace(p, "")
        return out.strip("\r\n").strip()

    def enter_su(self, su_password=""):
        """v0.15.0 — reach the SU_WAP> prompt (su ladder only, no `shell`).

        V3R016-era ONTs (HG8245H, ...) answer `su` with a Challenge:XXXXXXXX
        prompt; the password is derived from the challenge (verified live,
        research/HG8245H-RESEARCH.md). Older firmware keeps the static
        su_password path. Returns True when SU_WAP> is reached."""
        self.send_line("su")
        out, _ = self.read_until(["SU_WAP>", "assword:", "WAP>"], 8.0)
        if "Challenge:" in out and "assword:" in out:
            m = re.search(r"Challenge:([0-9A-Z]{8})", out)
            if m:
                self.send_line(_huawei_su_response(m.group(1)))
                out, _ = self.read_until(["SU_WAP>", "WAP>", "rror"], 8.0)
            else:
                self.send_line(su_password)
                out, _ = self.read_until(["SU_WAP>", "WAP>", "rror"], 8.0)
        elif "assword:" in out:
            self.send_line(su_password)
            out, _ = self.read_until(["SU_WAP>", "WAP>", "rror"], 8.0)
        return "SU_WAP>" in out

    def enter_shell(self, su_password=""):
        if not self.enter_su(su_password):
            return False
        self.send_line("shell")
        out2, _ = self.read_until(["WAP(Dopra Linux) #", "WAP(DOPRA Linux) #", "#"], 8.0)
        if "#" not in out2:
            return False
        self.send_line("stty -echo")
        self.read(1.5, 0.4)
        return True
