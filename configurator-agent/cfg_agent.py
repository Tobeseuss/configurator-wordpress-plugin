#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cfg-agent — Configrator Dev Bridge (پل توسعه)

برنامه‌ای پایتونی (فقط کتابخانه استاندارد) که در زمان توسعه روی سیستمِ متصل به
مودم اجرا می‌شود و فرمان‌های اپراتور (تلنت/HTTP/TFTP/shell/file/...) را محلی
اجرا و نتیجه را به صف برمی‌گرداند. صف می‌تواند GitHub Issues ریپوی خصوصی باشد
(پیش‌فرض توسعه) یا REST پلاگین Configrator (استقرار واقعی).

Usage:
    python cfg_agent.py                       # اجرا با agent.json (یا ویزارد ساخت)
    python cfg_agent.py --once                # فقط یک چرخه poll/اجرا/ارسال
    python cfg_agent.py --selftest            # تست سلامت داخلی بدون شبکه
    python cfg_agent.py --interval 10         # تغییر فاصله poll (ثانیه)

خاموش کردن: Ctrl+C  (ایجنت با پیام مناسب خارج می‌شود)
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

DEFAULT_CONFIG = {
    "transport": "github",
    "agent_id": "",
    "github": {"repo": "Tobeseuss/configurator-wordpress-plugin", "token": ""},
    "http": {"connection_code": "", "api_base": "", "key": "", "insecure": False},
    "modem": {
        "host": "192.168.100.1", "telnet_port": 23,
        "telnet_user": "root", "telnet_pass": "admin", "su_pass": "",
        "http_port": 80, "tftp_port": 1069,
    },
    "allow_shell": True,
    "poll_interval": 5,
    "heartbeat_interval": 120,
    "max_result_chars": 45000,
    "workdir": "work",
    "log_file": "agent.log",
}

STATE_FILE = "agent_state.json"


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


def wizard(path):
    """Interactively create agent.json (Windows-friendly)."""
    print("=== ساخت فایل تنظیمات cfg-agent ({}) ===".format(path))
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    t = ""
    while t not in ("github", "http"):
        t = input("ترنسپورت — github (پیش‌فرض توسعه) یا http (سایت واقعی) [github]: ").strip().lower() or "github"
    cfg["transport"] = t
    if t == "github":
        cfg["github"]["repo"] = input("ریپوی خصوصی [{}]: ".format(cfg["github"]["repo"])).strip() or cfg["github"]["repo"]
        cfg["github"]["token"] = input("توکن گیت‌هاب (Issues+Contents روی همان ریپو): ").strip()
    else:
        code = input("کد اتصال (api_base#key — از پنل Configrator): ").strip()
        base, key = parse_connection_code(code)
        cfg["http"]["api_base"], cfg["http"]["key"] = base, key
        cfg["http"]["connection_code"] = code
    cfg["modem"]["host"] = input("IP مودم [{}]: ".format(cfg["modem"]["host"])).strip() or cfg["modem"]["host"]
    cfg["modem"]["telnet_user"] = input("کاربر تلنت مودم [{}]: ".format(cfg["modem"]["telnet_user"])).strip() or cfg["modem"]["telnet_user"]
    cfg["modem"]["telnet_pass"] = input("رمز تلنت مودم [{}]: ".format(cfg["modem"]["telnet_pass"])).strip() or cfg["modem"]["telnet_pass"]
    if not cfg["agent_id"]:
        cfg["agent_id"] = "{}-{}".format(socket.gethostname().lower(), AGENT_VERSION)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print("ذخیره شد: {}\n⚠ این فایل شامل توکن/رمز است — آن را کامیت یا به‌اشتراک نگذارید.".format(path))
    return cfg


class Agent(object):
    def __init__(self, cfg, log):
        self.cfg = cfg
        self.log = log
        self.agent_id = cfg.get("agent_id") or "{}-{}".format(socket.gethostname().lower(), AGENT_VERSION)
        self.workdir = os.path.join(BASE, cfg.get("workdir") or "work")
        os.makedirs(self.workdir, exist_ok=True)
        self.ctx = Ctx(self.workdir, cfg, cfg.get("allow_shell", True), log)
        self.state_path = os.path.join(BASE, STATE_FILE)
        self.pending_results = []
        self.last_heartbeat = 0.0
        self.started = time.time()
        self.jobs_done = 0
        self.transport = self._make_transport()

    def _make_transport(self):
        t = self.cfg.get("transport", "github")
        if t == "github":
            gh = self.cfg.get("github") or {}
            if not gh.get("token"):
                raise SystemExit("خطا: github.token در agent.json خالی است (یا ویزارد را اجرا کنید: python cfg_agent.py --config agent.json)")
            q = GitHubQueue(gh.get("repo"), gh["token"], self.state_path, self.log, self.cfg.get("poll_interval", 5))
            q.me()
            q.ensure_issue()
            return q
        h = self.cfg.get("http") or {}
        base, key = h.get("api_base"), h.get("key")
        if not base or not key:
            base, key = parse_connection_code(h.get("connection_code", ""))
        return HttpQueue(base, key, self.agent_id, AGENT_VERSION, self.log, h.get("insecure", False))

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
                "pending": len(self.pending_results), "allow_shell": self.ctx.allow_shell}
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
                self.run_one(job, source="http")
        self.flush_results()
        self.heartbeat()

    def loop(self):
        interval = max(2, int(self.cfg.get("poll_interval", 5)))
        backoff = interval
        self.log.info("=== cfg-agent v%s | transport=%s | agent_id=%s | workdir=%s | shell=%s ===",
                      AGENT_VERSION, self.cfg.get("transport"), self.agent_id, self.workdir, self.ctx.allow_shell)
        self.log.info("handlers: %s", ", ".join(sorted(HANDLERS)))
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
            time.sleep(interval)


def selftest():
    print("cfg-agent selftest — v{}".format(AGENT_VERSION))
    print("python:", sys.version.split()[0], "| handlers:", len(HANDLERS))
    ok = True
    for name in ("sys.info", "tcp.check", "telnet.run", "http.request", "shell.run",
                 "file.read", "file.write", "file.list", "tftp.recv", "tftp.send", "ping", "log.tail"):
        present = name in HANDLERS
        ok &= present
        print("  [{}] handler {}".format("PASS" if present else "FAIL", name))
    from agentlib.telnet import TelnetClient  # noqa: F401
    from agentlib.tftp import TftpServer  # noqa: F401
    print("  [PASS] vendored telnet/tftp modules import")
    print("selftest:", "OK" if ok else "FAILED")
    return 0 if ok else 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Configrator Dev Bridge agent")
    ap.add_argument("--config", default=os.path.join(BASE, "agent.json"))
    ap.add_argument("--once", action="store_true", help="one poll cycle and exit")
    ap.add_argument("--interval", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(selftest())

    if not os.path.exists(args.config):
        if sys.stdin is None or not sys.stdin.isatty():
            print("خطا: فایل تنظیمات یافت نشد: {}\n(نمونه: config.example.json را به agent.json تغییرنام دهید و توکن را وارد کنید)".format(args.config))
            sys.exit(2)
        cfg = wizard(args.config)
    else:
        cfg = load_config(args.config)

    log = setup_logging(cfg.get("log_file"))
    if args.interval:
        cfg["poll_interval"] = args.interval
    agent = Agent(cfg, log)

    print("=" * 64)
    print("cfg-agent v{} — پل توسعه Configrator".format(AGENT_VERSION))
    print("  transport : {}".format(cfg.get("transport")))
    print("  agent_id  : {}".format(agent.agent_id))
    print("  workdir   : {}".format(agent.workdir))
    if cfg.get("allow_shell"):
        print("  ⚠ allow_shell=1 — اپراتور می‌تواند فرمان shell روی این سیستم اجرا کند!")
    print("  خروج: Ctrl+C")
    print("=" * 64)

    if args.once:
        try:
            agent.poll_once()
        except (GitHubError, HttpQueueError) as e:
            log.warning("cycle failed: %s", e)
            sys.exit(1)
        print("one cycle done (jobs executed this cycle: {})".format(agent.jobs_done))
        return
    try:
        agent.loop()
    except KeyboardInterrupt:
        log.info("stop requested (Ctrl+C) — exiting")
        print("\nخروج. صف نتیجه خالی: {} آیتم باقی مانده".format(len(agent.pending_results)))


if __name__ == "__main__":
    main()
