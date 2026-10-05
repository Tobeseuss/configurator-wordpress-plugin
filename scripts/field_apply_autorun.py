#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Autonomous field-apply finisher.

GitHub's issue-comment LIST is currently serving stale snapshots (abuse-mode
cache): comments created after ~22:03Z (incl. the queued run074-write job and
the agent's own results) are created OK (direct GET 200) but not listed.
The v0.7.4 agent on the user's PC polls that same list, so as soon as the
cache catches up it will execute the already-queued job by itself.

This script (run in background from the sandbox):
  1. polls the exact list query the agent uses until it catches up (<=90 min)
  2. waits for the run074-write result (agent executes within ~5s of visibility)
  3. posts the launch jobs (clear old log + detached Start-Process)
  4. polls apply.log until APPLY-RESULT (<=25 min)
  5. writes the verdict to /home/z/my-project/field_apply_result.json
"""
import json
import sys
import time
import urllib.request

sys.path.insert(0, "/home/z/my-project/configurator-wordpress-plugin/scripts")
import cfgctl  # noqa: E402
from field_ops_074 import post_job  # noqa: E402

REPO = "Tobeseuss/configurator-wordpress-plugin"
TARGET = 6004002961          # run074-write job comment (queued before the freeze)
KNOWN_MAX = 6003987924       # last comment reliably listed so far
OLD_WORK = r"C:\Users\Admin\Desktop\configurator-agent-v0.7.3\work"
RESULT_FILE = "/home/z/my-project/field_apply_result.json"
LOG = "/home/z/my-project/field_apply_autorun.log"


def note(msg):
    line = "{} {}".format(time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def list_newest():
    data = cfgctl.api("GET", "/repos/{}/issues/4/comments?per_page=100&sort=created&direction=desc".format(REPO))
    return data if isinstance(data, list) else []


def phase1_wait_visibility():
    t0 = time.time()
    while time.time() - t0 < 5400:
        try:
            cs = list_newest()
            ids = [c["id"] for c in cs]
            newest = max(ids) if ids else 0
            note("visibility poll: newest={} target_listed={}".format(newest, TARGET in ids))
            if newest > KNOWN_MAX:
                return True
        except Exception as e:
            note("visibility poll error: {}".format(e))
        time.sleep(60)
    return False


def phase2_wait_result(jid, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            for c in cfgctl.comments(cfgctl.issue_number(), asc=False):
                kind, payload = cfgctl.parse(c)
                if kind == "!result" and payload.get("id") == jid:
                    return payload
        except Exception as e:
            note("result poll error: {}".format(e))
        time.sleep(8)
    return None


def main():
    verdict = {"ok": False, "stage": "init", "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        note("=== phase 1: waiting for GitHub list cache to catch up ===")
        if not phase1_wait_visibility():
            verdict.update({"stage": "visibility_timeout", "error": "list stayed stale >90min"})
            raise RuntimeError(verdict["error"])
        note("=== list caught up — phase 2: wait for run074-write execution ===")
        res = phase2_wait_result("run074-write", 300)
        if not res or not res.get("ok"):
            verdict.update({"stage": "runner_write", "error": str(res and res.get("error"))})
            raise RuntimeError("runner write failed")
        note("runner written: {} bytes".format((res.get("data") or {}).get("size")))

        note("=== phase 3: launch detached apply ===")
        res = post_job(cfgctl.issue_number(), "shell.run",
                       {"cmd": "if exist {}\\apply.log del {}\\apply.log".format(OLD_WORK, OLD_WORK)},
                       "autorun-clearlog", timeout=60)
        note("clearlog: {}".format(json.dumps((res or {}).get("data"), ensure_ascii=False)[:200]))
        launch = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"Start-Process -FilePath 'cmd.exe' "
                  "-ArgumentList '/c','{0}\\run_apply.cmd' -WorkingDirectory '{0}' -WindowStyle Hidden\"".format(OLD_WORK))
        res = post_job(cfgctl.issue_number(), "shell.run", {"cmd": launch}, "autorun-launch", timeout=90)
        if not res or not res.get("ok"):
            verdict.update({"stage": "launch", "error": str(res and res.get("error"))})
            raise RuntimeError("launch failed")
        note("launched: {}".format(json.dumps((res.get("data") or {}), ensure_ascii=False)[:200]))

        note("=== phase 4: poll apply.log ===")
        t0 = time.time()
        final = None
        while time.time() - t0 < 1500:
            time.sleep(45)
            res = post_job(cfgctl.issue_number(), "file.read",
                           {"path": OLD_WORK + r"\\apply.log", "max_bytes": 60000},
                           "autorun-poll-{}".format(int(time.time())), timeout=60)
            if not res or not res.get("ok"):
                note("log poll: no result yet (job may still run)")
                continue
            text = (res.get("data") or {}).get("text") or ""
            tail = [ln for ln in text.splitlines() if ln.strip()][-6:]
            note("log tail: {}".format(" | ".join(t[-90:] for t in tail)))
            for ln in text.splitlines():
                if ln.startswith("APPLY-RESULT "):
                    final = ln[len("APPLY-RESULT "):]
                    break
            if final:
                break
        if not final:
            verdict.update({"stage": "apply_timeout", "error": "no APPLY-RESULT in 25min"})
            raise RuntimeError(verdict["error"])
        note("FINAL: " + final)
        verdict = json.loads(final)
        verdict["stage"] = "apply_done"
    except Exception as e:
        note("FATAL: {}".format(e))
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(verdict, f, ensure_ascii=False, indent=2)
    note("verdict written: {}".format(json.dumps(verdict, ensure_ascii=False)[:400]))


if __name__ == "__main__":
    main()
