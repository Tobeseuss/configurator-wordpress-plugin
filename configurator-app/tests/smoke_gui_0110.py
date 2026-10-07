#!/usr/bin/env python3
"""GUI smoke test for v0.11.0 (headless via Xvfb):
   batch template generation → load batch → auto-match takes the next pending
   row → browse/search window → backups window → profiles window.
   No real modem needed."""
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

os.environ.setdefault("CFG_SMOKE", "1")

import configurator  # noqa: E402
from cfglib import i18n as cfg_i18n  # noqa: E402
from cfglib.batch import write_template, BatchFile, field_headers  # noqa: E402

# isolated storage so the smoke run never touches the user's real data
_tmp = Path(tempfile.mkdtemp(prefix="cfg-smoke-0100-"))
STEPS = []


def step(name):
    STEPS.append(name)
    print("  [step] {}".format(name))


SCHEMA = {"groups": [
    {"id": "tr069", "title": "TR-069", "map": {"url": "acs_url", "enable": "acs_enable"},
     "field_types": {"enable": "bool"},
     "fields": [{"id": "url", "label": "ACS URL", "type": "text", "value": ""},
                {"id": "enable", "label": "CWMP", "type": "bool", "value": "1"}]},
    {"id": "wan_internet", "title": "WAN Internet", "service": "INTERNET",
     "fields": [{"id": "ppp_user", "label": "PPPoE user", "type": "text", "value": ""}]},
]}

# fake synced DB: one model + profiles (incl. Persian Yara) — like 090 smoke
configurator.Storage.load_db = lambda self: {
    "models": [{"id": 7, "base_model": "HG8120C", "display_name": "Zoltrix HG8120C",
                "sw_hint": "V3R018", "access": {}, "schema": SCHEMA}],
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

# 1) window + batch row exists
step("window title: " + app.root.title())
assert "0.11.0" in app.root.title(), "version must be in the title"
assert app.batch_lbl.winfo_exists(), "batch label exists"
step("batch row + tool buttons built")

# 2) batch template generation (direct call — no file dialog)
tpl_path = _tmp / "Batch-Template.xlsx"
write_template(tpl_path, configurator.Storage.load_db(None)["models"])
assert tpl_path.exists(), "template written"
bf = BatchFile(tpl_path)
assert "tr069.url" in bf.headers and "wan_internet.ppp_user" in bf.headers
assert len(bf.pending()) == 1  # one example row per model (1 model in the fake DB)
step("template generated: {} columns".format(len(bf.headers)))

# 3) load a real batch file (fill row 1) and check the label
bpath = _tmp / "Job-List.xlsx"
write_template(bpath, configurator.Storage.load_db(None)["models"])
b1 = BatchFile(bpath)
# the job list gets TWO rows (one model in the fake DB → 1 example row; add one more)
b1.rows.append(dict(b1.rows[0], tag="", **{"tr069.url": ""}, serial="", status=""))
b1.rows[1]["__rowno"] = 3
b1.rows[0]["tag"] = "Tehran-01"
b1.rows[0]["address"] = "Tehran, st 1"
b1.rows[0]["tr069.url"] = "http://acs1.test:7547"
b1.rows[1]["tag"] = "Karaj-02"
b1.save()
app._batch = BatchFile(bpath)
app._batch_update_label()
assert "Job-List.xlsx" in app.batch_lbl.cget("text")
step("batch loaded: " + app.batch_lbl.cget("text"))

# 4) watcher match → the next pending row is armed (not the Yara profile)
app.root.update()
app._on_modem_match({"model": "HG8120C", "serial": ""})
app.root.update()
logtxt = app.log_box.get("1.0", "end")
assert "Tehran-01" in logtxt, "next pending row armed"
assert app._countdown_token is not None, "countdown started"
assert app._batch_row is not None and app._batch_row["__rowno"] == 2, "row 2 armed"
app._cancel_countdown(silent=True)
step("auto-match arms the next pending batch row")

# 5) recipe build for the armed row (model schema filter)
recipe, note = app._batch_recipe_or_skip(app.current_model(), app._batch_row)
assert recipe and recipe.get("acs_url") == "http://acs1.test:7547", "row recipe via schema"
assert note is None
step("batch recipe built: " + str({k: v for k, v in recipe.items() if k != 'wans'}))

# 6) browse/search window
app._browse_batch()
import tkinter as tk  # noqa: E402
dlg = [w for w in app.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
step("browse window: " + dlg.title())
# simulate a pick of row 3 (Karaj-02)
app._batch_row = app._batch.rows[1]
dlg.destroy()

# 7) backups window lists the bundles dir (empty state fine)
app._open_backups()
dlg2 = [w for w in app.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
assert "Backups" in dlg2.title()
dlg2.destroy()
step("backups window opens")

# 8) profiles window opens with the model + lists user/global profiles
app._open_profiles()
dlg3 = [w for w in app.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
assert "Profiles" in dlg3.title()
dlg3.destroy()
step("profiles window opens")

# 9) serial-keyed backup naming end-to-end
p = app.storage.save_backup_bundle("192.168.100.1", "HG8120C", None, b"x",
                                   serial="48575443A38D364D")
assert "48575443A38D364D" in p.name
assert app.storage.list_backups()[0]["serial"] == "48575443A38D364D"
step("serial-keyed bundle: " + p.name)

print("\nSMOKE 0.11.0 PASS — {} steps".format(len(STEPS)))
app.root.destroy()
