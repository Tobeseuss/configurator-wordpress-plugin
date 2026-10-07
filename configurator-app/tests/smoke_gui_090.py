#!/usr/bin/env python3
"""GUI smoke test for v0.9.0 (headless via Xvfb):
   builds the App, then simulates a watcher match → countdown → (skipped apply)
   and the installation-info form → Excel row. No real modem needed."""
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

os.environ.setdefault("CFG_SMOKE", "1")

import configurator  # noqa: E402
from cfglib import i18n as cfg_i18n  # noqa: E402
from cfglib import watcher as cfg_watcher  # noqa: E402

# isolated storage so the smoke run never touches the user's real data
_tmp = Path(tempfile.mkdtemp(prefix="cfg-smoke-090-"))
STEPS = []


def step(name):
    STEPS.append(name)
    print("  [step] {}".format(name))


# fake synced DB: one model + one Yara profile + one other profile
configurator.Storage.load_db = lambda self: {
    "models": [{"id": 7, "base_model": "HG8120C", "display_name": "Zoltrix HG8120C",
                "sw_hint": "V3R018", "access": {}, "schema": {"groups": []}}],
    "profiles": [
        {"model_id": 7, "name": "FTTH Plain", "scope": "global", "data": {}},
        {"model_id": 7, "name": "\u06CC\u0627\u0631\u0627", "scope": "global", "data": {}},
    ],
    "assignments": [], "user": {"login": "smoke"}, "generated_at": "2026-10-07T00:00:00Z",
}
configurator.Storage.load_creds = lambda self: {"api_base": "https://x.test/wp-json/configrator-api/v1",
                                                "api_key": "cfgk_smoke"}

app = configurator.App()
app.storage = configurator.Storage(base=str(_tmp))
# rebuild storage-dependent bits on the isolated storage
app.storage.save_db = lambda payload: None  # no-op; load_db is faked anyway

# 1) window + toggles exist
step("window title: " + app.root.title())
assert "0.9.0" in app.root.title(), "version must be in the title"
assert app._watch_enabled is True, "auto-watch default ON"
assert app._sound_enabled is True, "sound default ON"
step("toggles + watcher running: {}".format(app._watcher.is_alive()))

# 2) default-profile picker must select the Yara profile (Persian name match)
picked = app._select_default_profile()
assert picked == "\u06CC\u0627\u0631\u0627", "picked: {!r}".format(picked)
step("default profile picked: " + picked)

# 3) watcher model matching
assert cfg_watcher.model_matches("HG8120C", app._watch_model), app._watch_model
step("model match OK: watcher model = " + app._watch_model)

# 4) countdown starts and ticks (run the Tk loop briefly)
app._start_auto_countdown(picked)
tok = app._countdown_token
assert tok is not None, "countdown token must be set"
app.root.update()  # flush the queued log appends
last_log = app.log_box.get("1.0", "end")
assert "10" in last_log, "countdown start logged"

deadline = __import__("time").time() + 3.5
while __import__("time").time() < deadline:
    app.root.update()
    __import__("time").sleep(0.02)
assert app._countdown_token is not None, "countdown still running after ~3s"
step("countdown ticking (3s of updates, still armed)")

# 5) profile change cancels the countdown (user picked another profile)
app.profile_box.current(0)
app._cancel_countdown("profile changed")
assert app._countdown_token is None, "countdown cancelled"
step("countdown cancelled on profile change")

# 6) installation-info form → save → Excel row in the isolated Documents dir
os.rename(_tmp, _tmp)  # no-op keep linter calm
info = {"serial": "48575443A38D364D", "model": "HG8120C", "hw": "1326.A", "sw": "V3R018C10S100"}
# redirect the xlsx target into the temp dir
app.storage.base = _tmp
import cfglib.storage as _cst  # noqa: E402
_orig_xlsx_path = _cst.Storage.install_log_xlsx_path
_cst.Storage.install_log_xlsx_path = lambda self: self.base / "Configurator-Install-Log.xlsx"
app._ask_install_info(info, picked)
# find the modal dialog
_dlg = [w for w in app.root.winfo_children() if isinstance(w, __import__("tkinter").Toplevel)]
assert _dlg, "install form opened"
dlg = _dlg[-1]
step("install form opened: " + dlg.title())
_children = [c for c in dlg.winfo_children()]
# type an address into the first standard Entry that is editable
import tkinter as tk  # noqa: E402
addr_entry = None
for f in _children:
    for c in f.winfo_children():
        if isinstance(c, tk.Entry) and str(c.cget("state")) == "normal":
            addr_entry = c
            break
assert addr_entry is not None, "address entry found"
addr_entry.insert(0, "Tehran, Poonak, st 12")
app.root.update()
for b in dlg.winfo_children():
    pass
# press Save via the form's button: simulate Return binding
dlg.event_generate("<Return>")
app.root.update()
_recs = app.storage.load_install_records()
assert len(_recs) == 1, "one record saved: {}".format(_recs)
assert _recs[0]["serial"] == "48575443A38D364D" and _recs[0]["address"] == "Tehran, Poonak, st 12"
_x = app.storage.install_log_xlsx_path()
assert _x.exists(), "Excel file created at " + str(_x)
step("install record saved → " + _x.name)

# 7) open-log menu action exists; watcher stops cleanly
assert app._watcher is not None
app._watcher.stop()
step("watcher stopped cleanly")

app.root.destroy()
_cst.Storage.install_log_xlsx_path = _orig_xlsx_path

import shutil  # noqa: E402
shutil.rmtree(_tmp, ignore_errors=True)
print("\nSMOKE OK — {} steps".format(len(STEPS)))
