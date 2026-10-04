#!/usr/bin/env python3
"""Headless core tests for the Configurator app:
   XML engine vs the real pulled config, recipe conversion, API client vs a mock server."""
import gzip
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent / "research"))

from cfglib.xmlmod import XmlMod  # noqa: E402
from cfglib.engine import recipe_from_profile  # noqa: E402
from cfglib.api import ApiClient  # noqa: E402
from cfglib.storage import Storage  # noqa: E402

PASSED = 0
FAILED = 0


def check(cond, label):
    global PASSED, FAILED
    print("  [{}] {}".format("PASS" if cond else "FAIL", label))
    if cond:
        PASSED += 1
    else:
        FAILED += 1


REAL_XML = gzip.decompress((APP.parent / "research" / "pulled_hw_ctree_orig.xml.gz").read_bytes()).decode("utf-8")

print("=== 1) XML engine vs real config ===")
mod = XmlMod().load(REAL_XML)
wans_before = mod.list_wans()
check(len(wans_before) == 2, "2 WAN در کانفیگ واقعی: {}".format([(w['service'], w['vlan']) for w in wans_before]))
tr = mod.get_management_server()
check(tr.get("URL") == "http://yaraacs.tci.ir:7547", "خواندن ACS URL واقعی")
check(tr.get("EnableCWMP") == "0", "EnableCWMP فعلی 0")

changes = mod.set_management_server({"enable": True, "url": "http://yaraacs.tci.ir:7547", "user": "yaraacs",
                                     "pass": "", "cr_user": "yaraacs", "cr_pass": "", "interval": 30})
check(bool(changes), "تغییرات TR-069 اعمال شد: {}".format(len(changes)))
ch2 = mod.apply_wan_recipe([
    {"service": "INTERNET", "type": "ppp", "vlan": "800", "pri": "0", "bind": "LAN1,LAN2",
     "ppp_user": "", "ppp_pass": "", "nat": 1, "enabled": 1},
    {"service": "TR069", "type": "ip", "addressing": "DHCP", "vlan": "300", "pri": "0",
     "bind": "", "nat": 0, "enabled": 1},
])
check(len(ch2) == 2, "رِسیپی WAN: {}".format(ch2))

out = mod.save()
chk = XmlMod().load(out)
wans = chk.list_wans()
check(len(wans) == 3, "WAN TR069 ساخته شد (۳ WAN)")
tr069wan = [w for w in wans if w["service"] == "TR069"]
check(tr069wan and tr069wan[0]["vlan"] == "300", "WAN TR069 با VLAN 300")
check(chk.get_management_server().get("EnableCWMP") == "1", "EnableCWMP=1 پس از ذخیره")
import xml.etree.ElementTree as ET
ET.fromstring(out)
check(True, "خروجی XML معتبر (ET parse)")

print("=== 2) recipe_from_profile ===")
model = {"schema": {"groups": [
    {"id": "tr069", "map": {"enable": "acs_enable", "url": "acs_url", "user": "acs_user", "pass": "acs_pass",
                            "cr_user": "cr_user", "cr_pass": "cr_pass", "interval": "inform_interval"},
     "field_types": {"enable": "bool"},
     "fields": [{"id": "enable", "type": "bool"}, {"id": "url"}, {"id": "user"}, {"id": "pass"},
                {"id": "cr_user"}, {"id": "cr_pass"}, {"id": "interval"}]},
    {"id": "wan_internet", "service": "INTERNET",
     "fields": [{"id": "enable", "type": "bool"}, {"id": "type"}, {"id": "vlan"}, {"id": "pri"},
                {"id": "bind"}, {"id": "ppp_user"}, {"id": "ppp_pass"}, {"id": "nat", "type": "bool"}]},
    {"id": "wifi", "map": {"apply": "wifi_apply", "ssid_prefix": "wifi_ssid_prefix", "pass_len": "wifi_pass_len"},
     "field_types": {"apply": "bool", "pass_len": "number"},
     "fields": [{"id": "apply", "type": "bool"}, {"id": "ssid_prefix"}, {"id": "pass_len"}]},
]}}
data = {
    "tr069.enable": "1", "tr069.url": "http://yaraacs.tci.ir:7547", "tr069.user": "yaraacs",
    "tr069.interval": "30",
    "wan_internet.enable": "1", "wan_internet.type": "ppp", "wan_internet.vlan": "800",
    "wan_internet.pri": "0", "wan_internet.bind": "LAN1,LAN2", "wan_internet.nat": "1",
    "wifi.apply": "1", "wifi.ssid_prefix": "WiFi", "wifi.pass_len": "8",
}
r = recipe_from_profile(model, data)
check(r.get("acs_enable") == 1 and r.get("acs_url") == "http://yaraacs.tci.ir:7547", "نقشه tr069 → رِسیپی")
check(len(r.get("wans", [])) == 1 and r["wans"][0]["service"] == "INTERNET" and r["wans"][0]["vlan"] == "800",
      "گروه wan_internet → wans[]")
check(r.get("wifi_apply") == 1, "نقشه wifi → رِسیپی")

print("=== 3) API client vs mock server + storage ===")
fixture = {
    "ok": True,
    "sync": {
        "protocol": 1,
        "generated_at": "2026-10-05T00:00:00+00:00",
        "user": {"login": "tech1", "display_name": "تکنسین ۱"},
        "models": [{"id": 1, "slug": "hg8120c", "brand": "Zoltrix", "base_model": "HG8120C",
                    "display_name": "Zoltrix HG8120C", "wifi": 0, "engine": "huawei_igd_xml",
                    "config": {"main": "/mnt/jffs2/hw_ctree.xml", "backup": "/mnt/jffs2/hw_ctree_bak.xml"},
                    "sw_hint": "V3R018C10S100", "schema": model["schema"], "docs": "دوک", "book_url": "/book.html",
                    "access": {"telnet_user": "root", "telnet_pass": "admin", "su_pass": "", "tftp_port": 1069}}],
        "profiles": [{"id": 5, "model_id": 1, "name": "پیش‌فرض", "is_default": 1, "scope": "global", "data": data}],
        "assignments": [{"id": 9, "model_id": 1, "name": "مرکز ۱", "is_default": 0, "scope": "user", "data": data}],
        "sync_hash": "abc",
    },
}


class Mock(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("X-Configrator-Key") != "cfgk_test123":
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"code":"auth","message":"bad key"}')
            return
        body = json.dumps(fixture if "sync" in self.path else {"ok": True, "user": {"login": "tech1"},
                                                               "protocol": 1, "plugin_version": "0.4.0"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 18999), Mock)
threading.Thread(target=srv.serve_forever, daemon=True).start()

client = ApiClient("http://127.0.0.1:18999", "cfgk_test123")
hs = client.handshake()
check(hs.get("ok") is True and hs.get("user", {}).get("login") == "tech1", "handshake با کلید معتبر")
sync = client.sync()
check(len(sync["models"]) == 1 and sync["models"][0]["base_model"] == "HG8120C", "sync مدل‌ها")
check(len(sync["assignments"]) == 1 and sync["assignments"][0]["scope"] == "user", "sync پروفایل اختصاصی کاربر")

bad = ApiClient("http://127.0.0.1:18999", "wrong")
try:
    bad.handshake()
    check(False, "کلید غلط باید رد شود")
except Exception as e:
    check("bad key" in str(e) or "401" in str(e), "کلید غلط رد شد: {}".format(e))
srv.shutdown()

st = Storage(base=str(APP / "tests" / "_tmp_storage"))
st.save_db(sync)
loaded = st.load_db()
check(loaded and loaded["models"][0]["display_name"] == "Zoltrix HG8120C", "ذخیره/بارگذاری db.json")
r2 = recipe_from_profile(loaded["models"][0], loaded["assignments"][0]["data"])
check(r2.get("acs_enable") == 1, "رِسیپی از دیتابیس سینک‌شده")

print("\n================ CORE RESULT: {} passed, {} failed ================".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
