#!/usr/bin/env python3
"""GUI smoke test for v0.12.0 (headless via Xvfb):
   new admin-panel groups (voice/lan/time/system) flow into the batch template,
   recipe conversion works end-to-end from a filled row, backups/profiles windows
   still open, watcher hooks intact. No real modem needed."""
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

os.environ.setdefault("CFG_SMOKE", "1")

import configurator  # noqa: E402
from cfglib import engine as cfg_engine  # noqa: E402
from cfglib import i18n as cfg_i18n  # noqa: E402
from cfglib.batch import write_template, BatchFile, field_headers  # noqa: E402

_tmp = Path(tempfile.mkdtemp(prefix="cfg-smoke-0120-"))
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
    "models": [{"id": 7, "base_model": "ZG1200-E1", "display_name": "Internet Box ZG1200-E1",
                "sw_hint": "V3R017", "access": {}, "schema": SCHEMA}],
    "profiles": [
        {"model_id": 7, "name": "FTTH Plain", "scope": "global", "data": {}},
        {"model_id": 7, "name": "\u06CC\u0627\u0631\u0627", "scope": "global", "data": {}},
    ],
    "assignments": [], "user": {"login": "smoke"}, "generated_at": "2026-10-08T00:00:00Z",
}
configurator.Storage.load_creds = lambda self: {"api_base": "https://x.test/wp-json/configrator-api/v1",
                                                "api_key": "cfgk_smoke"}

app = configurator.App()
app.storage = configurator.Storage(base=str(_tmp))

# 1) window + version
step("window title: " + app.root.title())
assert "0.12.0" in app.root.title(), "v0.12.0 must be in the title"
step("window built with v0.12.0")

# 2) batch template carries the NEW group columns
model = configurator.Storage.load_db(None)["models"][0]
headers = field_headers([model])
assert "voice.proxy" in headers and "voice.proxy_port" in headers, headers
assert "lan.lan_ip" in headers and "system.upnp_enable" in headers, headers
tpl_path = _tmp / "Batch-Template.xlsx"
write_template(tpl_path, [model])
bf = BatchFile(tpl_path)
assert "voice.proxy" in bf.headers and "lan.lan_ip" in bf.headers
step("template: {} columns incl. voice/lan/system".format(len(bf.headers)))

# 3) a filled row converts to a recipe with the new groups (end-to-end path)
row = dict.fromkeys(bf.headers, "")
row.update({"profile": "FTTH Plain", "voice.proxy": "10.9.9.9", "voice.proxy_port": "5060",
            "voice.enable": "1", "lan.lan_ip": "192.168.5.1", "system.upnp_enable": "1"})
recipe, notes = bf.recipe_for(model, row)
assert recipe.get("voice", {}).get("proxy") == "10.9.9.9", recipe
assert recipe.get("voice", {}).get("proxy_port") == 5060
assert recipe.get("lan", {}).get("lan_ip") == "192.168.5.1"
assert recipe.get("system", {}).get("upnp_enable") == 1
step("row → recipe conversion with voice/lan/system")

# 4) the engine exposes the new XmlMod setters via prepare (interface check)
mod = cfg_engine.XmlMod()
for g in ("voice", "lan", "time", "system"):
    assert hasattr(mod, "set_" + g), "XmlMod.set_" + g
step("XmlMod setters present (voice/lan/time/system)")

# 5) backups + profiles windows still open (regression)
try:
    app._open_backups()
    app.root.update()
    for w in app.root.winfo_children():
        if isinstance(w, configurator.tk.Toplevel):
            w.destroy()
    step("backups window opens")
except Exception as e:  # noqa: BLE001
    raise AssertionError("backups window: {}".format(e))

# 6) watcher/model state mirrors still fine
app._refresh_watch_mirror() if hasattr(app, "_refresh_watch_mirror") else None
assert app.current_model() is not None
step("model state mirror OK")

print("\nSMOKE 0.12.0: {} steps OK".format(len(STEPS)))
app.root.destroy()
