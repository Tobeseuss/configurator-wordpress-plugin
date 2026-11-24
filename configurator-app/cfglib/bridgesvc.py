"""Embedded dev-bridge service (v0.17.0) — the standalone agent, MERGED.

Historically the operator had to keep TWO programs open on the PC next to
the modem: the desktop app (profiles/apply) AND cfg_agent.py (the bridge
that let the site's Dev-Bridge panel / the AI operator run diagnostic jobs
remotely). v0.17.0 merges them: the app itself polls the same bridge queue
in a daemon thread and executes the SAME job set (agentlib.jobs — telnet /
http / tftp / shell / file / py.exec / screen.shot / ...), so one program
is enough.

Identity: every system reports its stable machine ID (cfglib.machine) as
agent_id, so multiple PCs can share one API key and the operator can target
a job at exactly one system ("run this on M-...").

Config resolution (first match wins):
  1. ~/.configurator/bridge.json      (explicit: {enabled, connection_code,
                                       poll_interval})
  2. the app's own saved credentials  (~/.configurator/credentials.json —
                                       the SAME key the GUI already uses;
                                       no second key to manage)
  3. agent.json next to the app or in ../configurator-agent/ (one-time seed
                                       for PCs that already ran the
                                       standalone agent)

Runs only when the GUI app runs — closing the window stops the service.
"""
import json
import os
import sys
import threading
import time
import traceback

from .machine import machine_id

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

BRIDGE_FILE = "bridge.json"


# ------------------------------------------------------------- settings --
def _home_cfg_dir(base=None):
    if base:
        d = os.path.join(str(base))
    else:
        d = os.path.join(os.path.expanduser("~"), ".configurator")
    os.makedirs(d, exist_ok=True)
    return d


def load_bridge_settings(storage_base=None):
    """Resolve the bridge configuration; returns a dict:
    {enabled, connection_code, api_base, key, poll_interval, source} or None."""
    d = _home_cfg_dir(storage_base)

    # 1) explicit bridge.json
    try:
        p = os.path.join(d, BRIDGE_FILE)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                raw = json.load(f)
            code = str(raw.get("connection_code") or "")
            base = key = ""
            if code and "#" in code:
                base, _, key = code.partition("#")
                base, key = base.strip().rstrip("/"), key.strip()
            return {"enabled": bool(raw.get("enabled", True)),
                    "connection_code": code,
                    "api_base": base or str(raw.get("api_base") or "").rstrip("/"),
                    "key": key or str(raw.get("key") or ""),
                    "poll_interval": int(raw.get("poll_interval") or 5),
                    "source": "bridge.json"}
    except Exception:  # noqa: BLE001 — fall through to credentials
        pass

    # 2) the app's own credentials (same key as the GUI — merged keychain)
    try:
        p = os.path.join(d, "credentials.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                creds = json.load(f)
            base, key = str(creds.get("api_base") or "").rstrip("/"), str(creds.get("api_key") or "")
            if base and key:
                return {"enabled": True, "connection_code": base + "#" + key,
                        "api_base": base, "key": key,
                        "poll_interval": 5, "source": "credentials.json"}
    except Exception:  # noqa: BLE001
        pass

    # 3) seed from a standalone-agent config next to the app (one-time merge)
    for cand in (os.path.join(APP_ROOT, "agent.json"),
                 os.path.join(os.path.dirname(APP_ROOT), "configurator-agent", "agent.json")):
        try:
            if os.path.exists(cand):
                with open(cand, "r", encoding="utf-8") as f:
                    aj = json.load(f)
                h = aj.get("http") or {}
                code = str(h.get("connection_code") or "")
                base, key = str(h.get("api_base") or "").rstrip("/"), str(h.get("key") or "")
                if (not base or not key) and code and "#" in code:
                    base, _, key = code.partition("#")
                    base, key = base.strip().rstrip("/"), key.strip()
                if base and key:
                    st = {"enabled": True, "connection_code": base + "#" + key,
                          "api_base": base, "key": key,
                          "poll_interval": int(aj.get("poll_interval") or 5),
                          "source": "agent.json:" + os.path.basename(cand)}
                    save_bridge_settings(st, storage_base)  # persist the seed
                    return st
        except Exception:  # noqa: BLE001
            continue
    return None


def save_bridge_settings(st, storage_base=None):
    d = _home_cfg_dir(storage_base)
    p = os.path.join(d, BRIDGE_FILE)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"enabled": bool(st.get("enabled", True)),
                   "connection_code": st.get("connection_code") or "",
                   "poll_interval": int(st.get("poll_interval") or 5)}, f, indent=1)
    return p


# --------------------------------------------------------------- service --
class EmbeddedBridge(threading.Thread):
    """Daemon-thread twin of cfg_agent.Agent: poll → run jobs → submit."""

    def __init__(self, st, log_cb=None, storage_base=None, app_version="0.20.1"):
        super().__init__(daemon=True, name="embedded-bridge")
        self.st = st
        self.log_cb = log_cb or (lambda m: None)
        self.storage_base = storage_base
        self.app_version = app_version
        self.mid = machine_id()
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self.state = "starting"
        self.last_poll = ""
        self.last_error = ""
        self.jobs_done = 0
        self.notes = []
        self._queue = None
        self._ctx = None

    # ---- logging ----
    def _log(self, msg):
        try:
            self.log_cb("[bridge] " + str(msg))
        except Exception:  # noqa: BLE001
            pass

    def _note(self, text):
        if text not in self.notes:
            self.notes.append(text)
        self._log("⚠ " + text)

    # ---- engine bootstrap (lazy; agentlib ships inside the app) ----
    def _boot(self):
        if self._queue is not None:
            return True
        try:
            from agentlib import AGENT_VERSION  # noqa: F401
            from agentlib.httpqueue import HttpQueue, HttpQueueError  # noqa: F401
            from agentlib.jobs import Ctx
            import logging

            workdir = os.path.join(_home_cfg_dir(self.storage_base), "agent-work")
            os.makedirs(workdir, exist_ok=True)
            jlog = logging.getLogger("embedded-bridge")
            jlog.setLevel(logging.INFO)
            if not jlog.handlers:
                try:
                    fh = logging.FileHandler(os.path.join(workdir, "bridge.log"), encoding="utf-8")
                    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
                    jlog.addHandler(fh)
                except OSError:
                    pass
            cfg = {"modem": {"host": "192.168.100.1", "telnet_port": 23,
                             "telnet_user": "root", "telnet_pass": "admin",
                             "su_pass": "", "http_port": 80, "tftp_port": 1069},
                   "allow_shell": True, "allow_outside_paths": True,
                   "max_result_chars": 45000}
            self._ctx = Ctx(workdir, cfg, True, self._log, allow_outside=True)
            self._queue = HttpQueue(self.st["api_base"], self.st["key"], self.mid,
                                    self.app_version, self._log,
                                    insecure=False)
            return True
        except Exception as e:  # noqa: BLE001
            self.state = "error"
            self.last_error = "bridge bootstrap failed: {}".format(e)
            self._log(self.last_error)
            return False

    # ---- job runner (same shape as cfg_agent.Agent.run_one) ----
    def _run_job(self, job):
        from agentlib.jobs import run_job, truncate_result
        jid = str(job.get("id", "job-{}".format(int(time.time() * 1000))))
        jtype = str(job.get("type", ""))
        params = job.get("params") or {}
        # v0.17.0 targeting: a job addressed to ANOTHER machine is skipped.
        target = str((job.get("target") or params.get("__target") or "")).strip()
        if target and target != self.mid:
            self._log("job {} is for {} — skipping (this is {})".format(jid, target, self.mid))
            return {"id": jid, "type": jtype, "ok": True, "data": {"skipped": "targeted to " + target},
                    "error": "", "duration_ms": 0, "agent": self.mid,
                    "version": self.app_version, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        timeout = float(job.get("timeout", 120))
        self._log("job {} [{}] timeout={}s".format(jid, jtype, timeout))
        t0 = time.time()
        box = {}

        def worker():
            box["res"] = run_job(jtype, params, self._ctx)

        th = threading.Thread(target=worker, daemon=True)
        th.start()
        th.join(timeout + 15)
        if th.is_alive():
            ok, data, error = False, None, "job timeout after {}s".format(timeout)
        elif "res" not in box:
            ok, data, error = False, None, "job crashed without result"
        else:
            ok, data, error = box["res"]
        duration = int((time.time() - t0) * 1000)
        if ok:
            with self._lock:
                self.jobs_done += 1
        self._log("job {} {} in {}ms {}".format(jid, "OK" if ok else "FAIL", duration,
                                                "" if ok else "— " + str(error)[:160]))
        return {"id": jid, "type": jtype, "ok": bool(ok),
                "data": truncate_result(data, 45000) if ok else None,
                "error": error, "duration_ms": duration, "agent": self.mid,
                "version": self.app_version, "at": time.strftime("%Y-%m-%d %H:%M:%S")}

    # ---- thread body ----
    def run(self):
        interval = max(2, int(self.st.get("poll_interval") or 5))
        backoff = interval
        self.state = "running"
        self._log("embedded bridge started — machine {} v{} (source: {})".format(
            self.mid, self.app_version, self.st.get("source")))
        while not self.stop_event.is_set():
            try:
                if self._boot():
                    meta = {"host": os.environ.get("COMPUTERNAME", ""),
                            "mode": "embedded-app", "app_version": self.app_version}
                    jobs = self._queue.poll(limit=5, meta=meta)
                    self.last_poll = time.strftime("%H:%M:%S")
                    self.state = "running"
                    self.last_error = ""
                    for job in jobs:
                        if self.stop_event.is_set():
                            break
                        res = self._run_job(job)
                        try:
                            self._queue.submit([res])
                        except Exception as e:  # noqa: BLE001 — keep polling anyway
                            self._note("submit failed for job {}: {}".format(job.get("id"), e))
                    self._queue.heartbeat({"host": meta["host"], "mode": "embedded-app",
                                           "jobs_done": self.jobs_done})
                    backoff = interval
            except Exception as e:  # noqa: BLE001 — offline is normal
                self.last_error = str(e)[:200]
                self.state = "offline"
                time.sleep(min(backoff, 30))
                backoff = min(60, backoff * 2)
            self.stop_event.wait(interval)
        self.state = "stopped"
        self._log("embedded bridge stopped")

    def stop(self):
        self.stop_event.set()

    def status(self):
        return {"state": self.state, "machine_id": self.mid,
                "last_poll": self.last_poll, "jobs_done": self.jobs_done,
                "error": self.last_error, "notes": list(self.notes),
                "source": self.st.get("source")}
