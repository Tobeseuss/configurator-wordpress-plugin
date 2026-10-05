#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cfgctl — operator CLI for the cfg-agent dev bridge (GitHub Issues transport).

Commands:
    python scripts/cfgctl.py status                 # agent heartbeat + last events
    python scripts/cfgctl.py tail --n 10            # last 10 queue comments (raw)
    python scripts/cfgctl.py results --n 5          # recent !result payloads
    python scripts/cfgctl.py new --type sys.info --params '{}' --wait 60
    python scripts/cfgctl.py new --type shell.run --params '{"cmd":"dir"}' --wait 60
    python scripts/cfgctl.py new --type cfg.test --params '{"app_dir":"C:\\\\Users\\\\Admin\\\\Desktop\\\\configurator-app","do_sync":true}' --wait 120
    python scripts/cfgctl.py say "hello from the operator"

Token: $CFG_GH_TOKEN or /home/z/my-project/.secrets/github_pat.txt
"""
import argparse
import json
import os
import sys
import time
import urllib.request

REPO = "Tobeseuss/configurator-wordpress-plugin"
ISSUE_STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                           "configurator-agent", "agent_state.json")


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


def main():
    ap = argparse.ArgumentParser(description="cfg-agent operator CLI")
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
