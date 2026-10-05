#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Field ops for v0.7.4: push updated app files to the user's real desktop
through the cfg-agent GitHub queue, verify integrity, and (separately) run
the headless Yara apply on the real modem.

Usage:
  python scripts/field_ops_074.py push      # chunked file.write jobs + verify
  python scripts/field_ops_074.py run       # post runner files + detached launch
  python scripts/field_ops_074.py poll      # tail the remote apply.log
"""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cfgctl  # noqa: E402 — reuse api/post/comments/parse

APP = r"C:\Users\Admin\Desktop\configurator-app"
WORK = r"C:\Users\Admin\Desktop\configurator-agent-v0.7.3\work"
REPO_ROOT = "/home/z/my-project/configurator-wordpress-plugin"
CHUNK = 11000  # chars per comment (lesson 11: >~15KB jobs get spam-filtered)

FILES = [
    (r"{}\cfglib\__init__.py".format(APP), REPO_ROOT + "/configurator-app/cfglib/__init__.py"),
    (r"{}\cfglib\i18n.py".format(APP), REPO_ROOT + "/configurator-app/cfglib/i18n.py"),
    (r"{}\cfglib\engine.py".format(APP), REPO_ROOT + "/configurator-app/cfglib/engine.py"),
    (r"{}\configurator.py".format(APP), REPO_ROOT + "/configurator-app/configurator.py"),
]


def chunks_of(text, size):
    """Split on line boundaries so UTF-8 never breaks mid-character."""
    lines = text.splitlines(keepends=True)
    buf, out = "", []
    for ln in lines:
        if buf and len(buf) + len(ln) > size:
            out.append(buf)
            buf = ln
        else:
            buf += ln
    if buf:
        out.append(buf)
    return out


def post_job(iss, jtype, params, jid, timeout=120, wait=True):
    job = {"id": jid, "type": jtype, "params": params, "timeout": timeout}
    cfgctl.post(iss, "!job " + json.dumps(job, ensure_ascii=False))
    if not wait:
        print("posted:", jid)
        return None
    t0 = time.time()
    while time.time() - t0 < timeout + 45:
        time.sleep(4)
        for c in cfgctl.comments(iss, asc=False):
            kind, payload = cfgctl.parse(c)
            if kind == "!result" and payload.get("id") == jid:
                return payload
    return None


def step_push():
    iss = cfgctl.issue_number()
    for idx, (remote, local) in enumerate(FILES, 1):
        text = open(local, encoding="utf-8").read()
        parts = chunks_of(text, CHUNK)
        for ci, chunk in enumerate(parts):
            jid = "push074-{:02d}{}c{}".format(idx, "", ci)
            params = {"path": remote, "text": chunk}
            if ci:
                params["append"] = True
            res = post_job(iss, "file.write", params, jid)
            if res is None:
                sys.exit("no result for {} — is the agent running?".format(jid))
            if not res.get("ok"):
                sys.exit("FAILED {}: {}".format(jid, res.get("error")))
            print("ok {} ({} bytes written)".format(jid, (res.get("data") or {}).get("size")))
            time.sleep(1)
    # integrity verify in a fresh interpreter on the user's PC
    verify_code = (
        "import sys, py_compile\n"
        "APP = r'%s'\n"
        "sys.path.insert(0, APP)\n"
        "import cfglib, cfglib.engine, cfglib.i18n\n"
        "print('version', cfglib.__version__)\n"
        "print('wait_for_reboot', hasattr(cfglib.engine.Engine, 'wait_for_reboot'))\n"
        "print('firewall', hasattr(cfglib.engine.Engine, 'ensure_firewall_rule'))\n"
        "from cfglib.i18n import _STRINGS\n"
        "print('i18n', 'preparing' in _STRINGS['fa'], 'waiting_reboot_fmt' in _STRINGS['en'])\n"
        "for f in ('configurator.py', r'cfglib\\engine.py', r'cfglib\\i18n.py'):\n"
        "    py_compile.compile(APP + '\\\\' + f, doraise=True)\n"
        "print('PUSH-VERIFY OK')\n" % APP
    )
    res = post_job(iss, "py.exec", {"code": verify_code, "cwd": APP}, "push074-verify", timeout=90)
    if res is None:
        sys.exit("no result for push074-verify")
    print(json.dumps((res.get("data") or {}), ensure_ascii=False, indent=2)[:3000])
    out = ((res.get("data") or {}).get("stdout") or "")
    if not res.get("ok") or "PUSH-VERIFY OK" not in out:
        sys.exit("verify FAILED: " + str(res.get("error")) + out)
    print("=== PUSH v0.7.4 VERIFIED ON USER PC ===")


RUNNER = r'''# -*- coding: utf-8 -*-
"""Headless Yara apply on the REAL modem (v0.7.4 engine) — run via cfg-agent."""
import json, os, socket, sys, time, traceback

APP = r"__APP__"
sys.path.insert(0, APP)
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

from cfglib import engine as E
from cfglib import storage as ST

HOST = "192.168.100.1"


def p(msg):
    print("{}".format(msg), flush=True)


def lan_ip():
    for probe in ((HOST, 53), ("8.8.8.8", 80)):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(probe)
            return s.getsockname()[0]
        except OSError:
            continue
        finally:
            s.close()
    return "192.168.100.2"


def finish(ok, extra=None, err=None):
    out = {"ok": ok, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if extra:
        out.update(extra)
    if err:
        out["error"] = str(err)
    p("APPLY-RESULT " + json.dumps(out, ensure_ascii=False))
    sys.exit(0 if ok else 1)


def main():
    st = ST.Storage()
    db = st.load_db() or {}
    models = db.get("models", [])
    p("[1/6] probing modem " + HOST)
    eng0 = E.Engine(HOST, {}, log_cb=lambda m: p("  | " + str(m)[:200]))
    info = eng0.detect()
    p("  detected: {} / {} / {}".format(info["model"], info["hw"], info["sw"]))
    model = None
    for m in models:
        hay = "{} {} {}".format(m.get("base_model", ""), m.get("display_name", ""), m.get("slug", "")).upper()
        if info["model"] and info["model"].upper() in hay:
            model = m
            break
    if model is None:
        model = next((m for m in models if "HG8120C" in str(m.get("base_model", "")).upper()), models[0] if models else {})
    p("[2/6] model entry: {} (id={})".format(model.get("display_name") or model.get("base_model"), model.get("id")))

    profs = [x for x in (db.get("assignments", []) + db.get("profiles", []))
             if x.get("model_id") == model.get("id")]
    prof = next((x for x in profs if "یارا" in str(x.get("name", "")) or "yara" in str(x.get("name", "")).lower()),
                profs[0] if profs else None)
    if not prof:
        finish(False, err="no profile for this model in local db")
    p("[3/6] profile: {}".format(prof.get("name")))

    recipe = E.recipe_from_profile(model, prof.get("data") or {})
    recipe["fw_backup_enable"] = False
    wp = lan_ip()
    workdir = os.path.join(APP, "tmp-apply")
    os.makedirs(workdir, exist_ok=True)
    eng = E.Engine(HOST, model, log_cb=lambda m: p("  | " + str(m)[:300]))
    p("[4/6] firewall: {} ; wp_ip: {} ; tftp_port: {}".format(eng.ensure_firewall_rule(), wp, eng.tftp_port))
    result = eng.prepare(recipe, wp, workdir)
    for s in result["steps"]:
        p("  • " + s)
    bundle = None
    try:
        gz = open(result["config_gz_path"], "rb").read() if result.get("config_gz_path") else None
        board = None
        if result.get("boardinfo_path"):
            try:
                board = open(result["boardinfo_path"], "rb").read()
            except OSError:
                board = None
        bundle = st.save_backup_bundle(HOST, model.get("base_model", ""), result.get("config_xml"), gz,
                                       boardinfo=board, deviceinfo="{} / {}".format(
                                           (result.get("info") or {}).get("hw", ""), (result.get("info") or {}).get("sw", "")))
        p("  backup bundle: " + str(bundle))
    except Exception as e:
        p("  backup (non-fatal): " + str(e))

    p("[5/6] flashing (reboot)")
    eng.flash()
    back = eng.wait_for_reboot(deadline_s=420, poll_s=10,
                               log_cb=lambda m: p("  waiting… {}s".format(m)))
    if back is None:
        finish(False, err="modem did not come back within 420s", extra={"phase": "wait"})
    p("  modem back after {}s".format(back))
    p("[6/6] verify")
    ver = eng.verify(wp, workdir, recipe)
    p("  TR-069 URL: {}".format((ver.get("tr069") or {}).get("URL")))
    p("  WANs: {}".format(len(ver.get("wans", []))))
    for w in ver.get("wans", []):
        p("   - {}".format(json.dumps(w, ensure_ascii=False)[:220]))
    finish(True, extra={"elapsed_back_s": back, "tr069": (ver.get("tr069") or {}).get("URL"),
                        "url_ok": ver.get("url_ok"), "wans": len(ver.get("wans", [])),
                        "model": info["model"], "profile": prof.get("name"), "bundle": str(bundle)})


try:
    main()
except SystemExit:
    raise
except Exception as e:
    traceback.print_exc()
    finish(False, err="{}: {}".format(type(e).__name__, e))
'''.replace("__APP__", APP)


def step_run():
    iss = cfgctl.issue_number()
    jid = "run074-write"
    res = post_job(iss, "file.write", {"path": WORK + r"\apply_yara.py", "text": RUNNER}, jid)
    if not res or not res.get("ok"):
        sys.exit("runner write failed: {}".format(res and res.get("error")))
    print("runner written:", (res.get("data") or {}).get("size"), "bytes")
    cmd = "@echo off\r\ncd /d {}\r\npython apply_yara.py > apply.log 2>&1\r\n".format(WORK)
    res = post_job(iss, "file.write", {"path": WORK + r"\run_apply.cmd", "text": cmd}, "run074-cmd")
    if not res or not res.get("ok"):
        sys.exit("cmd write failed: {}".format(res and res.get("error")))
    # clear old log, then launch DETACHED (Start-Process — no pipe inheritance)
    post_job(iss, "shell.run", {"cmd": "if exist {0}\\apply.log del {0}\\apply.log".format(WORK)}, "run074-clearlog")
    launch = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"Start-Process -FilePath 'cmd.exe' "
              "-ArgumentList '/c','{0}\\run_apply.cmd' -WorkingDirectory '{0}' -WindowStyle Hidden\"".format(WORK))
    res = post_job(iss, "shell.run", {"cmd": launch}, "run074-launch", timeout=60)
    if not res or not res.get("ok"):
        sys.exit("launch failed: {}".format(res and res.get("error")))
    print("=== LAUNCHED — poll with: python scripts/field_ops_074.py poll ===")
    print(json.dumps(res.get("data"), ensure_ascii=False)[:500])


def step_poll():
    iss = cfgctl.issue_number()
    res = post_job(iss, "file.read", {"path": WORK + r"\apply.log", "max_bytes": 60000}, "poll074-{}".format(int(time.time())), timeout=60)
    if not res or not res.get("ok"):
        print("log read failed:", res and res.get("error"))
        return
    data = res.get("data") or {}
    text = data.get("text") or ""
    lines = text.splitlines()
    print("\n".join(lines[-45:]))
    for ln in lines:
        if ln.startswith("APPLY-RESULT "):
            print("\n>>> FINAL:", ln[len("APPLY-RESULT "):])


if __name__ == "__main__":
    {"push": step_push, "run": step_run, "poll": step_poll}[sys.argv[1]]()
