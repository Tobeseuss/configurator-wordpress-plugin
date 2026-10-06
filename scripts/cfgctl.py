#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cfgctl — operator CLI for the cfg-agent dev bridge.

Two transports:

1) PLUGIN BRIDGE (primary, v0.8.0) — talks to the Configrator plugin REST API
   on the user's own WordPress site. Code source:
       --bridge "<api_base>#<key>"  OR  $CFG_BRIDGE
       OR /home/z/my-project/.secrets/bridge_code.txt
   Commands: status / tail / results / new / bridge

2) GITHUB ISSUES (legacy) — the original dev bridge. Only used when no
   bridge code is provided. Requires $CFG_GH_TOKEN or the PAT file.

Examples:
    python scripts/cfgctl.py --bridge '<base>#cfgb_...' status
    python scripts/cfgctl.py --bridge '<base>#cfgb_...' new --type sys.info --wait 60
    python scripts/cfgctl.py status                 # github legacy mode
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

REPO = "Tobeseuss/configurator-wordpress-plugin"
ISSUE_STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                           "configurator-agent", "agent_state.json")
BRIDGE_FILE = "/home/z/my-project/.secrets/bridge_code.txt"

_HERE = os.path.dirname(os.path.abspath(__file__))
_APP = os.path.join(_HERE, "..", "configurator-app")
if os.path.isdir(_APP):
    sys.path.insert(0, os.path.abspath(_APP))
try:
    from cfglib import antibot as _ab  # noqa: E402
    from cfglib.api import parse_connection_code as _parse_code  # noqa: E402
    HAVE_ANTIBOT = True
except Exception:  # noqa: BLE001
    HAVE_ANTIBOT = False


# =============================================================== http bridge =

class BridgeError(Exception):
    pass


class BridgeClient(object):
    """Minimal REST client for the Configrator plugin dev bridge.

    Handles the openresty __test anti-bot challenge transparently
    (same solver as the desktop app / agent).

    v0.8.1 — SSL-tolerant: on a broken/invalid host certificate the client
    auto-promotes to unverified TLS, and if HTTPS is entirely unusable it
    downgrades to plain HTTP. The winning mode is sticky; notes are kept
    in self.notes and printed by -v flows.
    """

    ATTEMPTS = 3

    def __init__(self, code, insecure=False):
        if not HAVE_ANTIBOT:
            raise BridgeError("cfglib (antibot) not found next to scripts/")
        base, key = _parse_code(code)
        if not base or not key:
            raise BridgeError("bridge code must be <api_base>#<key>")
        self.api_base = base.rstrip("/")
        self.key = key
        self.insecure = bool(insecure)
        self._http_only = False
        self.notes = []
        self.antibot = _ab.AntiBot(logger=None)

    def _note(self, text):
        if text not in self.notes:
            self.notes.append(text)
        print("⚠ {}".format(text), file=sys.stderr)

    def _opener(self):
        if self.insecure:
            import ssl
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        return urllib.request.build_opener()

    @staticmethod
    def _is_tls_error(err):
        import ssl
        if isinstance(err, (ssl.SSLError, ssl.SSLCertVerificationError)):
            return True
        reason = getattr(err, "reason", None)
        if isinstance(reason, (ssl.SSLError, ssl.SSLCertVerificationError)):
            return True
        return "CERTIFICATE_VERIFY_FAILED" in "{} {}".format(err, reason or "")

    def _promote(self, err):
        """Sticky SSL promotion after a network-level failure."""
        import ssl
        text = "{} {}".format(err, getattr(err, "reason", "") or "")
        if not self.insecure and ("CERTIFICATE_VERIFY_FAILED" in text
                                  or isinstance(err, ssl.SSLCertVerificationError)
                                  or isinstance(getattr(err, "reason", None), ssl.SSLCertVerificationError)):
            self.insecure = True
            self._note("TLS certificate of the host is invalid — "
                       "continuing WITHOUT certificate verification")
            return True
        if self.insecure and not self._http_only and self._is_tls_error(err) \
                and self.api_base.lower().startswith("https://"):
            self._http_only = True
            self.api_base = re.sub(r"^https://", "http://",
                                   re.sub(r"^(https://[^/:]+):443(/|$)", r"\1\2", self.api_base))
            self._note("HTTPS of the host is not working — switching to plain HTTP")
            return True
        return False

    def request(self, method, path, body=None, timeout=40):
        url = self.api_base + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        last = None
        for attempt in range(self.ATTEMPTS):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Content-Type": "application/json",
                "X-Configrator-Key": self.key,
                "Accept": "application/json",
                "User-Agent": _ab.BROWSER_UA,
            })
            cookie = self.antibot.cookie_for(url)
            if cookie:
                req.add_header("Cookie", cookie)
            try:
                resp = self._opener().open(req, timeout=timeout)
                raw = resp.read().decode("utf-8", "replace")
                if _ab.is_challenge(raw):
                    value = _ab.solve_challenge(raw)
                    if value:
                        self.antibot.remember(url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue
                    raise BridgeError("anti-bot challenge could not be passed")
                return json.loads(raw)
            except urllib.error.HTTPError as e:
                detail = e.read(2000).decode("utf-8", "replace")
                if _ab.is_challenge(detail):
                    value = _ab.solve_challenge(detail)
                    if value:
                        self.antibot.remember(url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue
                    raise BridgeError("anti-bot challenge could not be passed")
                raise BridgeError("HTTP {} {}: {}".format(e.code, path, detail[:200]))
            except (urllib.error.URLError, ConnectionError, OSError) as e:
                # v0.8.1: SSL ladder — promote transport on TLS failures and
                # retry immediately (URLError/SSLError are OSError subclasses)
                if self._promote(e):
                    url = self.api_base + path
                    continue
                last = e
                if attempt < self.ATTEMPTS - 1:
                    time.sleep(0.7 * (attempt + 1))
            except ValueError:
                raise BridgeError("bad JSON from server: {}".format(path))
        raise BridgeError("server unreachable: {}".format(last))

    # -- high level -----------------------------------------------------------
    def bridge_status(self):
        return self.request("GET", "/agent/bridge")

    def jobs(self, per_page=20):
        return self.request("GET", "/agent/jobs?per_page={}".format(per_page)).get("jobs") or []

    def job(self, jid):
        return (self.request("GET", "/agent/jobs/{}".format(jid)) or {}).get("job") or {}

    def enqueue(self, jtype, params, timeout=120):
        return self.request("POST", "/agent/jobs", {
            "type": jtype, "params": params, "timeout": timeout,
        })


def resolve_bridge_code(args):
    if getattr(args, "bridge", None):
        return args.bridge.strip()
    env = os.environ.get("CFG_BRIDGE", "")
    if env.strip():
        return env.strip()
    if os.path.isfile(BRIDGE_FILE):
        with open(BRIDGE_FILE, encoding="utf-8") as f:
            code = f.read().strip()
        if code:
            return code
    return ""


# ---------------------------------------------------------------- bridge cmds =

def b_status(b):
    st = b.bridge_status()
    print("plugin bridge  : {}".format(b.api_base))
    print("plugin version : {}".format(st.get("plugin")))
    print("bridge key     : {}".format(st.get("bridge_key")))
    print("pending jobs   : {}".format(st.get("pending")))
    ag = st.get("agent")
    if ag:
        print("agent          : {} v{} last_seen {}".format(
            ag.get("agent_id"), ag.get("version"), ag.get("at")))
        meta = ag.get("meta") or {}
        if meta:
            print("  meta: {}".format(json.dumps(meta, ensure_ascii=False)[:300]))
    else:
        print("agent          : (no heartbeat yet — is cfg_agent running?)")
    print("\nlast 8 jobs:")
    for j in b.jobs(8):
        r = j.get("result")
        line = json.dumps(r, ensure_ascii=False)[:150] if r else ""
        print("  #{} {:<14} {:<9} {} {}".format(
            j.get("id"), j.get("type"), j.get("status"),
            (j.get("created_at") or "")[2:19], line))


def b_tail(b, n):
    for j in b.jobs(n):
        print("--- job #{} {} ({})".format(j.get("id"), j.get("type"), j.get("status")))
        print(json.dumps({
            "params": j.get("params"), "result": j.get("result"),
            "agent_id": j.get("agent_id"), "created_at": j.get("created_at"),
        }, ensure_ascii=False, indent=2)[:2500])


def b_results(b, n):
    got = 0
    for j in b.jobs(50):
        if j.get("status") not in ("done", "failed"):
            continue
        print("--- job #{} {} ok={} ({} ms)".format(
            j.get("id"), j.get("type"),
            j.get("ok"), ((j.get("result") or {}).get("duration_ms") or 0)))
        res = j.get("result") or {}
        if not res.get("ok"):
            print("   error:", res.get("error"))
        print(json.dumps(res.get("data"), ensure_ascii=False, indent=2)[:4000])
        got += 1
        if got >= n:
            break
    if not got:
        print("no finished jobs yet")


def b_new(b, args):
    params = json.loads(args.params or "{}")
    out = b.enqueue(args.type, params, int(args.timeout))
    jid = out.get("id")
    print("job enqueued: #{} (type={})".format(jid, args.type))
    if not args.wait:
        return
    print("waiting up to {}s for the agent to pick it up...".format(args.wait))
    t0 = time.time()
    while time.time() - t0 < args.wait:
        time.sleep(3)
        j = b.job(jid)
        st = j.get("status")
        if st in ("done", "failed"):
            res = j.get("result") or {}
            print("=== RESULT #{} status={} ok={} ({} ms) ===".format(
                jid, st, res.get("ok"), res.get("duration_ms")))
            if not res.get("ok"):
                print("error:", res.get("error"))
            print(json.dumps(res.get("data"), ensure_ascii=False, indent=2)[:8000])
            return
        print("  ...job #{} is {}".format(jid, st))
    print("job #{} not finished within {}s — is the agent running? (python cfg_agent.py)".format(jid, args.wait))


# ============================================================== github legacy =

def token():
    tok = os.environ.get("CFG_GH_TOKEN", "")
    if tok:
        return tok.strip()
    for p in ("/home/z/my-project/.secrets/github_pat.txt",):
        if os.path.isfile(p):
            return open(p, encoding="utf-8").read().strip()
    sys.exit("no token: set CFG_GH_TOKEN")


def api(method, path, body=None):
    req = urllib.request.Request(
        "https://api.github.com{}".format(path),
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": "Bearer " + token(),
            "Accept": "application/vnd.github+json",
            "User-Agent": "cfgctl",
        }, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=30)
        raw = r.read()
        return json.loads(raw.decode()) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read(500).decode("utf-8", "replace")
        sys.exit("github {} {} -> {}: {}".format(method, path, e.code, detail))


def issue_number():
    try:
        with open(ISSUE_STATE, encoding="utf-8") as f:
            n = json.load(f).get("issue")
        if n:
            return n
    except (OSError, ValueError):
        pass
    for it in api("GET", "/repos/{}/issues?state=open&per_page=100".format(REPO)):
        if it.get("title", "").startswith("[cfg-agent]"):
            return it["number"]
    sys.exit("queue issue not found")


def comments(iss, asc=True):
    out = []
    page = 1
    while True:
        batch = api("GET", "/repos/{}/issues/{}/comments?per_page=100&page={}".format(REPO, iss, page))
        if not batch:
            break
        out += batch
        page += 1
        if page > 20:
            break
    if not asc:
        out.reverse()
    return out


def post(iss, body):
    api("POST", "/repos/{}/issues/{}/comments".format(REPO, iss), body={"body": body})


PFX = ("!job ", "!result ", "!status ", "!ack ")


def parse(c):
    body = (c.get("body") or "").strip()
    for p in PFX:
        if body.startswith(p):
            try:
                return p.strip(), json.loads(body[len(p):].strip())
            except ValueError:
                return p.strip(), {"_raw": body[len(p):][:400]}
    return "text", {"_raw": body[:400]}


def cmd_status(iss):
    data = comments(iss, asc=False)
    print("issue #{} — {} comments total".format(iss, len(data)))
    for c in data:
        kind, payload = parse(c)
        if kind == "!status":
            print("status @ {}:".format(c.get("created_at", "")))
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            break
    print("\nlast 8 events:")
    for c in data[:8]:
        kind, payload = parse(c)
        line = json.dumps(payload, ensure_ascii=False)
        print("  {} {} {} {}".format(c.get("created_at", "")[11:19], kind.ljust(8), payload.get("id", payload.get("agent", "")), line[:150]))


def cmd_tail(iss, n):
    for c in comments(iss, asc=False)[:n]:
        kind, payload = parse(c)
        print("--- {} {} ({})".format(c.get("created_at", ""), kind, c.get("id")))
        print(json.dumps(payload, ensure_ascii=False, indent=2)[:2000])


def cmd_results(iss, n):
    got = 0
    for c in comments(iss, asc=False):
        kind, payload = parse(c)
        if kind != "!result":
            continue
        print("--- {} ({} ms, ok={})".format(payload.get("id"), payload.get("duration_ms"), payload.get("ok")))
        if not payload.get("ok"):
            print("   error:", payload.get("error"))
        print(json.dumps(payload.get("data"), ensure_ascii=False, indent=2)[:4000])
        got += 1
        if got >= n:
            break
    if not got:
        print("no !result comments yet")


def cmd_new(iss, args):
    jid = args.id or "op-{}".format(int(time.time()))
    job = {"id": jid, "type": args.type, "params": json.loads(args.params or "{}"), "timeout": args.timeout}
    body = "!job " + json.dumps(job, ensure_ascii=False)
    post(iss, body)
    print("job posted:", json.dumps(job, ensure_ascii=False))
    if not args.wait:
        return
    print("waiting up to {}s for the result...".format(args.wait))
    t0 = time.time()
    while time.time() - t0 < args.wait:
        time.sleep(4)
        for c in comments(iss, asc=False):
            kind, payload = parse(c)
            if kind == "!result" and payload.get("id") == jid:
                print("=== RESULT ok={} ({} ms) ===".format(payload.get("ok"), payload.get("duration_ms")))
                if not payload.get("ok"):
                    print("error:", payload.get("error"))
                print(json.dumps(payload.get("data"), ensure_ascii=False, indent=2)[:8000])
                return
        print("  ...polling ({:.0f}s)".format(time.time() - t0))
    print("no result within {}s — is the agent running? (python cfg_agent.py)".format(args.wait))


def cmd_say(iss, text):
    post(iss, text)
    print("comment posted")


# ----------------------------------------------------------------------- main =

def main():
    ap = argparse.ArgumentParser(description="cfg-agent operator CLI (plugin bridge / github legacy)")
    ap.add_argument("--bridge", default="", help="bridge connection code <api_base>#<key> (http mode)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p = sub.add_parser("tail"); p.add_argument("--n", type=int, default=10)
    p = sub.add_parser("results"); p.add_argument("--n", type=int, default=5)
    p = sub.add_parser("new")
    p.add_argument("--type", required=True)
    p.add_argument("--params", default="{}")
    p.add_argument("--id", default="")
    p.add_argument("--timeout", type=float, default=120)
    p.add_argument("--wait", type=int, default=0)
    p = sub.add_parser("say"); p.add_argument("text")
    args = ap.parse_args()

    code = resolve_bridge_code(args)
    if code:
        b = BridgeClient(code)
        if args.cmd == "status":
            b_status(b)
        elif args.cmd == "tail":
            b_tail(b, args.n)
        elif args.cmd == "results":
            b_results(b, args.n)
        elif args.cmd == "new":
            b_new(b, args)
        elif args.cmd == "say":
            print("say is github-legacy only (in bridge mode use: new --type log.note)")
        return

    iss = issue_number()
    if args.cmd == "status":
        cmd_status(iss)
    elif args.cmd == "tail":
        cmd_tail(iss, args.n)
    elif args.cmd == "results":
        cmd_results(iss, args.n)
    elif args.cmd == "new":
        cmd_new(iss, args)
    elif args.cmd == "say":
        cmd_say(iss, args.text)


if __name__ == "__main__":
    main()
