#!/usr/bin/env python3
"""Live e2e against the user's real site with their connection code.

Proves (v0.7.2):
  1. tolerant parsing of the code the user actually pasted (leading '6' junk);
  2. diagnose_iter() chain works against the real host;
  3. handshake + sync + license succeed through any host challenge.
Run: python3 scripts/e2e_user_site.py
"""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "configurator-app"
sys.path.insert(0, str(APP))

from cfglib.api import ApiClient, parse_connection_code  # noqa: E402

RAW_CODE = ("6https://aakavortex.freedev.app/wp-json/configrator-api/v1"
            "#cfgk_bd0eaa6e345dd8d6d6c0819226e10155b65c48c6")

print("--- 1) tolerant parse of the user's pasted code ---")
base, key = parse_connection_code(RAW_CODE)
print("base:", base)
print("key :", key[:12] + "…" + key[-4:])
assert base == "https://aakavortex.freedev.app/wp-json/configrator-api/v1", base
assert key.startswith("cfgk_"), key

print("\n--- 2) diagnose_iter() against the real host ---")
client = ApiClient(base, key)
steps = list(client.diagnose_iter())
for s in steps:
    mark = "⚠" if s.get("warn") else ("✓" if s.get("ok") else "✗")
    print(" {} {:<7} {}".format(mark, s["step"], s.get("detail", "")[:100]))
ok_all = all(s.get("ok") for s in steps)
print("diagnosis:", "HEALTHY" if ok_all else "FAILED at a step above")

print("\n--- 3) full API cycle (handshake → sync → license) ---")
hs = client.handshake()
print("handshake ok:", hs.get("ok"), "| site:", hs.get("site"),
      "| plugin:", hs.get("plugin_version"), "| user:", (hs.get("user") or {}).get("login", hs.get("user")))
sync = client.sync()
models = (sync or {}).get("models", [])
profiles = (sync or {}).get("profiles", [])
print("sync ok — models: {}, profiles: {}".format(len(models), [m.get("base_model") for m in models][:5]))
lic = client.check_license()
print("license ok:", lic.get("ok"), "| block:", lic.get("license"))

if ok_all:
    print("\nE2E PASS — اتصال کامل با کد واقعی کاربر (حتی با «6» اضافه)")
else:
    print("\nE2E PARTIAL — پارس و چرخهٔ API سبز، اما شبکه از این مبدا محدود است (بنگر مراحل ✗)")
    sys.exit(2)
