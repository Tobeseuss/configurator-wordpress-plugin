#!/usr/bin/env python3
"""Minimal telnet client for probing Huawei ONT (WAP) CLI.

Usage:
  python wapcli.py --creds root:admin --commands cmds.txt
  python wapcli.py --creds root:admin --interactive-script script.json

Logs the raw session (including IAC bytes) to telnet_session.log
"""
import socket, sys, time, argparse, io

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240

LOG = open("telnet_session.log", "wb")

class Telnet:
    def __init__(self, host, port=23, timeout=12):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.raw = b""          # unparsed bytes (may hold incomplete IAC seq)

    def _negotiate(self, data):
        """Strip/respond to telnet IAC sequences. Returns (clean_bytes, leftover)."""
        out = bytearray()
        i, n = 0, len(data)
        while i < n:
            b = data[i]
            if b != IAC:
                out.append(b); i += 1
                continue
            if i + 1 >= n:                      # incomplete IAC at end
                return bytes(out), data[i:]
            c = data[i + 1]
            if c == IAC:                        # escaped 255
                out.append(IAC); i += 2
            elif c in (DO, DONT, WILL, WONT):
                if i + 2 >= n:
                    return bytes(out), data[i:]
                opt = data[i + 2]
                if c == DO:                     # refuse every option
                    out += bytes([IAC, WONT, opt])
                elif c == WILL:
                    out += bytes([IAC, DONT, opt])
                i += 3
            elif c == SB:                       # skip subnegotiation to SE
                j = data.find(bytes([IAC, SE]), i)
                if j == -1:
                    return bytes(out), data[i:]
                i = j + 2
            else:
                i += 2
        return bytes(out), b""

    def read(self, window=0.8, total=None):
        """Collect bytes for up to `total` seconds (default one idle window)."""
        end = time.time() + (total if total is not None else window)
        acc = b""
        self.sock.settimeout(0.25)
        while True:
            if total is None and acc and time.time() >= end:
                break
            try:
                d = self.sock.recv(4096)
                if not d:
                    raise EOFError("connection closed by remote")
                acc += d
                if total is None:               # extend idle window while data flows
                    end = time.time() + window
            except socket.timeout:
                if time.time() >= end:
                    break
            if total is not None and time.time() >= end:
                break
        if acc:
            LOG.write(acc); LOG.flush()
        clean, self.raw = self._negotiate(self.raw + acc)
        return clean.decode("utf-8", "replace")

    def read_until(self, patterns, timeout=10.0, quiet_window=None):
        end = time.time() + timeout
        acc = ""
        while time.time() < end:
            acc += self.read(0.6)
            for p in patterns:
                if p in acc:
                    return acc, p
        return acc, None

    def send_line(self, line=""):
        LOG.write(b"\n>>>> SEND: " + line.encode() + b"\n"); LOG.flush()
        self.sock.sendall(line.encode("utf-8", "replace") + b"\r\n")

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


PROMPTS = ["WAP(Dopra Linux) #", "WAP(DOPRA Linux) #", "SU_WAP>", "WAP>", "WAP(DOPRA)>", "systemview>", ">>>", "Huawei>", "Login:", "login:", "Password:", "password:"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="192.168.100.1")
    ap.add_argument("--port", type=int, default=23)
    ap.add_argument("--creds", default="root:admin", help="user:pass (can repeat with --creds2)")
    ap.add_argument("--creds2", default=None, help="fallback user:pass")
    ap.add_argument("--commands", default=None, help="file with one command per line")
    ap.add_argument("--banner-time", type=float, default=6.0)
    args = ap.parse_args()

    print(f"[i] connecting to {args.host}:{args.port} ...")
    try:
        t = Telnet(args.host, args.port)
    except OSError as e:
        print(f"[!] connect failed: {e}")
        sys.exit(1)

    banner = t.read(total=args.banner_time)
    print("--- BANNER ---")
    print(banner or "(empty)")

    # ---- login ----
    cred_pairs = [args.creds] + ([args.creds2] if args.creds2 else [])
    logged_in = False
    for pair in cred_pairs:
        user, pwd = pair.split(":", 1)
        t.send_line(user)                       # modem is already waiting at "Login:"
        out, _ = t.read_until(["assword", "WAP>", "rror", "rong", "nvalid"], timeout=6)
        print(out, end="")
        if "assword" in out:
            t.send_line(pwd)
            out, _ = t.read_until(["WAP>", "ogin:", "rror", "rong", "nvalid", "ail"], timeout=8)
            print(out, end="")
        if "WAP>" in out:
            logged_in = True
        if logged_in:
            print(f"\n[i] logged in with {user}:{pwd}")
            break
        print(f"\n[!] credentials {user}:{pwd} rejected; retrying")
    if not logged_in:
        print("[!] could not reach a shell prompt; dumping tail of session and exiting")
        out = t.read(total=3)
        print(out)
        t.close(); sys.exit(2)

    # ---- commands ----
    if args.commands:
        with open(args.commands, "r", encoding="utf-8") as f:
            cmds = [l.rstrip("\n") for l in f if l.strip() and not l.startswith("#")]
        for cmd in cmds:
            print(f"\n===== $ {cmd} =====")
            t.send_line(cmd)
            out, _ = t.read_until(PROMPTS, timeout=12, quiet_window=None)
            print(out, end="")

    print("\n[i] done")
    t.close()

if __name__ == "__main__":
    main()
