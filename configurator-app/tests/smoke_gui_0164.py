"""v0.16.4 GUI smoke — App boots with the PROFILE-AWARE auto-apply guard;
fingerprint helpers, decision semantics on the real App object, web-set note;
seeded db fixture (same pattern as smoke_gui_0161)."""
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
TMP = Path(tempfile.mkdtemp(prefix="cfg-smoke-0163-"))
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
    check(all(cfg_i18n.I18n.t(k) for k in ("auto_skip_fmt", "rearm_auto", "rearm_done_fmt",
                                           "auto_reapply_fmt", "webset_cold_cycle_fmt")),
          "i18n keys resolve (incl. v0.16.4)")
    app = configurator.App()
    app.root.update()
    check("0.16.4" in app.root.title(), "title carries v0.16.4: " + app.root.title())
    check(hasattr(app, "_watcher") and app._watcher.is_alive(), "watcher thread alive")
    check(hasattr(app, "_auto_should_skip") and hasattr(app, "_on_auto_apply_skip"),
          "profile-aware guard hooks present")
    check(hasattr(app, "_rearm_auto_apply"), "re-arm menu action present")
    check(hasattr(app, "_default_fp"), "guard fingerprint cache attribute exists at boot")

    models = list(app.model_box["values"])
    check(len(models) == 2, "model box populated from fixture ({} models)".format(len(models)))
    app.model_box.current(1)  # NZT-8120C (id 9 — has the Yara fixture profile)
    app._on_model_pick()      # the REAL UI event (updates _watch_model + fp cache)
    model = app.current_model()
    prof = app.current_profile()
    check(prof is not None, "Yara profile listed for NZT-8120C")
    rec = cfg_engine.recipe_from_profile(model, (prof or {}).get("data") or {})
    check(not rec.get("voice") and rec.get("acs_url") == "http://yaraacs.tci.ir:7547",
          "recipe from voice-free Yara: no voice, acs ok")

    # --- v0.16.4 decision semantics on the REAL app object ---
    fp_yara = app._default_profile_fp()
    check(bool(fp_yara) and len(fp_yara) == 16, "default-profile fingerprint computed: " + fp_yara)
    app.storage.forget_applied_serials()
    check(app._auto_should_skip("48575443NEW00001") is False, "unknown serial → run")
    app.storage.remember_applied_serial("48575443LEG00001", "")  # legacy/backfilled shape
    check(app._auto_should_skip("48575443LEG00001") is False,
          "legacy empty-fingerprint mark → run once (field fix)")
    app.storage.remember_applied_serial("48575443SAME0001", fp_yara)
    check(app._auto_should_skip("48575443SAME0001") is True,
          "same profile fingerprint → skip (no reboot loop)")
    app.storage.remember_applied_serial("48575443EDIT0001", fp_yara + "zz")
    check(app._auto_should_skip("48575443EDIT0001") is False,
          "profile edited since last apply → re-provision")
    app.storage.forget_applied_serials()

    # fingerprint changes when the profile data changes (operator edit path)
    fp_a = app._profile_fp(model, prof)
    prof2 = dict(prof)
    prof2["data"] = dict(prof["data"])
    prof2["data"]["wan_internet.ppp_user"] = "edited@acs"
    fp_b = app._profile_fp(model, prof2)
    check(fp_a != fp_b, "profile edit changes the fingerprint")

    # reload_models keeps the cached fingerprint fresh (model pick → recompute)
    app.reload_models()          # resets selection to model 0 (no profile → "")
    check(app._default_fp == "", "fingerprint of a profile-less model is empty (guard stays permissive)")
    app.model_box.current(1)
    app._on_model_pick()
    check(app._default_fp == fp_yara, "fingerprint cache refreshed by reload/pick hooks")
    app.root.destroy()
except Exception:
    traceback.print_exc()
    fails.append("exception")
print("SMOKE-0164 RESULT:", "OK" if not fails else "FAILED {}".format(fails))
sys.exit(1 if fails else 0)
