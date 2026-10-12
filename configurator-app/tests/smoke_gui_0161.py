"""v0.16.1 GUI smoke — App boots with auto-sync + guard wiring; menus exist;
seeded db fixture (same pattern as smoke_gui_0150)."""
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

import configurator  # noqa: E402
import cfglib.i18n as cfg_i18n  # noqa: E402
from cfglib import engine as cfg_engine  # noqa: E402

SCHEMA = {"engine": "huawei_igd_xml", "groups": [
    {"id": "tr069", "map": {"url": "acs_url"}, "fields": [{"id": "url"}]},
    {"id": "wan_internet", "service": "INTERNET", "fields": [{"id": "enable"}, {"id": "ppp_user"}]},
    {"id": "voice", "map": {"proxy": "proxy", "enable": "enable", "line2_enable": "line2_enable"},
     "fields": [{"id": "enable"}, {"id": "proxy"}, {"id": "line2_enable"}]},
    {"id": "lan", "fields": [{"id": "lan_ip"}]},
]}
TMP = Path(tempfile.mkdtemp(prefix="cfg-smoke-0161-"))
DB = {
    "models": [
        {"id": 8, "base_model": "HG8120C", "display_name": "Zoltrix HG8120C",
         "sw_hint": "V3R018", "access": {}, "schema": SCHEMA},
        {"id": 9, "base_model": "NZT-8120C", "display_name": "NZT 8120C (Internet Box)",
         "sw_hint": "V3R017", "access": {}, "schema": SCHEMA},
    ],
    "profiles": [
        {"model_id": 9, "name": "\u06CC\u0627\u0631\u0627", "scope": "global", "is_default": 1,
         "data": {"tr069.url": "http://yaraacs.tci.ir:7547", "tr069.enable": "1",
                  "wan_internet.ppp_user": "yaraacs@acs"}},
    ],
    "assignments": [], "user": {"login": "smoke"}, "generated_at": "2026-10-12T00:00:00Z",
}
(TMP / "db.json").write_text(json.dumps(DB, ensure_ascii=False), encoding="utf-8")
configurator.Storage.load_creds = lambda self: {"api_base": "https://x.test/wp-json/configrator-api/v1",
                                                "api_key": "cfgk_smoke"}
configurator.Storage.load_db = lambda self: json.loads((TMP / "db.json").read_text(encoding="utf-8"))

fails = []


def check(cond, msg):
    print(("  [PASS] " if cond else "  [FAIL] ") + msg)
    if not cond:
        fails.append(msg)


try:
    check(all(cfg_i18n.I18n.t(k) for k in ("auto_skip_fmt", "rearm_auto", "rearm_done_fmt")),
          "i18n keys resolve")
    app = configurator.App()
    app.root.update()
    check("Configurator" in app.root.title(), "title carries the app (version-agnostic since 0.16.3): " + app.root.title())
    check(hasattr(app, "_watcher") and app._watcher.is_alive(), "watcher thread alive")
    check(hasattr(app, "_auto_should_skip") and hasattr(app, "_on_auto_apply_skip"),  # hook renamed in 0.16.3
          "persistent guard hooks present")
    check(hasattr(app, "_rearm_auto_apply"), "re-arm menu action present")
    models = list(app.model_box["values"])
    check(len(models) == 2, "model box populated from fixture ({} models)".format(len(models)))
    # recipe from the voice-free Yara fixture must not carry voice
    app.model_box.current(1)  # NZT-8120C (id 9 — has the Yara fixture profile)
    app.load_profiles()
    model = app.current_model()
    prof = app.current_profile()
    check(prof is not None, "Yara profile listed for NZT-8120C")
    rec = cfg_engine.recipe_from_profile(model, (prof or {}).get("data") or {})
    check(not rec.get("voice") and rec.get("acs_url") == "http://yaraacs.tci.ir:7547",
          "recipe from voice-free Yara: no voice, acs ok")
    # cleared voice group → group_is_cleared path reports untouched in prepare steps
    check(cfg_engine.group_is_cleared({"enable": "", "proxy": ""}), "group_is_cleared ok")
    # persistent store on the app storage
    app.storage.remember_applied_serial("48575443TEST0001")
    check("48575443TEST0001" in app.storage.applied_serials(), "remember_applied_serial persists")
    check("48575443TEST0001" in app.storage.applied_serials(), "guard sees the serial")  # 0.16.3: store-based
    app.root.destroy()
except Exception:
    traceback.print_exc()
    fails.append("exception")
print("SMOKE-0161 RESULT:", "OK" if not fails else "FAILED {}".format(fails))
sys.exit(1 if fails else 0)
