#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Field ops v0.7.5 — finish the Yara apply on the user's real modem.

GitHub's issue-comment LIST is serving stale snapshots (abuse-mode cache, live
since ~2026-10-05 22:03Z): new jobs are created fine (direct GET 200) but the
agent's poll cannot see them. This watcher:

  0. posts a probe comment — its LISTING is the freshness signal
  1. polls the exact list query the agent uses until the probe is listed
  2. pushes the v0.7.5 payload (engine/storage/configurator/__init__ + the
     bundled HG8120C baseline as base64→decoded by py.exec)
  3. verifies compile + version + baseline ON the user's PC (py.exec)
  4. writes the headless runner + detached launch (old queued run074-write
     job only WRITES the runner — it never launches, so no interference)
  5. polls apply.log for APPLY-RESULT and writes the verdict

Verdict: /home/z/my-project/field_apply_result_075.json
Log:     /home/z/my-project/field_apply_075.log
"""
import base64
import json
import sys
import time

sys.path.insert(0, "/home/z/my-project/configurator-wordpress-plugin/scripts")
import cfgctl  # noqa: E402
import field_ops_074 as F  # noqa: E402 — reuse post_job/chunks_of/FILES/RUNNER

REPO = "Tobeseuss/configurator-wordpress-plugin"
APP = F.APP
WORK = F.WORK
RESULT_FILE = "/home/z/my-project/field_apply_result_075.json"
LOG = "/home/z/my-project/field_apply_075.log"

PAYLOAD_TEXT = [
    (r"{}\cfglib\__init__.py".format(APP), "/home/z/my-project/configurator-wordpress-plugin/configurator-app/cfglib/__init__.py"),
    (r"{}\cfglib\engine.py".format(APP), "/home/z/my-project/configurator-wordpress-plugin/configurator-app/cfglib/engine.py"),
    (r"{}\cfglib\storage.py".format(APP), "/home/z/my-project/configurator-wordpress-plugin/configurator-app/cfglib/storage.py"),
    (r"{}\configurator.py".format(APP), "/home/z/my-project/configurator-wordpress-plugin/configurator-app/configurator.py"),
]
BASELINE_LOCAL = "/home/z/my-project/configurator-wordpress-plugin/configurator-app/cfglib/baselines/hg8120c_v3r018.xml.gz"
BASELINE_B64 = r"{}\cfglib\baselines\_b64.txt".format(APP)
BASELINE_GZ = r"{}\cfglib\baselines\hg8120c_v3r018.xml.gz".format(APP)


def note(msg):
    line = "{} {}".format(time.strftime("%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def finish(ok, stage, extra=None):
    verdict = {"ok": ok, "stage": stage, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if extra:
        verdict.update(extra)
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(verdict, f, ensure_ascii=False, indent=2)
    note("VERDICT: " + json.dumps(verdict, ensure_ascii=False))


def list_newest():
    data = cfgctl.api("GET", "/repos/{}/issues/4/comments?per_page=100&sort=created&direction=desc".format(REPO))
    return data if isinstance(data, list) else []


def post_probe(iss):
    """Create the probe comment and capture its id straight from the POST
    response (the LIST endpoint may be stale while frozen — the id itself is
    reliable via direct GET/201 body)."""
    body = "!probe075-visibility-{}".format(int(time.time()))
    data = cfgctl.api("POST", "/repos/{}/issues/4/comments".format(REPO), body={"body": body})
    pid = (data or {}).get("id")
    note("probe posted id={}".format(pid))
    return pid


def phase1_wait_visible(probe_id, budget_s=6 * 3600):
    t0 = time.time()
    while time.time() - t0 < budget_s:
        try:
            ids = [c["id"] for c in list_newest()]
            note("visibility poll: probe_listed={}".format(probe_id in ids))
            if probe_id in ids:
                return True
        except Exception as e:
            note("visibility poll error: {}".format(e))
        time.sleep(60)
    return False


def push_text_files(iss):
    for idx, (remote, local) in enumerate(PAYLOAD_TEXT, 1):
        text = open(local, encoding="utf-8").read()
        parts = F.chunks_of(text, F.CHUNK)
        for ci, chunk in enumerate(parts):
            jid = "push075-{:02d}c{}".format(idx, ci)
            params = {"path": remote, "text": chunk}
            if ci:
                params["append"] = True
            res = F.post_job(iss, "file.write", params, jid, timeout=120)
            if res is None:
                raise RuntimeError("no result for {}".format(jid))
            if not res.get("ok"):
                raise RuntimeError("{} failed: {}".format(jid, res.get("error")))
            note("ok {} ({} chars)".format(jid, len(chunk)))
            time.sleep(1)


def push_baseline(iss):
    # ensure parent dir exists on the user's PC (file.write may not mkdir)
    res = F.post_job(iss, "py.exec",
                     {"code": "import os; os.makedirs(r'{}\\cfglib\\baselines', exist_ok=True); print('dir-ok')".format(APP)},
                     "push075-mkdir", timeout=60)
    if not res or not res.get("ok"):
        raise RuntimeError("mkdir failed: {}".format(res and res.get("error")))
    b64 = base64.b64encode(open(BASELINE_LOCAL, "rb").read()).decode("ascii")
    for ci in range(0, len(b64), F.CHUNK):
        params = {"path": BASELINE_B64, "text": b64[ci:ci + F.CHUNK]}
        if ci:
            params["append"] = True
        jid = "push075-b64c{}".format(ci // F.CHUNK)
        res = F.post_job(iss, "file.write", params, jid, timeout=120)
        if res is None or not res.get("ok"):
            raise RuntimeError("{} failed: {}".format(jid, res and res.get("error")))
        note("ok {} ({} chars)".format(jid, min(F.CHUNK, len(b64) - ci)))
        time.sleep(1)
    decode_code = (
        "import base64, gzip, os\n"
        "b = open(r'{b64}', 'rb').read()\n"
        "raw = base64.b64decode(b)\n"
        "open(r'{gz}', 'wb').write(raw)\n"
        "os.remove(r'{b64}')\n"
        "x = gzip.decompress(raw).decode('utf-8', 'replace')\n"
        "print('baseline-bytes', len(raw), 'tree', '<InternetGatewayDevice' in x)\n"
    ).format(b64=BASELINE_B64, gz=BASELINE_GZ)
    res = F.post_job(iss, "py.exec", {"code": decode_code, "cwd": APP}, "push075-b64decode", timeout=90)
    out = ((res or {}).get("data") or {}).get("stdout") or ""
    if not res or not res.get("ok") or "tree True" not in out:
        raise RuntimeError("baseline decode failed: {} | {}".format(res and res.get("error"), out))
    note("baseline decoded: " + out.strip())


def verify_push(iss):
    code = (
        "import sys, py_compile\n"
        "APP = r'{app}'\n"
        "sys.path.insert(0, APP)\n"
        "import cfglib, cfglib.engine, cfglib.storage\n"
        "print('version', cfglib.__version__)\n"
        "print('native', hasattr(cfglib.engine, 'NativeConfigError'), hasattr(cfglib.engine.Engine, '_load_baseline'))\n"
        "print('extra', 'extra_files' in cfglib.storage.Storage.save_backup_bundle.__doc__)\n"
        "e = cfglib.engine.Engine('x', {{'access': {{}}}})\n"
        "print('baseline', bool(e._load_baseline('HG8120C')))\n"
        "for f in ('configurator.py', r'cfglib\\engine.py', r'cfglib\\storage.py', r'cfglib\\__init__.py'):\n"
        "    py_compile.compile(APP + '\\\\' + f, doraise=True)\n"
        "print('PUSH075-VERIFY OK')\n"
    ).format(app=APP)
    res = F.post_job(iss, "py.exec", {"code": code, "cwd": APP}, "push075-verify", timeout=120)
    out = ((res or {}).get("data") or {}).get("stdout") or ""
    if not res or not res.get("ok") or "PUSH075-VERIFY OK" not in out:
        raise RuntimeError("verify failed: {} | {}".format(res and res.get("error"), out))
    for ln in out.splitlines():
        note("verify | " + ln)


def launch_apply(iss):
    # runner files (same runner as v0.7.4 — imports the UPDATED app engine)
    res = F.post_job(iss, "file.write", {"path": WORK + r"\apply_yara.py", "text": F.RUNNER}, "run075-write", timeout=120)
    if not res or not res.get("ok"):
        raise RuntimeError("runner write failed: {}".format(res and res.get("error")))
    cmd = "@echo off\r\ncd /d {}\r\npython apply_yara.py > apply.log 2>&1\r\n".format(WORK)
    res = F.post_job(iss, "file.write", {"path": WORK + r"\run_apply.cmd", "text": cmd}, "run075-cmd", timeout=90)
    if not res or not res.get("ok"):
        raise RuntimeError("cmd write failed: {}".format(res and res.get("error")))
    F.post_job(iss, "shell.run", {"cmd": "if exist {0}\\apply.log del {0}\\apply.log".format(WORK)},
               "run075-clearlog", timeout=60)
    launch = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"Start-Process -FilePath 'cmd.exe' "
              "-ArgumentList '/c','{0}\\run_apply.cmd' -WorkingDirectory '{0}' -WindowStyle Hidden\"".format(WORK))
    res = F.post_job(iss, "shell.run", {"cmd": launch}, "run075-launch", timeout=90)
    if not res or not res.get("ok"):
        raise RuntimeError("launch failed: {}".format(res and res.get("error")))
    note("apply launched detached")


def poll_apply_log(iss, budget_s=2100):
    t0 = time.time()
    while time.time() - t0 < budget_s:
        time.sleep(50)
        try:
            res = F.post_job(iss, "file.read",
                             {"path": WORK + r"\apply.log", "max_bytes": 60000},
                             "poll075-{}".format(int(time.time())), timeout=60)
            if not res or not res.get("ok"):
                note("log poll: pending…")
                continue
            text = (res.get("data") or {}).get("text") or ""
            tail = [ln for ln in text.splitlines() if ln.strip()][-6:]
            note("tail | " + " | ".join(t[-110:] for t in tail))
            for ln in text.splitlines():
                if ln.startswith("APPLY-RESULT "):
                    return ln[len("APPLY-RESULT "):]
        except Exception as e:
            note("log poll error: {}".format(e))
    return None


def main():
    iss = cfgctl.issue_number()
    pid = post_probe(iss)
    if not pid:
        finish(False, "probe_create", {"error": "could not create probe comment"})
        return
    note("waiting for GitHub list cache to surface the probe…")
    if not phase1_wait_visible(pid):
        finish(False, "visibility_timeout", {"error": "list stayed stale >6h — user should use the v0.7.5 zip"})
        return
    note("=== list caught up — pushing v0.7.5 payload ===")
    try:
        push_text_files(iss)
        push_baseline(iss)
        verify_push(iss)
        launch_apply(iss)
    except Exception as e:
        finish(False, "push_or_launch", {"error": str(e)})
        return
    note("=== phase 5: polling apply.log ===")
    final = poll_apply_log(iss)
    if final is None:
        finish(False, "apply_timeout", {"error": "no APPLY-RESULT within 35min"})
        return
    try:
        data = json.loads(final)
    except Exception:
        data = {"raw": final}
    finish(bool(data.get("ok")), "apply_result", data)


if __name__ == "__main__":
    main()
