#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cfg-agent — Configrator Dev Bridge agent.

A stdlib-only Python program that runs on the PC connected to the real modem
during development. It polls a job queue (GitHub Issues of the private repo
for development, or the Configrator plugin REST API for real deployments),
executes operator commands locally (telnet / http / tftp / shell / file / ...)
and posts results back to the queue.

Usage:
    python cfg_agent.py                 # run with agent.json (or wizard if missing)
    python cfg_agent.py --setup         # force re-running the settings wizard
    python cfg_agent.py --transport http  # override transport for this run (http|github)
    python cfg_agent.py --once          # one poll cycle and exit
    python cfg_agent.py --selftest      # internal health check, no network
    python cfg_agent.py --interval 10   # override poll interval (seconds)
    python cfg_agent.py --status        # is the agent running? (reads agent_runtime.json)

Stop: Ctrl+C (the agent exits with a clean message).
"""
import argparse
import json
import logging
import os
import socket
import sys
import threading
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from agentlib import AGENT_VERSION  # noqa: E402
from agentlib.jobs import HANDLERS, Ctx, run_job, truncate_result  # noqa: E402
from agentlib.ghqueue import GitHubQueue, GitHubError  # noqa: E402
from agentlib.httpqueue import HttpQueue, HttpQueueError, parse_connection_code  # noqa: E402


def _shared_machine_id():
    """v0.17.0 — the SAME stable machine ID the desktop app uses
    (~/.configurator/machine_id.json). One PC = one identity, whether the
    bridge runs inside the GUI or as this standalone program."""
    try:
        import json as _json
        d = os.path.join(os.path.expanduser("~"), ".configurator")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "machine_id.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                mid = str((_json.load(f) or {}).get("machine_id") or "")
            if mid.startswith("M-"):
                return mid
        import secrets
        ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
        mid = "M-" + "".join(secrets.choice(ALPHABET) for _ in range(10))
        with open(p, "w", encoding="utf-8") as f:
            _json.dump({"machine_id": mid, "host": socket.gethostname(),
                        "created_at": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=1)
        return mid
    except Exception:  # noqa: BLE001
        return ""

DEFAULT_CONFIG = {
    "transport": "http",
    "agent_id": "",
    "github": {"repo": "Tobeseuss/configurator-wordpress-plugin", "token": ""},
    "http": {"connection_code": "", "api_base": "", "key": "", "insecure": False},
    "modem": {
        "host": "192.168.100.1", "telnet_port": 23,
        "telnet_user": "root", "telnet_pass": "admin", "su_pass": "",
        "http_port": 80, "tftp_port": 1069,
    },
    "allow_shell": True,
    "allow_outside_paths": True,
    "app_dir": "",
    "poll_interval": 5,
    "heartbeat_interval": 120,
    "max_result_chars": 45000,
    "workdir": "work",
    "log_file": "agent.log",
}

STATE_FILE = "agent_state.json"
RUNTIME_FILE = "agent_runtime.json"


def setup_logging(log_file):
    log = logging.getLogger("cfg-agent")
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    if log_file:
        try:
            fh = logging.FileHandler(log_file, encoding="utf-8")
            fh.setFormatter(fmt)
            log.addHandler(fh)
        except OSError:
            pass
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log.addHandler(sh)
    return log


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    merged = dict(DEFAULT_CONFIG)
    for k, v in cfg.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = dict(merged[k])
            merged[k].update(v)
        else:
            merged[k] = v
    return merged


def _ask(prompt, default="", required=False):
    """Prompt once; empty input returns default. Loops if required and empty."""
    while True:
        suffix = " [{}]".format(default) if default != "" else ""
        val = input("{}{}: ".format(prompt, suffix)).strip()
        if val:
            return val
        if default:
            return default
        if not required:
            return ""
        print("  This field is required — please enter a value (Ctrl+C to abort).")


def wizard(path):
    """Interactively create agent.json (Windows-friendly, English UI)."""
    print("=" * 64)
    print(" cfg-agent v{} — first-time setup".format(AGENT_VERSION))
    print(" This creates {} in this folder.".format(os.path.basename(path)))
    print(" Press Ctrl+C at any time to abort.")
    print("=" * 64)
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    t = ""
    while t not in ("http", "github"):
        t = input("Transport — 'http' (your site's plugin bridge — recommended) or 'github' (legacy dev bridge) [http]: ").strip().lower() or "http"
    cfg["transport"] = t
    if t == "github":
        cfg["github"]["repo"] = _ask(
            "Private repo (owner/name)", cfg["github"]["repo"])
        while True:
            token = _ask("GitHub token (classic or fine-grained; needs Issues + Contents on that repo)", required=True)
            if token and not token.replace("_", "").replace("-", "").isalnum():
                print("  That does not look like a GitHub token — paste it fully (starts with ghp_/github_pat_...).")
                continue
            cfg["github"]["token"] = token
            break
    else:
        while True:
            code = _ask("Bridge connection code  <api_base>#<key>  (from Configrator panel → Dev Bridge)", required=True)
            try:
                base, key = parse_connection_code(code)
            except Exception as e:  # noqa: BLE001
                base = key = ""
                print("  Could not parse the code: {}".format(e))
            if not base or not key:
                print("  Expected format: https://your-site/wp-json/configrator-api/v1#cfgb_...")
                continue
            print("  API base : {}".format(base))
            print("  API key  : {}...{}".format(key[:8], key[-4:]))
            cfg["http"]["api_base"], cfg["http"]["key"] = base, key
            cfg["http"]["connection_code"] = code
            break
    cfg["modem"]["host"] = _ask("Modem IP", cfg["modem"]["host"])
    cfg["modem"]["telnet_user"] = _ask("Modem telnet user", cfg["modem"]["telnet_user"])
    cfg["modem"]["telnet_pass"] = _ask("Modem telnet password", cfg["modem"]["telnet_pass"])
    su = _ask("Modem SU password (optional, Enter to skip)", "")
    cfg["modem"]["su_pass"] = su
    cfg["app_dir"] = _ask("Configurator app folder (optional — enables the cfg.test job, e.g. C:\\Users\\you\\Desktop\\configurator-app)", "")
    if not cfg["agent_id"]:
        cfg["agent_id"] = "{}-{}".format(socket.gethostname().lower(), AGENT_VERSION)
    # v0.17.0 — machine ID is the stable identity; agent_id stays as a label.
    mid = _shared_machine_id()
    if mid:
        cfg["machine_id"] = mid
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print("-" * 64)
    print("Saved: {}".format(path))
    print("WARNING: this file contains your token/passwords — never commit or share it.")
    print("The agent will now start running with these settings.")
    print("-" * 64)
    return cfg


class Agent(object):
    def __init__(self, cfg, log):
        self.cfg = cfg
        self.log = log
        # v0.17.0 — identity: the stable machine ID wins (shared with the
        # desktop app on this PC); the legacy hostname-version agent_id is
        # only a fallback for PCs that never ran the 0.17.0 app.
        self.machine_id = cfg.get("machine_id") or _shared_machine_id() or ""
        if self.machine_id:
            self.agent_id = self.machine_id
        else:
            self.agent_id = cfg.get("agent_id") or "{}-{}".format(socket.gethostname().lower(), AGENT_VERSION)
        self.workdir = os.path.join(BASE, cfg.get("workdir") or "work")
        os.makedirs(self.workdir, exist_ok=True)
        self.ctx = Ctx(self.workdir, cfg, cfg.get("allow_shell", True), log,
                       allow_outside=cfg.get("allow_outside_paths", True))
        self.state_path = os.path.join(BASE, STATE_FILE)
        self.runtime_path = os.path.join(BASE, RUNTIME_FILE)
        self.pending_results = []
        self.last_heartbeat = 0.0
        self.started = time.time()
        self.jobs_done = 0
        self.transport = self._make_transport()

    def _make_transport(self):
        t = self.cfg.get("transport", "http")
        if t == "github":
            gh = self.cfg.get("github") or {}
            if not gh.get("token"):
                raise RuntimeError(
                    "github.token is empty in agent.json — "
                    "run 'python cfg_agent.py --setup' to enter it again.")
            q = GitHubQueue(gh.get("repo"), gh["token"], self.state_path, self.log, self.cfg.get("poll_interval", 5))
            q.me()
            q.ensure_issue()
            return q
        h = self.cfg.get("http") or {}
        base, key = h.get("api_base"), h.get("key")
        if not base or not key:
            base, key = parse_connection_code(h.get("connection_code", ""))
        if not base or not key:
            raise RuntimeError(
                "http transport has no valid connection code in agent.json — "
                "run 'python cfg_agent.py --setup' to enter it again.")
        q = HttpQueue(base, key, self.agent_id, AGENT_VERSION, self.log, h.get("insecure", False))
        try:
            q.heartbeat({"startup": True})
            self.log.info("plugin bridge OK — %s", q.api_base)
        except Exception as e:  # noqa: BLE001
            self.log.warning("bridge probe failed for %s (offline ok, will retry in the loop): %s", q.api_base, e)
        return q

    # ---------------------------------------------------------- runtime file --
    def write_runtime(self, stage="running"):
        """Small heartbeat file so 'python cfg_agent.py --status' can report liveness."""
        try:
            data = {
                "pid": os.getpid(),
                "stage": stage,
                "agent_id": self.agent_id,
                "transport": self.cfg.get("transport"),
                "version": AGENT_VERSION,
                "started_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started)),
                "last_poll_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "last_poll_epoch": time.time(),
                "poll_interval": max(2, int(self.cfg.get("poll_interval", 5))),
                "jobs_done": self.jobs_done,
                "pending_results": len(self.pending_results),
            }
            with open(self.runtime_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except OSError:
            pass

    # ------------------------------------------------------------ results --
    def queue_result(self, result):
        self.pending_results.append(result)
        self.flush_results()

    def flush_results(self, retries=3):
        i = 0
        while i < len(self.pending_results) and i < 40:
            r = self.pending_results[i]
            ok = False
            err = ""
            for attempt in range(retries):
                try:
                    if isinstance(self.transport, GitHubQueue):
                        self.transport.post_result(r["id"], r)
                    else:
                        self.transport.submit([r])
                    ok = True
                    break
                except (GitHubError, HttpQueueError) as e:
                    err = str(e)
                    time.sleep(min(15, 2 ** attempt))
            if ok:
                self.pending_results.pop(i)
            else:
                self.log.warning("submit failed for job %s: %s — kept in queue", r.get("id"), err)
                break

    def heartbeat(self, force=False):
        now = time.time()
        if not force and now - self.last_heartbeat < self.cfg.get("heartbeat_interval", 120):
            return
        meta = {"workdir": self.workdir, "jobs_done": self.jobs_done,
                "pending": len(self.pending_results), "allow_shell": self.ctx.allow_shell,
                "host": socket.gethostname(), "mode": "standalone-agent",
                "label": self.cfg.get("agent_id") or ""}
        try:
            if isinstance(self.transport, GitHubQueue):
                self.transport.update_status({
                    "agent": self.agent_id, "version": AGENT_VERSION, "host": socket.gethostname(),
                    "at": time.strftime("%Y-%m-%d %H:%M:%S"), "uptime_s": int(now - self.started),
                    "jobs_done": self.jobs_done, "pending": len(self.pending_results),
                    "workdir": self.workdir,
                })
            else:
                self.transport.heartbeat(meta)
            self.last_heartbeat = now
            self.log.info("heartbeat ok")
        except (GitHubError, HttpQueueError) as e:
            self.log.warning("heartbeat failed: %s", e)

    # -------------------------------------------------------------- jobs --
    def run_one(self, job, source=""):
        jid = str(job.get("id", "job-{}".format(int(time.time() * 1000))))
        jtype = str(job.get("type", ""))
        params = job.get("params") or {}
        timeout = float(job.get("timeout", 120))
        self.log.info("job %s [%s] from=%s timeout=%ss", jid, jtype, source or "?", timeout)
        t0 = time.time()
        box = {}

        def worker():
            box["res"] = run_job(jtype, params, self.ctx)

        th = threading.Thread(target=worker, daemon=True)
        th.start()
        th.join(timeout + 15)
        if th.is_alive():
            ok, data, error = False, None, "job timeout after {}s (thread still running in background)".format(timeout)
        elif "res" not in box:
            ok, data, error = False, None, "job crashed without result"
        else:
            ok, data, error = box["res"]
        duration = int((time.time() - t0) * 1000)
        if ok:
            self.jobs_done += 1
        self.log.info("job %s %s in %sms %s", jid, "OK" if ok else "FAIL", duration, ("" if ok else "— " + error))
        result = {
            "id": jid, "type": jtype, "ok": bool(ok),
            "data": truncate_result(data, self.cfg.get("max_result_chars", 45000)) if ok else None,
            "error": error, "duration_ms": duration,
            "agent": self.agent_id, "version": AGENT_VERSION,
            "host": socket.gethostname(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.queue_result(result)
        return ok

    # --------------------------------------------------------------- loop --
    def poll_once(self):
        if isinstance(self.transport, GitHubQueue):
            jobs = self.transport.fetch_jobs()
            for comment_id, job, by in jobs:
                if job.get("type") == "__invalid__":
                    self.transport.post_job_error(job.get("id", "?"), comment_id, "invalid !job json: " + job.get("raw_error", ""))
                    continue
                self.transport.post_ack(job)
                self.run_one(job, source="github:" + str(by))
        else:
            jobs = self.transport.poll(limit=5)
            for job in jobs:
                # v0.17.0 — skip jobs addressed to a DIFFERENT machine.
                target = str(job.get("target") or (job.get("params") or {}).get("__target") or "").strip()
                if target and self.machine_id and target != self.machine_id:
                    self.log.info("job %s is for %s — skipped (this is %s)", job.get("id"), target, self.machine_id)
                    continue
                self.run_one(job, source="http")
        self.flush_results()
        self.heartbeat()
        self.write_runtime()

    def loop(self):
        interval = max(2, int(self.cfg.get("poll_interval", 5)))
        backoff = interval
        self.log.info("=== cfg-agent v%s | transport=%s | agent_id=%s | workdir=%s | shell=%s ===",
                      AGENT_VERSION, self.cfg.get("transport"), self.agent_id, self.workdir, self.ctx.allow_shell)
        self.log.info("handlers: %s", ", ".join(sorted(HANDLERS)))
        self.write_runtime(stage="starting")
        self.heartbeat(force=True)
        while True:
            try:
                self.poll_once()
                backoff = interval
            except (GitHubError, HttpQueueError) as e:
                self.log.warning("poll failed: %s — retry in %ss (offline ok; jobs keep queued)", e, backoff)
                time.sleep(backoff)
                backoff = min(60, backoff * 2)
            except Exception as e:  # noqa: BLE001
                self.log.exception("unexpected error: %s", e)
                time.sleep(backoff)
                backoff = min(60, backoff * 2)
            self.write_runtime()
            time.sleep(interval)


def print_status():
    """--status: report agent liveness from agent_runtime.json (cross-platform)."""
    path = os.path.join(BASE, RUNTIME_FILE)
    if not os.path.exists(path):
        print("status: NOT RUNNING (no {} in this folder)".format(RUNTIME_FILE))
        print("start it with:  python cfg_agent.py")
        return 1
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        print("status: UNKNOWN ({} is unreadable)".format(RUNTIME_FILE))
        return 1
    age = time.time() - float(d.get("last_poll_epoch", 0))
    interval = max(2, int(d.get("poll_interval", 5)))
    fresh = age < interval * 3 + 10
    print("status    : {}".format("RUNNING (healthy)" if fresh else "NOT RUNNING (stale heartbeat)"))
    print("agent     : {} v{} (pid {})".format(d.get("agent_id"), d.get("version"), d.get("pid")))
    print("transport : {}".format(d.get("transport")))
    print("last poll : {:.0f}s ago at {}".format(age, d.get("last_poll_at")))
    print("started   : {}".format(d.get("started_at")))
    print("jobs done : {} | pending results: {}".format(d.get("jobs_done"), d.get("pending_results")))
    if not fresh:
        print("start it with:  python cfg_agent.py")
    return 0 if fresh else 1


def selftest():
    print("cfg-agent selftest — v{}".format(AGENT_VERSION))
    print("python:", sys.version.split()[0], "| handlers:", len(HANDLERS))
    ok = True
    for name in ("sys.info", "sys.env", "tcp.check", "telnet.run", "http.request", "shell.run",
                 "py.exec", "proc.list", "proc.kill",
                 "file.read", "file.write", "file.list", "file.delete", "file.zipdir",
                 "tftp.recv", "tftp.send", "ping", "log.tail", "cfg.test", "screen.shot"):
        present = name in HANDLERS
        ok &= present
        print("  [{}] handler {}".format("PASS" if present else "FAIL", name))
    from agentlib.telnet import TelnetClient  # noqa: F401
    from agentlib.tftp import TftpServer  # noqa: F401
    from agentlib import antibot as ab
    fixture = ('<html><body><script>var a=toNumbers("f655ba9d09a112d4968c63579db590b4"),'
               'b=toNumbers("98344c2eee86c3994890592585b49f80"),c=toNumbers("3302811ba49ac873a97dd934b6af3ecc");'
               'document.cookie="__test="+toHex(slowAES.decrypt(c,2,a,b));</script></body></html>')
    solved = ab.solve_challenge(fixture)
    good = solved == "ef8fb09d7bf104dbfaf61afe275cc74b"
    ok &= good
    print("  [{}] antibot challenge solver (AES-128-CBC known vector)".format("PASS" if good else "FAIL"))
    print("  [PASS] vendored telnet/tftp modules import")
    print("selftest:", "OK" if ok else "FAILED")
    return 0 if ok else 1


def _pause_on_error():
    """Keep the console window open (Windows double-click) so the error is readable."""
    try:
        if sys.stdin and sys.stdin.isatty():
            input("\nPress Enter to close this window...")
    except (EOFError, OSError):
        pass


def banner(cfg, agent):
    print("=" * 64)
    print(" cfg-agent v{} — Configrator Dev Bridge".format(AGENT_VERSION))
    print("   transport : {}".format(cfg.get("transport")))
    print("   machine   : {}".format(agent.machine_id or "?"))
    print("   agent_id  : {}".format(agent.agent_id))
    print("   modem     : {} (telnet) ".format(cfg.get("modem", {}).get("host", "?")))
    print("   workdir   : {}".format(agent.workdir))
    print("   log file  : {}".format(os.path.join(BASE, cfg.get("log_file") or "agent.log")))
    if cfg.get("allow_shell"):
        print("   WARNING   : allow_shell=1 — the operator can run ANY shell command on this PC!")
    if cfg.get("allow_outside_paths", True):
        print("   access    : file jobs can read/write ANY path on this PC (allow_outside_paths=1)")
    if cfg.get("app_dir"):
        print("   app_dir   : {} (cfg.test target)".format(cfg.get("app_dir")))
    print("   STATUS    : RUNNING — leave this window open. Stop: Ctrl+C")
    print("   check     : python cfg_agent.py --status")
    print("=" * 64)


def run(args):
    if args.status:
        return print_status()
    if args.selftest:
        return selftest()

    if args.setup or not os.path.exists(args.config):
        if not (sys.stdin and sys.stdin.isatty()):
            print("ERROR: config file not found: {}".format(args.config))
            print("(create it with the wizard:  python cfg_agent.py --setup  — needs an interactive console)")
            return 2
        cfg = wizard(args.config)
    else:
        cfg = load_config(args.config)

    log = setup_logging(cfg.get("log_file"))
    if args.interval:
        cfg["poll_interval"] = args.interval
    if args.transport:
        cfg["transport"] = args.transport

    agent = Agent(cfg, log)  # may raise RuntimeError on bad settings
    banner(cfg, agent)

    if os.name == "nt":
        # keep the agent visible in Task Manager / window list
        os.system("title cfg-agent v{} RUNNING - keep this window open".format(AGENT_VERSION))

    if args.once:
        agent.poll_once()
        agent.write_runtime(stage="once-done")
        print("one cycle done (jobs executed this cycle: {})".format(agent.jobs_done))
        return 0
    try:
        agent.loop()
    finally:
        agent.write_runtime(stage="stopped")
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    ap = argparse.ArgumentParser(description="Configrator Dev Bridge agent")
    ap.add_argument("--config", default=os.path.join(BASE, "agent.json"))
    ap.add_argument("--setup", action="store_true", help="(re)run the interactive settings wizard")
    ap.add_argument("--transport", choices=("http", "github"), default="",
                    help="override the transport for this run (http = your site's plugin bridge)")
    ap.add_argument("--once", action="store_true", help="one poll cycle and exit")
    ap.add_argument("--interval", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--status", action="store_true", help="show whether the agent is running")
    args = ap.parse_args()

    try:
        code = run(args)
    except KeyboardInterrupt:
        print("\nStopped by user (Ctrl+C). Goodbye.")
        code = 0
    except (RuntimeError, GitHubError, HttpQueueError) as e:
        print("\nERROR: {}".format(e))
        print("Fix the settings and start again:  python cfg_agent.py --setup")
        code = 1
        _pause_on_error()
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("\nFATAL: {} — the details above have also been written to agent.log".format(e))
        code = 1
        _pause_on_error()
    sys.exit(code)


if __name__ == "__main__":
    main()
