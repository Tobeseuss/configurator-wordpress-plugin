#!/usr/bin/env python3
"""GUI smoke test for v0.15.0 (headless via Xvfb):
   the 4th model HG8585L joins the family — baseline map carries four models,
   the batch template ships ONE FILLED sample row per model, no-WiFi models
   omit WiFi columns, and the Yara sample recipe carries voice/tr069."""
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

os.environ.setdefault("CFG_SMOKE", "1")

import configurator  # noqa: E402
from cfglib import engine as cfg_engine  # noqa: E402
from cfglib.batch import write_template, BatchFile, field_headers  # noqa: E402
from cfglib.xlsx import read_xlsx  # noqa: E402

_tmp = Path(tempfile.mkdtemp(prefix="cfg-smoke-0140-"))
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
    {"id": "voice", "title": "Voice", "field_types": {"proxy_port": "number", "enable": "bool"},
     "map": {"proxy": "proxy", "proxy_port": "proxy_port", "enable": "enable"},
     "fields": [{"id": "proxy", "label": "SIP proxy", "type": "text", "value": ""},
                {"id": "proxy_port", "label": "proxy port", "type": "number", "value": "5060"},
                {"id": "enable", "label": "line enable", "type": "bool", "value": "1"}]},
    {"id": "lan", "title": "LAN", "map": {"lan_ip": "lan_ip"},
     "fields": [{"id": "lan_ip", "label": "LAN IP", "type": "text", "value": "192.168.100.1"}]},
    {"id": "system", "title": "System", "field_types": {"upnp_enable": "bool"},
     "map": {"upnp_enable": "upnp_enable"},
     "fields": [{"id": "upnp_enable", "label": "UPnP", "type": "bool", "value": "0"}]},
]}

configurator.Storage.load_db = lambda self: {
    "models": [
        {"id": 7, "base_model": "ZG1200-E1", "display_name": "Internet Box ZG1200-E1",
         "sw_hint": "V3R017", "access": {}, "schema": SCHEMA},
        {"id": 8, "base_model": "NZT-8120C", "display_name": "NZT 8120C (Internet Box)",
         "sw_hint": "V3R017", "access": {}, "schema": SCHEMA},
        {"id": 9, "base_model": "HG8585L", "display_name": "Huawei HG8585L (Internet Box)",
         "sw_hint": "V3R017", "access": {}, "schema": SCHEMA},
    ],
    "profiles": [
        {"model_id": 8, "name": "FTTH Plain", "scope": "global", "data": {}},
        {"model_id": 9, "name": "\u06CC\u0627\u0631\u0627", "scope": "global", "is_default": 1,
         "data": {"tr069.url": "http://yaraacs.tci.ir:7547", "tr069.enable": "1",
                  "wan_internet.ppp_user": "yaraacs@acs",
                  "voice.proxy": "10.123.101.84", "voice.proxy_port": "5060",
                  "voice.enable": "1", "lan.lan_ip": "192.168.100.1"}},
    ],
    "assignments": [], "user": {"login": "smoke"}, "generated_at": "2026-10-08T00:00:00Z",
}
configurator.Storage.load_creds = lambda self: {"api_base": "https://x.test/wp-json/configrator-api/v1",
                                                "api_key": "cfgk_smoke"}

app = configurator.App()
app.storage = configurator.Storage(base=str(_tmp))

# 1) window + version
step("window title: " + app.root.title())
assert "Configurator" in app.root.title(), "app window built (version-agnostic since 0.16.3)"
step("window built with v0.16.1")

# 2) engine baseline map now carries all FOUR models
bl = cfg_engine.Engine.BASELINES
assert bl.get("NZT-8120C") == "nzt8120c_v3r017.xml.gz", bl
assert bl.get("ZG1200-E1") == "zg1200e1_v3r017.xml.gz", bl
assert bl.get("HG8120C") == "hg8120c_v3r018.xml.gz", bl
assert bl.get("HG8585L") == "hg8585l_v3r017.xml.gz", bl
step("engine baseline map OK (4 models)")

# 3) template via the GUI path (models WITH profiles) → Yara-filled sample rows
models = [app._model_with_profiles(m) for m in app.storage.load_db()["models"]]
headers = field_headers(models)
assert "voice.proxy" in headers and "lan.lan_ip" in headers, headers
tpl_path = _tmp / "Batch-Template.xlsx"
write_template(tpl_path, models)
_name, rows = read_xlsx(tpl_path)
idx = {h: i for i, h in enumerate(rows[0])}
n_models = len(models)
assert len(rows) == 1 + n_models, "one sample row per model expected"
for r in rows[1:]:
    assert r[idx["status"]].startswith("sample"), r[idx["status"]]
yara_row = next(r for r in rows[1:] if r[idx["profile"]] == "\u06CC\u0627\u0631\u0627")
assert yara_row[idx["model"]] == "Huawei HG8585L (Internet Box)"
assert yara_row[idx["tr069.url"]] == "http://yaraacs.tci.ir:7547"
assert yara_row[idx["wan_internet.ppp_user"]] == "yaraacs@acs"
assert yara_row[idx["voice.proxy"]] == "10.123.101.84"
step("template: {} rows incl. HG8585L Yara sample (status=sample, profile set)".format(n_models))

# 4) samples are NOT in the auto queue; clearing the status cell arms one
bf = BatchFile(tpl_path)
assert len(bf.rows) == n_models and bf.pending() == [], bf.pending()
bf.rows[2]["status"] = ""   # the یارا sample (HG8585L row) → operator takes it
bf.save()
bf2 = BatchFile(tpl_path)
assert len(bf2.pending()) == 1 and bf2.next_pending()["__rowno"] == 4
step("queue: samples skipped, cleared sample becomes the live pending row")

# 5) a cleared sample row converts to a full Yara recipe (voice flows through)
recipe, notes = bf2.recipe_for(models[2], bf2.pending()[0])
assert recipe.get("acs_url") == "http://yaraacs.tci.ir:7547", recipe
assert recipe.get("voice", {}).get("proxy") == "10.123.101.84", recipe
assert recipe.get("voice", {}).get("proxy_port") == 5060
assert recipe.get("wans") and recipe["wans"][0].get("partial") is True
step("cleared HG8585L sample row → full Yara recipe (tr069 + voice + partial WAN)")

# 6) a filled row converts to a recipe (manual-row path still fine)
row = dict.fromkeys(bf2.headers, "")
row.update({"profile": "FTTH Plain", "voice.proxy": "10.123.101.84", "voice.proxy_port": "5060",
            "voice.enable": "1", "lan.lan_ip": "192.168.100.1"})
recipe2, _ = bf2.recipe_for(models[0], row)
assert recipe2.get("voice", {}).get("proxy") == "10.123.101.84", recipe2
step("manual row → recipe conversion still OK")

# 7) backups + profiles windows still open (regression)
try:
    app._open_backups()
    app.root.update()
    for w in app.root.winfo_children():
        if isinstance(w, configurator.tk.Toplevel):
            w.destroy()
    step("backups window opens")
except Exception as e:  # noqa: BLE001
    raise AssertionError("backups window: {}".format(e))

# 8) watcher/model state mirrors still fine
app._refresh_watch_mirror() if hasattr(app, "_refresh_watch_mirror") else None
assert app.current_model() is not None
step("model state mirror OK")

print("\nSMOKE 0.16.0: {} steps OK".format(len(STEPS)))
app.root.destroy()
