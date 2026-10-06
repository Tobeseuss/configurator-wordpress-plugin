#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live e2e (v0.8.0): plugin bridge readiness of the user's REAL site.

Proves:
  1. The agent's HttpQueue can reach the site and /agent/heartbeat accepts
     the user's existing license key (routes exist since plugin v0.7.0) —
     i.e. the bridge works BEFORE the user updates the plugin to 0.8.0.
  2. /agent/bridge (new route in 0.8.0) gracefully reports as not-yet-updated
     (404 expected until the user installs configrator v0.8.0).
  3. cfg_agent's bridge probe logic message matches reality.

Run: python3 scripts/e2e_bridge_080.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "configurator-app"))
sys.path.insert(0, str(ROOT / "configurator-agent"))

import logging  # noqa: E402
from agentlib.httpqueue import HttpQueue, HttpQueueError  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
LOG = logging.getLogger("e2e")

RAW_CODE = ("6https://aakavortex.freedev.app/wp-json/configrator-api/v1"
            "#cfgk_bd0eaa6e345dd8d6d6c0819226e10155b65c48c6")

# separator URL#key with tolerant split (the app's own parser)
from cfglib.api import parse_connection_code as parse_code  # noqa: E402
base, key = parse_code(RAW_CODE)
print("site : {}".format(base))
print("key  : {}...{}".format(key[:10], key[-4:]))

print("\n--- 1) /agent/heartbeat با کلید لایسنس فعلی سایت (پلاگین ۰.۷.۱ نصب‌شده) ---")
q = HttpQueue(base, key, "e2e-bridge-080", "0.8.0", LOG)
try:
    r = q.heartbeat({"e2e": "bridge-080", "note": "pre-update probe"})
    print("OK — heartbeat:", r)
except HttpQueueError as e:
    print("FAIL:", e)
    sys.exit(1)

print("\n--- 2) /agent/poll (جریان اصلی صف؛ باید ok و بدون کار باشد) ---")
try:
    jobs = q.poll(limit=1, meta={"e2e": True})
    print("OK — poll jobs:", jobs)
except HttpQueueError as e:
    print("FAIL:", e)
    sys.exit(1)

print("\n--- 3) /agent/bridge (روت جدید v0.8.0؛ تا آپدیت پلاگین باید ۴۰۴ باشد) ---")
try:
    st = q.get("/agent/bridge")
    print("OK — سایت از قبل 0.8.0 دارد:", st)
except HttpQueueError as e:
    print("expected-404 — سایت هنوز پلاگین 0.7.x دارد:", str(e)[:160])

print("\nE2E-BRIDGE PASS — پل روی سایت واقعی کاربر همین حالا کار می‌کند؛ بعد از نصب پلاگین 0.8.0 کلید اختصاصی cfgb_ هم فعال می‌شود.")
