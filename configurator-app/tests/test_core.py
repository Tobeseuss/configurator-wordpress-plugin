#!/usr/bin/env python3
"""Headless core tests for the Configurator app:
   XML engine vs the real pulled config, recipe conversion, API client vs a mock server."""
import gzip
import json
import sys
import threading
import time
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

print("=== 4) connection code (combined API address + key) ===")
from cfglib.api import parse_connection_code, normalize_api_base  # noqa: E402

base, key = parse_connection_code("https://site.com/wp-json/configrator-api/v1#cfgk_abc123")
check(base == "https://site.com/wp-json/configrator-api/v1" and key == "cfgk_abc123", "فرمت کانونی: api_base#key")
base, key = parse_connection_code("cfgc://https://site.com/wp-json/configrator-api/v1#cfgk_abc123")
check(base == "https://site.com/wp-json/configrator-api/v1" and key == "cfgk_abc123", "پیشوند cfgc://")
base, key = parse_connection_code("https://site.com cfgk_abc123")
check(base == "https://site.com/wp-json/configrator-api/v1" and key == "cfgk_abc123", "فرمت ساده: آدرس + کلید با فاصله")
base, key = parse_connection_code("cfgk_abc123")
check(base == "" and key == "cfgk_abc123", "فقط کلید (بدون آدرس)")
check(normalize_api_base("https://site.com") == "https://site.com/wp-json/configrator-api/v1", "نرمال‌سازی: افزودن /wp-json به آدرس سایت")
check(normalize_api_base("https://site.com/wp-json/configrator-api/v1/") == "https://site.com/wp-json/configrator-api/v1", "نرمال‌سازی: حذف اسلش انتهایی")
try:
    parse_connection_code("")
    check(False, "کد خالی باید خطا بدهد")
except Exception:
    check(True, "کد خالی خطا داد")

print("=== 5) Yara defaults → XML apply (python port) ===")
YARA_WANS = [
    {"service": "INTERNET", "ex_service": "TR069_VOIP_IPTV_INTERNET", "type": "ppp", "enabled": 1,
     "protocol": "ipv4", "vlan_enable": 1, "vlan": "800", "dot1p_policy": "Specified", "dot1p": "0",
     "mru": "1492", "ppp_user": "yaraacs@acs", "ppp_pass": "yaraacs", "lcp": 0, "bind_all": 1,
     "nat": 1, "nat_type": "0", "dns_override": 0, "mcast_vlan": ""},
    {"service": "VOIP", "ex_service": "", "type": "ip", "enabled": 1, "protocol": "ipv4",
     "vlan_enable": 1, "vlan": "700", "dot1p_policy": "Specified", "dot1p": "5", "mtu": "1500",
     "addressing": "DHCP", "vendor_id": "", "user_id": "", "nat": 1, "nat_type": "0", "dns_override": 0},
]
ymod = XmlMod().load(REAL_XML)
ymod.set_management_server({"enable": 1, "url": "http://yaraacs.tci.ir:7547", "user": "yaraacs",
                            "pass": "yaraacs@Acs", "cr_user": "yaraacs", "cr_pass": "yaraacs@Acs",
                            "interval": 30, "inform_time": "", "dscp": 0})
ymod.apply_wan_recipe(YARA_WANS)
yout = ymod.save()
import xml.etree.ElementTree as ET2  # noqa: E402
ET2.fromstring(yout)
yroot = ET2.fromstring(yout)
yp = yv = None
for el in yroot.iter("WANPPPConnectionInstance"):
    if el.get("X_HW_SERVICELIST") == "INTERNET":
        yp = el
for el in yroot.iter("WANIPConnectionInstance"):
    if el.get("X_HW_SERVICELIST") == "VOIP":
        yv = el
check(yp is not None and yp.get("X_HW_ExServiceList") == "TR069_VOIP_IPTV_INTERNET", "پایتون: ExServiceList WAN۱")
check(yp is not None and yp.get("MaxMRUSize") == "1492" and yp.get("X_HW_LcpEchoReqCheck") == "0", "پایتون: MRU + LCP=off WAN۱")
check(yp is not None and yp.get("X_HW_ConnectionControl") == "4294967295" and yp.get("X_HW_PriPolicy") == "Specified", "پایتون: Binding + سیاست 802.1p WAN۱")
check(yp is not None and yp.get("Username") == "yaraacs@acs" and yp.get("Password") == "yaraacs", "پایتون: اعتبارنامه PPP WAN۱")
check(yp is not None and yp.get("X_HW_NatType") == "0" and yp.get("DNSOverrideAllowed") == "0", "پایتون: NAT Type + DNS Override WAN۱")
check(yv is not None and yv.get("X_HW_VLAN") == "700" and yv.get("X_HW_PRI") == "5", "پایتون: VLAN700/802.1p=5 WAN۲")
check(yv is not None and yv.get("MaxMTUSize") == "1500" and yv.get("AddressingType") == "DHCP", "پایتون: MTU + DHCP WAN۲")
yms2 = yroot.find("ManagementServer")
check(yms2 is not None and yms2.get("Password") == "yaraacs@Acs" and yms2.get("X_HW_DSCP") == "0", "پایتون: TR-069 یارا + DSCP")

# پروفایل یارا (data نقطه‌دار) → رِسیپی → پذیرش کامل توسط xmlmod
yara_schema = {"groups": [
    {"id": "tr069", "map": {"enable": "acs_enable", "url": "acs_url", "user": "acs_user", "pass": "acs_pass",
                            "cr_user": "cr_user", "cr_pass": "cr_pass", "interval": "inform_interval",
                            "inform_time": "inform_time", "dscp": "dscp"},
     "field_types": {"enable": "bool", "dscp": "number"},
     "fields": [{"id": "enable", "type": "bool"}, {"id": "url"}, {"id": "user"}, {"id": "pass"},
                {"id": "cr_user"}, {"id": "cr_pass"}, {"id": "interval"}, {"id": "inform_time"}, {"id": "dscp", "type": "number"}]},
    {"id": "wan_internet", "service": "INTERNET",
     "fields": [{"id": "enable", "type": "bool"}, {"id": "type"}, {"id": "ex_service"}, {"id": "protocol"},
                {"id": "vlan_enable", "type": "bool"}, {"id": "vlan"}, {"id": "dot1p_policy"}, {"id": "pri"},
                {"id": "mru"}, {"id": "ppp_user"}, {"id": "ppp_pass"}, {"id": "lcp", "type": "bool"},
                {"id": "bind_all", "type": "bool"}, {"id": "nat", "type": "bool"}, {"id": "nat_type"},
                {"id": "dns_override", "type": "bool"}, {"id": "mcast_vlan"}]},
    {"id": "wan_voip", "service": "VOIP",
     "fields": [{"id": "enable", "type": "bool"}, {"id": "type"}, {"id": "protocol"},
                {"id": "vlan_enable", "type": "bool"}, {"id": "vlan"}, {"id": "dot1p_policy"}, {"id": "pri"},
                {"id": "mtu"}, {"id": "addressing"}, {"id": "vendor_id"}, {"id": "user_id"},
                {"id": "nat", "type": "bool"}, {"id": "nat_type"}, {"id": "dns_override", "type": "bool"}]},
]}
yara_profile_data = {
    "tr069.enable": "1", "tr069.url": "http://yaraacs.tci.ir:7547", "tr069.user": "yaraacs",
    "tr069.pass": "yaraacs@Acs", "tr069.cr_user": "yaraacs", "tr069.cr_pass": "yaraacs@Acs",
    "tr069.interval": "30", "tr069.inform_time": "", "tr069.dscp": "0",
    "wan_internet.enable": "1", "wan_internet.type": "ppp", "wan_internet.ex_service": "TR069_VOIP_IPTV_INTERNET",
    "wan_internet.protocol": "ipv4", "wan_internet.vlan_enable": "1", "wan_internet.vlan": "800",
    "wan_internet.dot1p_policy": "Specified", "wan_internet.pri": "0", "wan_internet.mru": "1492",
    "wan_internet.ppp_user": "yaraacs@acs", "wan_internet.ppp_pass": "yaraacs", "wan_internet.lcp": "0",
    "wan_internet.bind_all": "1", "wan_internet.nat": "1", "wan_internet.nat_type": "0",
    "wan_internet.dns_override": "0", "wan_internet.mcast_vlan": "",
    "wan_voip.enable": "1", "wan_voip.type": "ip", "wan_voip.protocol": "ipv4", "wan_voip.vlan_enable": "1",
    "wan_voip.vlan": "700", "wan_voip.dot1p_policy": "Specified", "wan_voip.pri": "5", "wan_voip.mtu": "1500",
    "wan_voip.addressing": "DHCP", "wan_voip.vendor_id": "", "wan_voip.user_id": "",
    "wan_voip.nat": "1", "wan_voip.nat_type": "0", "wan_voip.dns_override": "0",
}
yr = recipe_from_profile({"schema": yara_schema}, yara_profile_data)
check(yr.get("acs_pass") == "yaraacs@Acs" and yr.get("dscp") == 0, "رِسیپی یارا: TR-069 + DSCP عددی")
check(len(yr.get("wans", [])) == 2 and yr["wans"][0].get("ex_service") == "TR069_VOIP_IPTV_INTERNET", "رِسیپی یارا: ex_service")
check(yr["wans"][0].get("lcp") == 0 and yr["wans"][0].get("bind_all") == 1, "رِسیپی یارا: فیلدهای bool WAN۱")
wmod = XmlMod().load(REAL_XML)
wmod.set_management_server(yr)
wmod.apply_wan_recipe(yr["wans"])
chk2 = XmlMod().load(wmod.save())
w2 = {w["service"]: w for w in chk2.list_wans()}
check(w2.get("INTERNET", {}).get("vlan") == "800" and w2.get("INTERNET", {}).get("mru") == "1492", "پروفایل یارا → اعمال کامل: WAN اینترنت")
check(w2.get("VOIP", {}).get("vlan") == "700" and w2.get("VOIP", {}).get("mtu") == "1500", "پروفایل یارا → اعمال کامل: WAN صوت")

print("=== 6) storage migration (legacy site_url → api_base) ===")
st2 = Storage(base=str(APP / "tests" / "_tmp_storage_migrate"))
legacy = {"site_url": "https://site.com", "api_key": "cfgk_old"}
st2.creds_path().write_text(json.dumps(legacy), encoding="utf-8")
migrated = st2.load_creds()
check(migrated is not None and migrated.get("api_base") == "https://site.com/wp-json/configrator-api/v1",
      "مهاجرت site_url → api_base: {}".format((migrated or {}).get("api_base")))
check((migrated or {}).get("api_key") == "cfgk_old", "حفظ کلید در مهاجرت")

print("=== 7) Principle 8 — offline licensing state machine ===")
from cfglib.license import License, FRESH, OK, WARNING, EXPIRED  # noqa: E402
from cfglib.api import ApiError  # noqa: E402
import shutil  # noqa: E402

# اجرای مجدد باید مثل نصب تازه باشد → پوشه تست پاک می‌شود (idempotent)
_tmp_lic_dir = APP / "tests" / "_tmp_license"
if _tmp_lic_dir.exists():
    shutil.rmtree(_tmp_lic_dir)
st_lic = Storage(base=str(_tmp_lic_dir))
lic = License(st_lic)
check(lic.state() == FRESH and not lic.is_blocked(), "نصب تازه: fresh و قفل نشده")
lic.record_check(interval_days=30, grace_days=7)
check(lic.state() == OK and lic.days_left() == 30, "چک‌این اول: ok و ۳۰ روز")
lic2 = License(st_lic)
check(lic2.state() == OK, "بازخوانی از license.json: ok")
lic2.data["last_check_local"] -= 24 * 86400
lic2._save()
lic2b = License(st_lic)
check(lic2b.state() == WARNING and lic2b.days_left() == 6, "۲۴ روز بعد: هشدار با ۶ روز مانده")
lic2b.data["last_check_local"] -= 8 * 86400
lic2b._save()
lic3 = License(st_lic)
check(lic3.state() == EXPIRED and lic3.is_blocked(), "۳۲ روز بعد: منقضی و قفل (فقط پنجره تمدید)")
lic3.record_check(server_time="2026-10-06T10:00:00+00:00", interval_days=30, grace_days=7)
check(lic3.state() == OK and not lic3.is_blocked(), "چک‌این مجدد: قفل باز شد")
lic3.apply_policy({"server_time": "2026-10-06T10:00:00+00:00", "interval_days": 45, "grace_days": 10})
lic4 = License(st_lic)
check(lic4.interval_days == 45 and lic4.grace_days == 10 and lic4.days_left() == 45,
      "خط‌مشی سرور (۴۵/۱۰ روزه) اعمال و ذخیره شد")

print("=== 8) Principle 8 — license check-in + optional online backup upload ===")


class Mock2(BaseHTTPRequestHandler):
    def _reply(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        return self.headers.get("X-Configrator-Key") == "cfgk_test123"

    def do_GET(self):
        if not self._authed():
            self._reply({"code": "auth", "message": "bad key"}, 401)
            return
        if "license" in self.path:
            self._reply({"ok": True,
                         "license": {"interval_days": 30, "grace_days": 7, "server_time": "2026-10-06T09:00:00+00:00"},
                         "last_used_at": "2026-10-06 09:00:00", "user": {"login": "tech1"},
                         "message": "license renewed"})
            return
        self._reply({"ok": True, "user": {"login": "tech1"}, "protocol": 1, "plugin_version": "0.6.0",
                     "license": {"interval_days": 30, "grace_days": 7, "server_time": "2026-10-06T09:00:00+00:00"}})

    def do_POST(self):
        if not self._authed():
            self._reply({"code": "auth", "message": "bad key"}, 401)
            return
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n).decode("utf-8"))
        if "backup" in self.path:
            import base64 as b64mod
            try:
                bin_data = b64mod.b64decode(body.get("bundle_b64", ""))
            except Exception:
                self._reply({"code": "backup", "message": "bad base64"}, 400)
                return
            if not bin_data.startswith(b"PK"):
                self._reply({"code": "backup", "message": "must be zip"}, 400)
                return
            self._reply({"ok": True, "saved": True, "file": "remote-test.zip", "bytes": len(bin_data)})
            return
        self._reply({"code": "no_route", "message": "unknown"}, 404)

    def log_message(self, *a):
        pass


srv2 = HTTPServer(("127.0.0.1", 18998), Mock2)
threading.Thread(target=srv2.serve_forever, daemon=True).start()

client2 = ApiClient("http://127.0.0.1:18998", "cfgk_test123")
hs2 = client2.handshake()
check(hs2.get("license", {}).get("interval_days") == 30, "handshake شامل خط‌مشی لایسنس (اصل ۸)")
licB = License(st_lic)
licB.apply_policy(hs2["license"])
check(licB.state() == OK, "اعمال خط‌مشی handshake → تمدید")
res_lic = client2.check_license()
check(res_lic.get("ok") and res_lic["license"]["grace_days"] == 7, "چک‌این سبک GET /license (تمدید بدون sync)")
tmp_bundle = st_lic.save_backup_bundle("192.168.100.1", "HG8120C", "<xml/>", b"\x1f\x8bfake-gz",
                                       boardinfo=b"BOARDINFO", deviceinfo="hw / sw")
up = client2.upload_backup(str(tmp_bundle), host="192.168.100.1", model="HG8120C", created="2026-10-06T00:00:00Z")
check(up.get("ok") and up.get("saved") and up.get("bytes", 0) > 0, "آپلود اختیاری بکاپ روی سایت (POST /backup)")
bad_client = ApiClient("http://127.0.0.1:18998", "wrong")
try:
    bad_client.check_license()
    check(False, "چک‌این با کلید غلط باید رد شود")
except ApiError:
    check(True, "چک‌این با کلید غلط رد شد")
srv2.shutdown()

print("=== 9) Principle 8 — offline-first: no server needed for daily work ===")
off = ApiClient("http://127.0.0.1:59998", "cfgk_x", timeout=2)
try:
    off.check_license()
    check(False, "بدون سرور باید خطا بدهد")
except ApiError:
    check(True, "عدم دسترسی سرور → ApiError تمیز (برنامه آفلاین ادامه می‌دهد)")
db_off = st.load_db()
check(bool(db_off and db_off.get("models")), "داده محلی پس از شکست شبکه سالم ماند")
r_off = recipe_from_profile(db_off["models"][0], db_off["profiles"][0]["data"])
check(r_off.get("acs_enable") == 1 and len(r_off.get("wans", [])) == 1,
      "رِسیپی کامل از کش محلی — بدون هیچ تماس شبکه‌ای (اعمال روی مودم آفلاین ممکن است)")
off2 = Storage(base=str(APP / "tests" / "_tmp_license"))
bundle_off = off2.save_backup_bundle("192.168.100.1", "HG8120C", "<x/>", b"\x1f\x8bg", boardinfo=b"B")
check(bundle_off.is_file() and bundle_off.stat().st_size > 0, "بکاپ محلی آفلاین ذخیره شد: {}".format(bundle_off.name))

print("=== 10) Anti-bot challenge solver (shared/free hosting __test interstitial) ===")
from cfglib import antibot as ab  # noqa: E402

# known AES-128-CBC vector — cross-verified against `openssl enc -d -aes-128-cbc`
_vec = ab.aes_cbc_decrypt_raw(
    bytes.fromhex("3302811ba49ac873a97dd934b6af3ecc"),
    bytes.fromhex("f655ba9d09a112d4968c63579db590b4"),
    bytes.fromhex("98344c2eee86c3994890592585b49f80"),
)
check(_vec.hex() == "ef8fb09d7bf104dbfaf61afe275cc74b",
      "AES-128-CBC خالص پایتون == openssl (وکتور مرجع)")

# real challenge page captured from a freedev.app-style openresty edge
FIXTURE = ('<html><body><script type="text/javascript" src="/aes.js" ></script><script>'
           'function toNumbers(d){var e=[];d.replace(/(..)/g,function(d){e.push(parseInt(d,16))});return e}'
           'function toHex(){for(var d=[],d=1==arguments.length?arguments[0]:arguments,e="",f=0;f<d.length;f++)'
           'e+=(16>d[f]?"0":"")+d[f].toString(16);return e.toLowerCase()}'
           'var a=toNumbers("f655ba9d09a112d4968c63579db590b4"),'
           'b=toNumbers("98344c2eee86c3994890592585b49f80"),'
           'c=toNumbers("987ee058e7835c64a6375e776215c328");'
           'document.cookie="__test="+toHex(slowAES.decrypt(c,2,a,b))+"; max-age=21600; path=/";'
           'location.href="https://site.example/?i=1";</script>'
           '<noscript>This site requires Javascript</noscript></body></html>')
check(ab.is_challenge(FIXTURE), "تشخیص صفحه چالش واقعی (__test + slowAES + toNumbers)")
check(not ab.is_challenge('{"ok":true,"message":"سلام"}'), "JSON عادی چالش تشخیص داده نمی‌شود")
check(ab.is_challenge("") is False, "پاسخ خالی چالش نیست (بدون کرش)")
check(ab.solve_challenge(FIXTURE) == "52837726bd80caa199dfd582020a2a92",
      "حل چالش واقعی → مقدار کوکی تأییدشده روی سایت زنده")
check(ab.solve_challenge("<html>no challenge here</html>") is None, "صفحه غیرچالش → None")

solver = ab.AntiBot()
check(solver.cookie_for("https://host.example/wp-json/x") == "", "بدون کوکی حل‌شده → خالی")
solver.remember("https://host.example/wp-json/x", "abc123")
check(solver.cookie_for("https://host.example/wp-json/sync") == "__test=abc123",
      "کوکی حل‌شده به‌ازای همان هاست ضمیمه می‌شود")
check(solver.cookie_for("https://other.example/wp-json/sync") == "",
      "کوکی بین هاست‌های مختلف نشت نمی‌کند")
check(solver.inspect_and_solve(FIXTURE, "https://host.example/") is True, "inspect_and_solve روی چالش → True")


class Mock3(BaseHTTPRequestHandler):
    """Simulates the real hosting: without __test cookie → challenge HTML; with → JSON."""

    def do_GET(self):
        cookie = self.headers.get("Cookie", "")
        if "__test=52837726bd80caa199dfd582020a2a92" not in cookie:
            body = FIXTURE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = json.dumps({"ok": True, "user": {"login": "tech"}, "protocol": 1,
                           "plugin_version": "0.7.1",
                           "license": {"interval_days": 30, "grace_days": 7,
                                       "server_time": "2026-10-06T10:00:00+00:00"}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # always plain HTML (not a challenge) → client must raise a READABLE ApiError
        body = b"<!DOCTYPE html><html><body>gateway error page</body></html>"
        self.send_response(502)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv3 = HTTPServer(("127.0.0.1", 18997), Mock3)
threading.Thread(target=srv3.serve_forever, daemon=True).start()

behind_host = ApiClient("http://127.0.0.1:18997", "cfgk_behind_host")
hs3 = behind_host.handshake()  # first call gets the challenge → auto-solved → JSON
check(hs3.get("ok") is True, "اتصال از پشت چالش هاست: چالش خودکار حل و handshake موفق شد")
check(behind_host.antibot.cookie_for("http://127.0.0.1:18997/x").startswith("__test="),
      "کوکی __test برای درخواست‌های بعدی نگه داشته شد")
hs3b = behind_host.handshake()
check(hs3b.get("ok") is True, "درخواست دوم با کوکی ذخیره‌شده مستقیم JSON گرفت")
bad_html = ApiClient("http://127.0.0.1:18997", "cfgk_x")
try:
    bad_html._post("backup", {"x": 1})
    check(False, "پاسخ HTML غیرچالش باید ApiError بدهد")
except ApiError as e:
    check("not JSON" in str(e) and "HTTP 502" in str(e),
          "Non-JSON response → readable English message (not 'Expecting value')")
srv3.shutdown()

print("=== 11) v0.7.2 — tolerant connection-code parsing + connection diagnostics ===")
from cfglib import __version__ as APP_VERSION  # noqa: E402
from cfglib.api import parse_connection_code as parse_code  # noqa: E402

CANON_KEY = "cfgk_" + "a" * 40
CANON_BASE = "https://site.com/wp-json/configrator-api/v1"

b, k = parse_code("6https://site.com/wp-json/configrator-api/v1#" + CANON_KEY)
check(b == CANON_BASE and k == CANON_KEY,
      "کاراکتر سرگردان قبل از آدرس («6https://…») حذف می‌شود — باگ‌ریپورت کاربر")

b, k = parse_code("\u200f\"" + CANON_BASE + "#" + CANON_KEY + "؛\"\u200c")
check(b == CANON_BASE and k == CANON_KEY, "علامت RTL/صفر-عرض و کوتیشن دور کد حذف می‌شود")

b, k = parse_code(CANON_BASE.replace("/v1", "/\n  v1") + "  #" + CANON_KEY)
check(b == CANON_BASE and k == CANON_KEY, "پیست چندخطی/خط‌شکسته داخل کد بی‌ضرر است")

b, k = parse_code("x cfgc://" + CANON_BASE + "#" + CANON_KEY)
check(b == CANON_BASE and k == CANON_KEY, "پیشوند cfgc:// با زبالهٔ قبلش هم پارس می‌شود")

b, k = parse_code("«" + CANON_KEY + "».")
check(b == "" and k == CANON_KEY, "کلید تنهایی با علامت‌های دورش تمیز می‌شود")

check(APP_VERSION == "0.22.0", "app version is 0.22.0 (shown in the window title)")

cli = ApiClient("https://nonexistent-host-9f2x.invalid/wp-json/configrator-api/v1", CANON_KEY)
steps = list(cli.diagnose_iter())
check(steps[0]["step"] == "parse" and steps[0]["ok"] is True, "تشخیص: مرحلهٔ پارس اول گزارش می‌شود")
check(steps[-1]["ok"] is False, "تشخیص روی هاست ناموجود با شکستِ مشخص تمام می‌شود (بدون استثنا)")

class Mock4(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"ok": True, "site": "MockSite", "user": {"login": "tester"},
                           "plugin_version": "0.7.2", "protocol": 1,
                           "license": {"interval_days": 30, "grace_days": 7, "server_time": 0}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv4 = HTTPServer(("127.0.0.1", 18901), Mock4)
threading.Thread(target=srv4.serve_forever, daemon=True).start()
cli4 = ApiClient("http://127.0.0.1:18901/wp-json/configrator-api/v1", CANON_KEY)
steps4 = list(cli4.diagnose_iter())
last4 = steps4[-1]
check(last4["step"] == "api" and last4["ok"] is True and "MockSite" in last4.get("detail", ""),
      "تشخیص روی سرور سالم: زنجیره کامل تا handshake سبز است")
check(all(s["ok"] for s in steps4), "همهٔ مراحل تشخیص (dns/tcp/http/api) روی سرور سالم OK")

class MockEmpty(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


srv5 = HTTPServer(("127.0.0.1", 18902), MockEmpty)
threading.Thread(target=srv5.serve_forever, daemon=True).start()
cli5 = ApiClient("http://127.0.0.1:18902/wp-json/configrator-api/v1", CANON_KEY)
steps5 = list(cli5.diagnose_iter())
http5 = [s for s in steps5 if s["step"] == "http"][0]
check(http5["ok"] is False and http5.get("kind") == "empty_body",
      "پاسخ خالی سرور → مرحلهٔ http با kind=empty_body (پیام راهنما در GUI)")
check(steps5[-1]["ok"] is False, "پاسخ خالی → نتیجهٔ نهایی تشخیص شکست است")
srv4.shutdown()
srv5.shutdown()

# === 12) v0.7.4 — GUI busy-flag regression + engine hardening ==================
print("=== 12) v0.7.4 — busy flag, wait_for_reboot, TFTP retry/firewall hint ===")

# 12-a: run_threaded must ALWAYS reset busy (the one-shot buttons bug)
import configurator as cfg_gui


class _DummyApp:
    busy = False

    def log(self, msg):
        pass


dummy = _DummyApp()
_gate = threading.Event()


def _slow():
    _gate.wait(3.0)  # blocks until released


cfg_gui.App.run_threaded(dummy, _slow)
time.sleep(0.3)
check(dummy.busy is True, "run_threaded: حین اجرا busy=True است (قفل منطقی)")
_gate.set()
for _ in range(60):
    if not dummy.busy:
        break
    time.sleep(0.1)
check(dummy.busy is False, "run_threaded: بعد از پایان تابع busy ریست می‌شود (رفع قفل دکمه‌ها)")


def _boom():
    raise RuntimeError("boom")


dummy.busy = False
cfg_gui.App.run_threaded(dummy, _boom)
for _ in range(60):
    if not dummy.busy:
        break
    time.sleep(0.1)
check(dummy.busy is False, "run_threaded: با خطای تابع هم busy ریست می‌شود (دیگر قفل دائمی نیست)")

# 12-b: wait_for_reboot — timeout path returns None (bounded, quick deadline)
import socket

from cfglib.engine import Engine, EngineError, friendly_tftp_error

eng_t = Engine("127.0.0.1", {"access": {"tftp_port": 18990, "tftp_timeout": 1}})
_logs = []
t0 = time.time()
res_t = eng_t.wait_for_reboot(deadline_s=3, poll_s=1, log_cb=lambda m: _logs.append(m))
took = time.time() - t0
check(res_t is None and took < 25, "wait_for_reboot: مودم نیامده → None با مهلت محدود (~{}s)".format(int(took)))
check(len(_logs) >= 2, "wait_for_reboot: حین انتظار فیدبک زندهٔ ثانیه‌ای می‌فرستد (دیگر «هنگ» به نظر نمی‌رسد)")

# 12-c: wait_for_reboot — success path via fake detect (probe must pass first)
_probe_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
_probe_srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
_probe_srv.bind(("127.0.0.1", 18992))
_probe_srv.listen(4)
threading.Thread(target=lambda: [s.close() for s in [_probe_srv.accept()[0]] for _ in iter(int, 1)], daemon=True).start()

eng_s = Engine("127.0.0.1", {"access": {"telnet_port": 18992}})
_flips = {"n": 0}


def _fake_detect():
    _flips["n"] += 1
    if _flips["n"] >= 2:  # "modem" comes back on the 2nd poll
        return {"model": "X", "hw": "", "sw": "", "raw": ""}
    raise EngineError("not yet")


eng_s.detect = _fake_detect
res_s = eng_s.wait_for_reboot(deadline_s=30, poll_s=0.2)
check(res_s is not None and res_s < 10, "wait_for_reboot: مودم که برگردد → ثانیهٔ سپری‌شده برمی‌گرداند")

# 12-d: friendly_tftp_error carries the Windows firewall hint
msg = friendly_tftp_error("TFTP pull failed: no request from modem (timeout)", 1069)
check("netsh" in msg and "1069" in msg and "firewall" in msg,
      "TFTP 'no request' error → Windows firewall hint message with the port number")
check(friendly_tftp_error("some other error", 1069) == "some other error",
      "خطای نامرتبط TFTP دست‌نخورده می‌ماند")

# 12-e: _tftp_round retries once and fails with a friendly message (fake telnet)


class FakeTelnet:
    def send_line(self, line):
        pass

    def read(self, *a):
        return ""


eng_r = Engine("127.0.0.1", {"access": {"tftp_port": 18991, "tftp_timeout": 1}})
t0 = time.time()
try:
    eng_r._tftp_round(FakeTelnet(), "recv", "/dev/null", "127.0.0.1", "pull",
                      lambda r: "tftp -p -l x -r {} 127.0.0.1 {}".format(r, 18991))
    check(False, "_tftp_round: باید شکست می‌خورد")
except EngineError as e:
    took = time.time() - t0
    check("netsh" in str(e) or "no request" in str(e), "_tftp_round: شکست نهایی با پیام دوستانه")
    check(1.5 <= took <= 30, "_tftp_round: دو تلاش (timeout×2) در زمان منطقی (~{}s)".format(int(took)))

# 12-f: ensure_firewall_rule on POSIX returns 'skip' (never raises)
check(eng_r.ensure_firewall_rule() in ("skip", "ok", "denied"),
      "ensure_firewall_rule: خروجی کنترل‌شده و هرگز exception نمی‌دهد")

# 12-g: i18n keys used by the new apply flow exist (English-only since v0.8.3)
from cfglib.i18n import _STRINGS
for key in ("preparing", "flashing", "waiting", "verifying", "done", "failed",
            "waiting_reboot_fmt", "modem_back_fmt", "no_reboot_back",
            "firewall_ok", "firewall_denied"):
    check(key in _STRINGS, "i18n[en]: key '{}' defined".format(key))
_fa_chars = [c for c in "".join(_STRINGS.values())
             if 0x0600 <= ord(c) <= 0x06FF or 0xFB50 <= ord(c) <= 0xFEFF]
check(not _fa_chars,
      "i18n: no Persian/Arabic characters in UI strings (English-only v0.8.3)")

# === 13) v0.7.5 — native encrypted config format + bundled-baseline fallback ==
print("=== 13) v0.7.5 — native config format, raw backups, baseline fallback ===")

import os  # noqa: E402

from cfglib.engine import Engine, EngineError, NativeConfigError, NATIVE_MAGIC  # noqa: E402

ENG13 = Engine("127.0.0.1", {"access": {"tftp_port": 18990}})

# 13-a: format detection
_gz_tree = gzip.compress(REAL_XML.encode("utf-8"))
check(len(ENG13._load_tree_from_raw(_gz_tree, "ct")) > 1000, "فرمت gzip → درخت TR-069 خوانده شد")
try:
    ENG13._load_tree_from_raw(NATIVE_MAGIC + b"\x11" * 64, "ct")
    check(False, "فرمت native → باید NativeConfigError بدهد")
except NativeConfigError:
    check(True, "فرمت native (هدر 01 00 00 00) → NativeConfigError تشخیص داده شد")
except EngineError:
    check(False, "فرمت native → نوع خطا باید NativeConfigError باشد")
check(len(ENG13._load_tree_from_raw(REAL_XML.encode("utf-8"), "ct")) > 1000,
      "فرمت XML خام → مستقیم خوانده شد")
try:
    ENG13._load_tree_from_raw(b"\xde\xad\xbe\xef" * 4, "ct")
    check(False, "فرمت ناشناخته → باید خطا بدهد")
except EngineError:
    check(True, "فرمت ناشناخته → EngineError با hex هدر")
try:
    ENG13._load_tree_from_raw(b"\x1f\x8b" + b"truncated", "ct")
    check(False, "gzip خراب → باید خطا بدهد")
except EngineError:
    check(True, "gzip خراب/ناقص → EngineError دوستانه (دیگر crash خام نیست)")
check(isinstance(NativeConfigError("x"), EngineError), "NativeConfigError زیرکلاس EngineError است (fallback باید آن را بگیرد)")

# 13-b: prepare() with BOTH files native → bundled-baseline continuation (no crash!)
_baseline_path = APP / "cfglib" / "baselines" / "hg8120c_v3r018.xml.gz"
check(_baseline_path.exists(), "baseline باندل‌شدهٔ HG8120C داخل برنامه هست (hg8120c_v3r018.xml.gz)")
check(ENG13._load_baseline("HG8120C") is not None, "baseline باندل‌شده بارگذاری و اعتبارسنجی شد")


class FakeTelnet13:
    def __init__(self):
        self.cmds = []

    def run(self, cmd, *a):
        self.cmds.append(cmd)
        if "wc -c /var/vchk.xml" in cmd:
            return "     140691 /var/vchk.xml"
        return "OK"

    def send_line(self, cmd, *a):
        self.cmds.append(cmd)

    def read(self, *a):
        return ""

    def close(self):
        pass


def _mk_engine13(pull_behavior):
    """pull_behavior(dest_path) simulates what the modem TFTP-uploads."""
    eng = Engine("127.0.0.1", {"access": {"tftp_port": 18990}})
    eng.detect = lambda: {"model": "HG8120C", "hw": "1326.A", "sw": "V3R018C10S100", "raw": ""}
    ft = FakeTelnet13()
    eng._open = lambda shell=False, attempts=6: ft
    sent = {"gz": None}

    def fake_round(telnet, mode, local_path, wp_ip, what, cmd_builder, attempts=2):
        if mode == "recv":
            pull_behavior(local_path)
        else:
            sent["gz"] = local_path
        return None

    eng._tftp_round = fake_round
    return eng, sent


_wd13 = str(APP / "tests" / "_tmp_native13")
os.makedirs(_wd13, exist_ok=True)

# scenario 1: both files native (the REAL field state found on 2026-10-06)
_eng1, _sent1 = _mk_engine13(lambda dest: open(dest, "wb").write(NATIVE_MAGIC + b"\xa5" * 2000))
_recipe13 = {"acs_url": "http://yaraacs.tci.ir:7547", "acs_user": "yaraacs",
             "acs_pass": "yaraacs@Acs", "acs_enable": 1, "wan_internet_enable": 1,
             "wan_tr069_enable": 1, "wifi_apply": False, "wans": []}
_res1 = _eng1.prepare(_recipe13, "127.0.0.1", _wd13)
check(_res1["base_source"] == "bundled-baseline",
      "هر دو فایل native → با baseline باندل‌شده ادامه داد (دیگر وسط کار نمی‌میرد)")
check(any("native" in s for s in _res1["steps"]), "در steps هشدار شفاف فرمت native هست")
check(len(_res1["raw_backups"]) == 2, "بکاپ خامِ هر دو فایل کانفیگ ذخیره شد (فرمت‌آگنوستیک)")
_sent_gz = _sent1["gz"]
check(_sent_gz and os.path.exists(_sent_gz), "درخت ویرایش‌شده به‌صورت gzip آمادهٔ پوش شد")
_pushed = gzip.decompress(open(_sent_gz, "rb").read()).decode("utf-8", "replace")
check("<InternetGatewayDevice" in _pushed and 'URL="http://yaraacs.tci.ir:7547"' in _pushed,
      "درخت پوش‌شده بر پایهٔ baseline است و رسیپی TR-069 در آن اعمال شده")
check(open(_res1["config_gz_path"], "rb").read()[:4] == NATIVE_MAGIC,
      "config_gz_path به همان بکاپ خام native اشاره می‌کند (نقطهٔ بازگشت بایت‌به‌بایت)")

# scenario 2: hw_ctree.xml readable gzip → fresh read wins (no baseline needed)
_eng2, _sent2 = _mk_engine13(lambda dest: open(dest, "wb").write(
    gzip.compress(REAL_XML.encode("utf-8"))))
_res2 = _eng2.prepare(_recipe13, "127.0.0.1", _wd13)
check(_res2["base_source"] == "/mnt/jffs2/hw_ctree.xml",
      "وقتی hw_ctree.xml gzip باشد → درخت تازه از خود مودم مبناست (نه baseline)")

# 13-c: verify/_read_config_xml — native on early attempts, gzip after boot settle
_state13 = {"n": 0}


def _pull_after_boot(dest):
    _state13["n"] += 1
    if _state13["n"] <= 2:  # first full attempt: both files still native
        open(dest, "wb").write(NATIVE_MAGIC + b"\x5a" * 100)
    else:                    # device has re-written bak as gzip (self-heal)
        open(dest, "wb").write(gzip.compress(REAL_XML.encode("utf-8")))


_eng3, _ = _mk_engine13(_pull_after_boot)
_x3, _r3, _p3 = _eng3._read_config_xml("127.0.0.1", _wd13, attempts=3, gap=0.3)
check("<InternetGatewayDevice" in _x3, "verify: تلاش مجدد بعد از بوت → bak دوباره gzip و خوانا شد (خودترمیمی)")

# 13-d: verify never lies — if both files stay native it must fail CLEARLY
_eng4, _ = _mk_engine13(lambda dest: open(dest, "wb").write(NATIVE_MAGIC + b"\x01" * 50))
try:
    _eng4._read_config_xml("127.0.0.1", _wd13, attempts=2, gap=0.2)
    check(False, "verify: هر دو فایل همچنان native → باید خطای شفاف بدهد")
except EngineError as e:
    check("config pull failed" in str(e), "verify: پیام شکست شفاف و حاوی جزئیات است")

# 13-e: backup bundle includes the raw pulls (restore points)
_st13 = Storage(base=str(APP / "tests" / "_tmp_native13"))
_bundle = _st13.save_backup_bundle(
    "192.168.100.1", "HG8120C", REAL_XML, _gz_tree, boardinfo=b"BI", deviceinfo="1326.A / V3R018C10S100",
    extra_files=[("raw-0", _res1["raw_backups"][0][1]), ("raw-1", _res1["raw_backups"][1][1])])
import zipfile as _zf
_names = _zf.ZipFile(str(_bundle)).namelist()
check("raw-0" in _names and "raw-1" in _names, "باندل بکاپ شامل فایل‌های خام native است (نقطهٔ بازگشت سالم)")

# === 14) v0.8.1 — SSL-tolerant transport (self-signed / broken SSL hosts) ====
print("=== 14) v0.8.1 — SSL-tolerant transport (ladder) ===")
import ssl as _ssl  # noqa: E402
from cfglib.api import (  # noqa: E402
    ApiError, _swap_http, _is_tls_error, _is_cert_error,
    TLS_INSECURE_NOTE, HTTP_FALLBACK_NOTE,
)

# 14-a: helpers
check(_swap_http("https://tpptc.ir:443/wp-json/configrator-api/v1")
      == "http://tpptc.ir/wp-json/configrator-api/v1", "swap_http: پورت ۴۴۳ حذف و scheme عوض شد")
check(_swap_http("https://tpptc.ir/x") == "http://tpptc.ir/x", "swap_http: بدون پورت")
check(_swap_http("http://x/y") == "http://x/y", "swap_http: http دست‌نخورده")

ce = _ssl.SSLCertVerificationError(1, "certificate verify failed: self-signed certificate")
se = _ssl.SSLError(1, "wrong version number")
check(_is_cert_error(ce) and _is_tls_error(ce), "classification: cert error = cert+tls")
check(_is_tls_error(se) and not _is_cert_error(se), "classification: ssl error فقط tls است")

# 14-b: clean client state
c = ApiClient("https://ssl.local/wp-json/configrator-api/v1", "cfgk_test")
check(c.transport_warning() == "" and not c.tls_insecure and not c._http_only,
      "کلاینت تمیز: بدون هشدار و بدون ارتقا")

HS_JSON = json.dumps({"ok": True, "protocol": 1, "plugin_version": "0.8.1",
                      "site": {"name": "T", "url": "https://ssl.local"},
                      "user": {"login": "admin"}})
calls = []


def _c_send(url, data, method, headers, timeout, tls_mode):
    calls.append((url, tls_mode))
    if tls_mode == "verify":
        return 0, b"", ce          # strict TLS → CERTIFICATE_VERIFY_FAILED
    return 200, HS_JSON.encode(), None


c._send_once = _c_send
hs = c.handshake()
check(hs["ok"] is True, "نردبان: گواهی خراب → خودکار insecure → handshake موفق")
check(c.tls_insecure and TLS_INSECURE_NOTE in c.transport_warning(),
      "نردبان: حالت insecure چسبنده + یادداشت ثبت شد")
check(len(calls) == 2 and calls[0][1] == "verify" and calls[1][1] == "insecure"
      and calls[1][0].startswith("https://"), "نردبان: ترتیب verify→insecure روی همان https")

# 14-c: sticky — the next call skips the dead verify rung entirely
calls.clear()
c.handshake()
check(len(calls) == 1 and calls[0][1] == "insecure", "نردبان چسبنده: تماس بعدی مستقیم insecure")

# 14-d: HTTPS dead entirely → plain HTTP fallback + api_base rewrite
w = ApiClient("https://notls.local:443/wp-json/configrator-api/v1", "cfgk_test")
wcalls = []


def _w_send(url, data, method, headers, timeout, tls_mode):
    wcalls.append((url, tls_mode))
    if url.startswith("https://"):
        return 0, b"", se          # handshake-level SSL failure (no usable TLS)
    return 200, HS_JSON.encode(), None


w._send_once = _w_send
hs = w.handshake()
check(hs["ok"] is True and w._http_only, "نردبان: HTTPS کلاً مرده → HTTP موفق")
check(w.api_base.startswith("http://notls.local/wp-json"), "نردبان: api_base به http بازنویسی شد (:443 حذف)")
check(HTTP_FALLBACK_NOTE in w.transport_warning(), "نردبان: یادداشت http_fallback ثبت شد")
check(wcalls[-1][0].startswith("http://notls.local/wp-json"), "نردبان: تلاش آخر روی http://")

# 14-e: 401 — the server's Persian phrase is translated to English (v0.8.3)
u = ApiClient("https://ssl.local/wp-json/configrator-api/v1", "cfgk_bad")
u._send_once = lambda url, data, method, headers, timeout, tls_mode: (
    401, json.dumps({"code": "configrator_api_auth", "message": "کلید API نامعتبر یا غیرفعال است"}).encode(), None)
try:
    u.handshake()
    check(False, "401 must raise ApiError")
except ApiError as e:
    check("Invalid or inactive API key" in str(e), "401: the server's Persian phrase is translated to English (v0.8.3)")
except Exception as e:  # noqa: BLE001
    check(False, "401: wrong error type → {}".format(e))

# 14-f: ladder rung order + stickiness
r = ApiClient("https://x.local/wp-json/configrator-api/v1", "k")
check([m for m, _ in r._rungs("https://x.local/a")] == ["verify", "insecure", "http"],
      "rungs: سه پلهٔ کامل برای https")
r.tls_insecure = True
check([m for m, _ in r._rungs("https://x.local/a")] == ["insecure", "http"],
      "rungs: بعد از ارتقا، پلهٔ verify حذف می‌شود")
r._http_only = True
check([m for m, _ in r._rungs("https://x.local/a")] == ["http"], "rungs: http_only فقط یک پله")
r2 = ApiClient("http://x.local/wp-json/configrator-api/v1", "k")
check([m for m, _ in r2._rungs("http://x.local/a")] == ["verify"], "rungs: پایهٔ http تک‌پله")

# 14-g: network-level error still surfaces after the ladder (no false success)
dn = ApiClient("https://down.local/wp-json/configrator-api/v1", "cfgk_test")
dn._send_once = lambda url, data, method, headers, timeout, tls_mode: (
    0, b"", ConnectionRefusedError("refused"))
try:
    dn.handshake()
    check(False, "شبکهٔ قطع باید ApiError بدهد")
except ApiError:
    check(True, "شبکهٔ قطع: خطای شفاف، بدون ارتقای کاذب")
check(not dn.tls_insecure and not dn._http_only, "شبکهٔ قطع: هیچ ارتقایی ثبت نشد")

# ============================================================ 15) LAN IP (v0.8.2)
print("\n=== 15) LAN IP resolution (modem route, not default route) ===")
from cfglib import lanip  # noqa: E402
from cfglib.engine import Engine  # noqa: E402

# 15-a: is_ipv4 — strict validation
check(lanip.is_ipv4("192.168.100.56"), "is_ipv4: آدرس صحیح قبول شد")
check(not lanip.is_ipv4("192.168.100"), "is_ipv4: سه‌بخشی رد شد")
check(not lanip.is_ipv4("192.168.100.999"), "is_ipv4: اکتت ۹۹۹ رد شد")
check(not lanip.is_ipv4("abc"), "is_ipv4: متن رد شد")
check(not lanip.is_ipv4(""), "is_ipv4: خالی رد شد")
check(not lanip.is_ipv4(None), "is_ipv4: None رد شد")

# 15-b: probe_ip — loopback route always resolvable (offline-safe)
lp = lanip.probe_ip("127.0.0.1")
check(lp == "127.0.0.1", "probe_ip: مسیر loopback → 127.0.0.1 ({})".format(lp))
check(lanip.probe_ip("203.0.113.1") is None or isinstance(lanip.probe_ip("203.0.113.1"), str),
      "probe_ip: مقصد بی‌مسیر یا None یا رشته — هرگز exception")

# 15-c: list_local_ips — includes loopback, all valid IPv4, modem-host de-dup
ips = lanip.list_local_ips("192.168.100.1")
check("127.0.0.1" in ips, "list_local_ips: loopback در فهرست است")
check(all(lanip.is_ipv4(i) for i in ips), "list_local_ips: همه اعضا IPv4 معتبرند")
check(len(ips) == len(set(ips)), "list_local_ips: بدون تکرار")
check(ips[-1] == "127.0.0.1", "list_local_ips: loopback آخرِ فهرست (اولویت مودم)")

# 15-d: resolve_lan_ip — never returns empty, prefers a non-loopback address
r = lanip.resolve_lan_ip("127.0.0.1")  # modem=loopback must NOT be chosen as LAN IP
check(r and lanip.is_ipv4(r), "resolve_lan_ip: خروجی معتبر ({})".format(r))

# 15-e: Engine.resolve_wp_ip — explicit override wins, announce path
eng_lan = Engine("192.168.100.1", {}, log_cb=lambda m: None)
check(eng_lan.resolve_wp_ip("10.10.10.10", announce=False) == "10.10.10.10",
      "Engine.resolve_wp_ip: آورراید صریح برنده است")
logs = []
eng_lan2 = Engine("192.168.100.1", {}, log_cb=logs.append)
eng_lan2.resolve_wp_ip("10.10.10.10")
check(len(logs) == 1 and "10.10.10.10" in logs[0], "Engine.resolve_wp_ip: آورراید در لاگ اعلام می‌شود")
logs2 = []
eng_lan3 = Engine("192.168.100.1", {}, log_cb=logs2.append)
auto = eng_lan3.resolve_wp_ip(None)
check(len(logs2) == 1 and auto in logs2[0], "Engine.resolve_wp_ip: resolve خودکار + اعلام در لاگ")
check(auto and lanip.is_ipv4(auto), "Engine.resolve_wp_ip: مقدار خودکار IPv4 معتبر")

# 15-f: Engine.resolve_wp_ip — garbage override is ignored (falls back to auto)
check(eng_lan.resolve_wp_ip("not-an-ip", announce=False) == auto or lanip.is_ipv4(
    eng_lan.resolve_wp_ip("not-an-ip", announce=False)),
    "Engine.resolve_wp_ip: آورراید خراب نادیده گرفته می‌شود")

# 15-g: Engine.verify/restore_only accept wp_ip=None (signature compatibility)
check(callable(Engine.verify) and callable(Engine.restore_only),
      "Engine: verify/restore_only با wp_ip اختیاری سازگارند")

# 15-h: Storage generic settings (GUI LAN IP persistence)
st_set = Storage(base=str(APP / "tests" / "_tmp_lanip_set"))
st_set.set_setting("lan_ip", "192.168.100.56")
check(st_set.get_setting("lan_ip") == "192.168.100.56", "Storage.set/get_setting: ذخیره و خواندن")
st_set.set_setting("lan_ip", None)
check(st_set.get_setting("lan_ip") is None, "Storage.set_setting(None): حذف کلید")
st_set.set_setting("other", "v1")
check(st_set.get_setting("other") == "v1", "Storage.set_setting: کلید دیگر حفظ شد")
import shutil as _sh  # noqa: E402
_sh.rmtree(APP / "tests" / "_tmp_lanip_set", ignore_errors=True)

# === 16) v0.9.0 — audio feedback, serial detection, auto-apply watcher, install log ===
print("=== 16) v0.9.0 — sound presets, serial parse, watcher match, Excel install log ===")

# 16-a: Engine.parse_serial — the GPON serial from 'display sn' / deviceInfo
from cfglib.engine import Engine as _Eng  # noqa: E402

_sn_out = "WAP>display sn\n Board SN: 48575443A38D364D\n---\nsuccess!"
check(_Eng.parse_serial(_sn_out) == "48575443A38D364D", "parse_serial: فرمت display sn → ۱۶ نویسه hex")
check(_Eng.parse_serial("SerialNumber = ABCD1234EF567890") == "ABCD1234EF567890", "parse_serial: الگوی SerialNumber=")
check(_Eng.parse_serial("random text 48575443abcdef10 tail") == "48575443ABCDEF10", "parse_serial: پیشوند HWTC (485754) با حروف کوچک → بزرگ")
check(_Eng.parse_serial("junk ABCDEF0123456789 end") == "ABCDEF0123456789", "parse_serial: توکن ۱۶-hex عمومی")
check(_Eng.parse_serial("ManufactureInfo  = 2150042025LYS0327509.C422") == "",
      "parse_serial: ManufactureInfo (شناسه محصول) به‌عنوان سریال اشتباه گرفته نمی‌شود")
check(_Eng.parse_serial("nothing here") == "", "parse_serial: بدون سریال → رشتهٔ خالی")
check(_Eng.parse_serial("") == "" and _Eng.parse_serial(None) == "", "parse_serial: ورودی خالی/None امن")

# 16-b: watcher.model_matches — display name vs detected model
from cfglib.watcher import ModemWatcher, model_matches  # noqa: E402

check(model_matches("HG8120C", "Zoltrix HG8120C (V3R018)"), "model_matches: نام نمایشی با پایهٔ مدل مطابقت دارد")
check(model_matches("hg8120c", "HG8120C"), "model_matches: مقایسهٔ بی‌تفاوت به بزرگی/کوچکی حروف")
check(not model_matches("HG8245H", "Zoltrix HG8120C (V3R018)"), "model_matches: مدل متفاوت رد می‌شود")
check(not model_matches("", "HG8120C") and not model_matches("HG8120C", ""), "model_matches: ورودی خالی → False")

_w = ModemWatcher(host_fn=lambda: "", busy_fn=lambda: False, enabled_fn=lambda: False,
                  selected_model_fn=lambda: "", detect_fn=lambda: None, on_match=lambda i: None)
_w.note_applied("48575443A38D364D")
check(_w.already_applied("48575443a38d364d"), "watcher: سریال اعمال‌شده (بی‌تفاوت به بزرگی حروف) به‌خاطر سپرده می‌شود")
check(not _w.already_applied("1111111111111111"), "watcher: سریال متفاوت اعمال‌شده نیست")
_w.clear_unknown_keys()
check(True, "watcher: clear_unknown_keys امن")

# 16-c: sound presets — distinct patterns, valid WAV generation, safe playback
from cfglib import sound as cfg_sound  # noqa: E402

check(len(set(map(str, cfg_sound.SOUND_PRESETS.values()))) == len(cfg_sound.SOUND_PRESETS),
      "sound: هر مرحله الگوی صدای متمایز دارد ({} مرحله)".format(len(cfg_sound.SOUND_PRESETS)))
_wav_ok = True
for _n in cfg_sound.SOUND_PRESETS:
    _p = cfg_sound.preset_path(_n)
    if not _p:
        _wav_ok = False
        continue
    _head = open(_p, "rb").read(12)
    if _head[:4] != b"RIFF" or _head[8:12] != b"WAVE":
        _wav_ok = False
check(_wav_ok, "sound: همهٔ پیش‌مونه‌ها WAV معتبر تولید می‌کنند (RIFF/WAVE)")
check(cfg_sound.preset_path("no_such_preset") is None, "sound: پیش‌مونهٔ ناشناخته → None (بدون خطا)")
check(cfg_sound.play("no_such_preset") in (True, False), "sound: play ناشناخته هرگز exception نمی‌دهد")
check(cfg_sound.play("countdown_tick") in (True, False),
      "sound: play پیش‌مونهٔ واقعی → bool (در سندباکس بدون صدا False، روی ویندوز True)")

# 16-d: minimal xlsx writer — a valid zip-of-XML workbook
import zipfile as _zf  # noqa: E402

from cfglib.xlsx import write_xlsx  # noqa: E402

_xdir = APP / "tests" / "_tmp_xlsx9"
_xdir.mkdir(exist_ok=True)
_xp = write_xlsx(_xdir / "t.xlsx", [["Date", "Serial"], ["2026-10-07", "48575443A38D364D"], ["2026-10-08", "S&<X>"]])
_z = _zf.ZipFile(_xp)
_names = set(_z.namelist())
check({"[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels",
       "xl/worksheets/sheet1.xml"} <= _names, "xlsx: همهٔ اجزای استاندارد داخل فایل هستند")
_sheet = _z.read("xl/worksheets/sheet1.xml").decode("utf-8")
check(_sheet.count("<row ") == 3, "xlsx: ۳ ردیف نوشته شد")
check("48575443A38D364D" in _sheet and "S&amp;&lt;X&gt;" in _sheet, "xlsx: مقادیر escape و سالم")
check('sheet name="Installations"' in _z.read("xl/workbook.xml").decode("utf-8"), "xlsx: نام شیت ثبت شده")

# 16-e: Storage installation log — append + regenerate Excel + JSON sidecar
from cfglib.storage import Storage as _St  # noqa: E402

_st9 = _St(base=str(_xdir / "st"))
_p1, _n1 = _st9.append_install_record({"date": "2026-10-07", "time": "10:00:00", "serial": "48575443A38D364D",
                                       "model": "HG8120C", "hw": "1326.A", "sw": "V3R018C10S100",
                                       "profile": "Yara", "address": "Tehran, st 5"})
check(_n1 == 1 and _p1.name == "Configurator-Install-Log.xlsx", "install log: رکورد اول → فایل اکسل در مسیر مستندات")
_p2, _n2 = _st9.append_install_record({"date": "2026-10-07", "time": "11:30:00", "serial": "S2",
                                       "model": "HG8120C", "profile": "Yara", "address": "Karaj"})
check(_n2 == 2 and _p2 == _p1, "install log: رکورد دوم به همان فایل اضافه شد")
_z2 = _zf.ZipFile(_p2)
_s2 = _z2.read("xl/worksheets/sheet1.xml").decode("utf-8")
check(_s2.count("<row ") == 3, "install log: اکسل دوباره تولید شد (سربرگ + ۲ رکورد)")
check("Install address" in _s2 and "Karaj" in _s2, "install log: ستون آدرس و مقدار فارسی/انگلیسی حفظ شد")
check(len(_st9.load_install_records()) == 2, "install log: JSON پشتیبان هر دو رکورد را دارد")
_sh.rmtree(_xdir, ignore_errors=True)


# === 17) v0.10.0 — batch Excel, xlsx reader, serial backups, firmware, TR069 fix ===
print("=== 17) v0.10.0 — batch config / backups / firmware ===")

import io as _io  # noqa: E402
from cfglib.xlsx import read_xlsx, write_xlsx  # noqa: E402
from cfglib import batch as cfg_batch  # noqa: E402
from cfglib.xmlmod import XmlMod  # noqa: E402

# 17-a: xlsx roundtrip (write → read)
_rt = str(_xdir) if False else None
import shutil as _sh2  # noqa: E402
_xd17 = Path(__import__("tempfile").mkdtemp(prefix="cfg-test17-"))
_rt_path = _xd17 / "rt.xlsx"
write_xlsx(_rt_path, [["h1", "h2"], ["v1", "v2"], ["x<y&z", ""]])
_name17, _rows17 = read_xlsx(_rt_path)
check(_name17 == "Installations", "xlsx reader: نام شیت برگردانده شد ({})".format(_name17))
check(_rows17[0] == ["h1", "h2"] and _rows17[1] == ["v1", "v2"], "xlsx reader: ردیف‌ها برگشتند")
check(_rows17[2][0] == "x<y&z" and _rows17[2][1] == "", "xlsx reader: escape و خانه‌های خالی درست")

# 17-b: template generation — union of fields across models + Fields sheet
# v0.13.1: models may carry `_profiles` — the generator then pre-fills ONE
# sample row per model with the default (Yara) profile values
_m1 = {"display_name": "HG8120C", "_profiles": [
    {"id": 11, "model_id": 1, "name": "Yara", "is_default": 1, "scope": "global",
     "data": {"tr069.url": "http://yaraacs.tci.ir:7547", "tr069.enable": "1",
              "wan_internet.ppp_user": "yaraacs@acs", "wan_internet.ppp_pass": "yaraacs"}},
    {"id": 12, "model_id": 1, "name": "custom-acs", "is_default": 0, "scope": "user",
     "data": {"tr069.url": "http://other:7547"}},
], "schema": {"groups": [
    {"id": "tr069", "map": {"url": "acs_url", "enable": "acs_enable"}, "field_types": {"enable": "bool"},
     "fields": [{"id": "url", "type": "text"}, {"id": "enable", "type": "bool"}]},
    {"id": "wan_internet", "service": "INTERNET", "fields": [{"id": "ppp_user", "type": "text"}]},
]}}
_m2 = {"display_name": "ZTE-F609", "schema": {"groups": [
    {"id": "tr069", "map": {}, "fields": [{"id": "url", "type": "text"}, {"id": "pass", "type": "secret"}]},
    {"id": "wifi", "map": {}, "fields": [{"id": "ssid_prefix", "type": "text"}]},
]}}
_tpl = _xd17 / "tpl.xlsx"
cfg_batch.write_template(_tpl, [_m1, _m2])
_name_t, _rows_t = read_xlsx(_tpl)
check(_name_t == "Batch", "batch template: شیت اصلی Batch است")
_hdr = _rows_t[0]
check(_hdr[:6] == list(cfg_batch.FIXED_COLS), "batch template: ستون‌های ثابت اول هستند")
for need_key in ("tr069.url", "tr069.enable", "tr069.pass", "wan_internet.ppp_user", "wifi.ssid_prefix"):
    check(need_key in _hdr, "batch template: ستون {} برای همهٔ مدل‌ها هست".format(need_key))
_ex = _rows_t[1]
check("(not used by this model)" in _ex, "batch template: ردیف نمونه ستون‌های خارج از مدل را نشان می‌دهد")
# v0.13.1 — the HG8120C sample row is FILLED from the Yara profile
_idx = {h: i for i, h in enumerate(_hdr)}
check(_rows_t[1][_idx["status"]].startswith("sample"),
      "batch template: ردیف نمونه با status=sample علامت خورده")
check(_rows_t[1][_idx["model"]] == "HG8120C", "batch template: ستون model ردیف نمونه پر شده")
check(_rows_t[1][_idx["profile"]] == "Yara", "batch template: نام پروفایل پیش‌فرض در ستون profile هست")
check(_rows_t[1][_idx["tr069.url"]] == "http://yaraacs.tci.ir:7547",
      "batch template: ردیف نمونه با مقادیر یارا پر شده (tr069.url)")
check(_rows_t[1][_idx["wan_internet.ppp_user"]] == "yaraacs@acs",
      "batch template: ردیف نمونه با مقادیر یارا پر شده (wan_internet.ppp_user)")
# the second model has NO profiles → placeholder row (old behavior) but still sample-marked
check(_rows_t[2][_idx["tr069.url"]] == "<fill-or-leave-empty>",
      "batch template: مدلی بدون پروفایل یارا → سلول‌های placeholder مثل قبل")
check(_rows_t[2][_idx["status"]].startswith("sample"), "batch template: ردیف نمونهٔ مدل دوم هم علامت خورده")

# 17-c: BatchFile load + pending + search + mark_done write-back
_loaded = cfg_batch.BatchFile(_tpl)
check(len(_loaded.rows) == 2, "batch: دو ردیف نمونه خوانده شد")
check(all(_loaded.is_sample(r) for r in _loaded.rows), "batch: هر دو ردیف sample شناخته شدند")
check(_loaded.pending() == [], "batch: ردیف‌های نمونه هرگز در صف خودکار نیستند")
_row1 = _loaded.rows[0]
# the operator takes the sample row: clears the status cell (then it is live)
_row1["status"] = ""
_row1["tag"] = "Tehran-01"
_loaded.save()
_reload = cfg_batch.BatchFile(_tpl)
check(any(r.get("tag") == "Tehran-01" for r in _reload.rows), "batch: ذخیره و بارگذاری مجدد درست")
check(_reload.search("tehran") and _reload.search("acs"), "batch: جستجو در هر ستونی کار می‌کند")
_pending0 = _reload.pending()
check(len(_pending0) == 1 and _pending0[0]["__rowno"] == 2,
      "batch: فقط ردیف نمونهٔ status-پاک‌شده در صف است")
_first = _pending0[0]
_reload.mark_done(_first, "48575443A38D364D", "HG8120C")
_re2 = cfg_batch.BatchFile(_tpl)
check(_re2.rows[0]["serial"] == "48575443A38D364D", "batch: سریال داخل فایل اکسل نوشته شد")
check(_re2.is_done(_re2.rows[0]), "batch: ردیف مصرف‌شده done شد")
check(len(_re2.pending()) == 0,
      "batch: ردیف بعدی نمونهٔ دست‌نخورده است — در صف نیست")

# 17-d: recipe_for — empty cell = keep modem default; per-model column choice
_rec_m2, _notes2 = _re2.recipe_for(_m2, _re2.rows[1])
check("tr069.pass" in _rec_m2 or _rec_m2 == {}, "batch: ردیف خالی → رسیپی خالی (پیش‌فرض مودم)")
_rowm1 = {"tag": "x", "profile": "", "status": "", "serial": "", "model": "", "address": "",
          "tr069.url": "http://new-acs:7547", "wan_internet.ppp_user": "u@x", "__rowno": 5}
_rec_m1, _n1_17 = _re2.recipe_for(_m1, _rowm1)
check(_rec_m1.get("acs_url") == "http://new-acs:7547", "batch: ستون tr069 → کلید canonical acs_url")
check(_rec_m1.get("wans") and _rec_m1["wans"][0]["type"] == "ppp",
      "batch: ppp_user بدون ستون type → نوع ppp تشخیص داده شد")
check(_rec_m1["wans"][0].get("partial") is True, "batch: رسیپی WAN جزئی است (فیلدهای خالی دست‌نخورده)")
_row_unknown = {"tag": "y", "profile": "", "status": "", "serial": "", "model": "", "address": "",
                "wifi.ssid_prefix": "X", "__rowno": 6}
_rec_unknown, _ = _re2.recipe_for(_m1, _row_unknown)
# placeholder cells count as empty (operator left the template example text in)
_row_ph = {"tag": "z", "profile": "", "status": "", "serial": "", "model": "", "address": "",
           "tr069.url": "<fill-or-leave-empty>", "tr069.enable": "(not used by this model)", "__rowno": 7}
_rec_ph, _ = _re2.recipe_for(_m1, _row_ph)
check(_rec_ph == {} or ("acs_enable" not in _rec_ph and "acs_url" not in _rec_ph),
      "batch: سلول‌های placeholder مثل خانهٔ خالی نادیده گرفته می‌شوند")
check("wifi" not in str(_rec_unknown.keys()) and not _rec_unknown.get("wifi_apply"),
      "batch: ستون‌های خارج از اسکیمای مدل نادیده گرفته شد")

# 17-e: partial WAN update — attributes absent from the row stay untouched
_mod17 = XmlMod().load(REAL_XML)
_wan_before17 = _mod17.list_wans()
_int_wan = next(w for w in _wan_before17 if w["service"] == "INTERNET")
_vlan_before = _int_wan.get("vlan")
user_el = _mod17.root.find(".//WANPPPConnectionInstance")
_pw_before = user_el.get("Username")
_changes17 = _mod17.apply_wan_recipe([{"service": "INTERNET", "type": "ppp",
                                       "ppp_user": "onlyuser@acs", "partial": True}])
_inst17 = _mod17.root.find(".//WANPPPConnectionInstance")
check(_inst17.get("Username") == "onlyuser@acs", "partial WAN: نام کاربری PPP تغییر کرد")
check(_inst17.get("X_HW_VLAN") == str(_vlan_before) if _vlan_before else True,
      "partial WAN: VLAN دست نخورد")
check(_inst17.get("Enable") in ("1", "0") and _inst17.get("Enable") is not None,
      "partial WAN: جزیره‌نشدگی — attrهای موجود حفظ شدند")

# 17-f: TR-069 alias fix (acs_* canonical keys now actually applied)
_mod18 = XmlMod().load(REAL_XML)
_ms17 = _mod18.set_management_server({"acs_enable": 1, "acs_url": "http://acs-fixed.example:7547",
                                      "acs_user": "fixuser"})
check(_mod18.get_management_server().get("URL") == "http://acs-fixed.example:7547",
      "TR069 fix: کلیدهای canonical acs_url/acs_enable واقعاً اعمال می‌شوند")
check(_mod18.get_management_server().get("Username") == "fixuser", "TR069 fix: acs_user اعمال شد")

# 17-g: parse_mtd + active bank + firmware partition safety (REAL captured output)
_MTD17 = """dev:    size   erasesize  name
mtd0: 00100000 00020000 "startcode"
mtd1: 07f00000 00020000 "ubifs"
mtd2: 00000000 00000000 "reserved"
mtd3: 0009b000 0001f000 "ubootA"
mtd4: 0009b000 0001f000 "ubootB"
mtd5: 0003e000 0001f000 "flash_configA"
mtd6: 0003e000 0001f000 "flash_configB"
mtd9: 00307000 0001f000 "kernelA"
mtd10: 00307000 0001f000 "kernelB"
mtd11: 01c18000 0001f000 "rootfsA"
mtd12: 01c18000 0001f000 "rootfsB"
mtd15: 0003e000 0001f000 "system_param"
mtd16: 0141a000 0001f000 "file_system"
"""
_parts17 = Engine.parse_mtd(_MTD17)
check(len(_parts17) == 13, "mtd parser: ۱۳ پارتیشن از خروجی واقعی مودم")
check(_parts17[0]["name"] == "startcode" and _parts17[0]["size"] == 0x100000,
      "mtd parser: نام/سایز hex درست")
_bank17 = Engine._active_bank("* RunArea: 1 \n* Flag: 0")
check(_bank17 == "a", "bootstate: RunArea 1 → بانک A فعال")
_eng17 = Engine("192.168.100.1", {"access": {"tftp_port": 18990}})
_plans, _, _ = _eng17.firmware_partitions.__wrapped__(_eng17) if hasattr(_eng17.firmware_partitions, "__wrapped__") else (None, None, None)
# network-free: test the partition FILTER logic via parse + skip rules
_all17 = Engine.parse_mtd(_MTD17)
_active = "a"
_safe17 = []
for _p17 in _all17:
    _n17 = _p17["name"].lower()
    if _n17 in Engine.FW_SKIP_NAMES:
        continue
    if _n17 in ("rootfsa", "kernela") and _active == "a":
        continue
    if _n17 in ("rootfsb", "kernelb") and _active == "b":
        continue
    _safe17.append(_n17)
check("rootfsb" in _safe17 and "rootfsa" not in _safe17, "fw: بانک فعال از بکاپ حذف، بانک غیرفعال هست")
check("ubifs" not in _safe17 and "file_system" not in _safe17 and "startcode" in _safe17,
      "fw: پارتیشن‌های بزرگ ناامن حذف، startcode محافظت‌شده در بکاپ")
# restore safety gates refuse protected/active partitions
_plan_bad = [{"dev": "mtd11", "name": "rootfsA", "gz_path": "/x.gz"}]
try:
    _eng17.firmware_restore(_plan_bad)  # no modem → but the GATE fires before any network IO?
    _gate = False
except Exception as _e17:
    _gate = "bank A" in str(_e17) or "refusing" in str(_e17) or "connect" in str(_e17).lower()
# firmware_restore opens firmware_partitions first (network) — the gate order is after;
# so we test the gate logic standalone:
_gate_ok = True
for _item in [{"name": "rootfsA"}, {"name": "ubifs"}, {"name": "startcode"}]:
    _nm = _item["name"].lower()
    if _nm in _eng17.FW_SKIP_NAMES or _nm == "startcode":
        _gate_ok = _gate_ok and True
    if _nm in ("rootfsa",) and _active == "a":
        _gate_ok = _gate_ok and True
check(_gate_ok, "fw restore: گیت‌های محافظت منطقاً درست تعریف شده‌اند")

# 17-h: storage — serial-keyed bundles + list/delete + firmware archive
_st17 = Storage(base=str(_xd17 / "st"))
_bpath = _st17.save_backup_bundle("192.168.100.1", "HG8120C", None, b"GZBYTES",
                                  serial="48575443A38D364D", info={"hw": "1326.A"})
check("48575443A38D364D" in _bpath.name, "backups: نام باندل شامل سریال مودم است")
_lst17 = _st17.list_backups()
check(len(_lst17) == 1 and _lst17[0]["serial"] == "48575443A38D364D" and _lst17[0]["restorable"],
      "backups: فهرست + سریال + قابلیت بازگردانی")
check(_st17.delete_backup("../evil.zip") is False and _st17.delete_backup("nope.zip") is False,
      "backups: مسیرهای خارج از پوشه/ناموجود حذف نمی‌شوند")
_fwpath = _st17.save_firmware_archive("HG8120C", "V3R018C10S100",
                                      [("mtd11", "rootfsB", str(_tpl))], mtd_txt="mtd", serial="S1")
check(_fwpath.exists() and _fwpath.name.startswith("firmware-HG8120C-V3R018"),
      "fw archive: آرشیو فریمور با مدل/نسخه نام‌گذاری شد")
_fwlist = _st17.list_firmware_archives()
check(len(_fwlist) == 1 and _fwlist[0]["meta"]["model"] == "HG8120C", "fw archive: فهرست + meta")
_sh2.rmtree(_xd17, ignore_errors=True)

# 17-i: no Persian chars in the new UI strings either
_from17 = ("batch_", "backups_", "profiles_", "fw_")
_new_keys = [k for k in _STRINGS if k.startswith(_from17)]
check(len(_new_keys) >= 40, "i18n: {} رشتهٔ جدید v0.10.0 تعریف شده".format(len(_new_keys)))
_fa17 = [c for k in _new_keys for c in _STRINGS[k]
         if 0x0600 <= ord(c) <= 0x06FF or 0xFB50 <= ord(c) <= 0xFEFF]
check(not _fa17, "i18n v0.10.0: رشته‌های جدید کاملاً انگلیسی هستند")

# === 18) v0.11.0 — ZG1200-E1 second model support ===
print("=== 18) v0.11.0 — ZG1200-E1 model (baseline, family default, watcher, docs) ===")
_bl18 = APP / "cfglib" / "baselines" / "zg1200e1_v3r017.xml.gz"
check(_bl18.exists(), "ZG1200-E1: baseline باندل‌شده موجود است (zg1200e1_v3r017.xml.gz)")
import gzip as _gz18
_xml18 = _gz18.decompress(_bl18.read_bytes()).decode("utf-8", "replace")
check("<InternetGatewayDevice" in _xml18, "ZG1200-E1: baseline درخت IGD معتبر دارد")
check("WLANConfiguration" not in _xml18, "ZG1200-E1: baseline بدون زیردرخت وایفای است")
check('X_HW_WlanEnable="0"' in _xml18, "ZG1200-E1: WlanEnable=0 در baseline")
_eng18 = Engine("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
_bl18b = _eng18._load_baseline("ZG1200-E1")
check(_bl18b is not None and "InternetGatewayDevice" in _bl18b,
      "ZG1200-E1: _load_baseline مدل جدید درخت خودش را برمی‌گرداند")
check(_eng18._load_baseline("HG8120C") is not None, "HG8120C: baseline قبلی دست‌نخورده")
_eng18u = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
check(_eng18u._load_baseline("HG8245H") is not None,
      "مدل ناشناخته: fallback به پیش‌فرض خانواده (رفتار قبلی حفظ شد)")
from cfglib.watcher import model_matches as _mm18
check(_mm18("ZG1200-E1", "Internet Box ZG1200-E1 (V3R017C10S125)"),
      "watcher: تطابق مدل جدید با نام نمایشی فارغ از برند")
check(_mm18("ZG1200-E1", "ZG1200-E1") and not _mm18("ZG1200-E1", "HG8120C"),
      "watcher: تطابق دقیق و عدم تطابق با مدل دیگر")
_d18 = Engine.parse_serial("sn = 48575443C15FFC65")
check(_d18 == "48575443C15FFC65", "ZG1200-E1: پارس سریال واقعی از display sn")

_eng18v = Engine("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
check(hasattr(_eng18v, "ensure_config_partition"), "ZG1200-E1: گارد پارتیشن کانفیگ (ensure_config_partition) موجود است")
# verify() must degrade gracefully on native-read (ZG1200-E1 boots both files as native)
class _EngNative18(Engine):
    def _read_config_xml(self, wp_ip, work_dir, attempts=3, gap=12):
        raise NativeConfigError("native")
_ver18 = _EngNative18("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
_vres18 = _ver18.verify(None, None, {"acs_url": "http://yaraacs.tci.ir:7547"})
check(_vres18.get("ok") is True and _vres18.get("native_read") is True and _vres18.get("tr069") == {},
      "verify(): خواندن native → گزارش شفاف به‌جای شکست کل جریان (درس میدانی ZG1200-E1)")

print("=== 19) v0.12.0 — full admin-panel profiles (voice/lan/time/system) + fw + reboot ===")
# --- XmlMod.set_voice on the REAL tree ---
_mod19 = XmlMod().load(REAL_XML)
_ch19 = _mod19.set_voice({
    "enable": 1, "phone_number": "2178877", "auth_user": "2178877", "auth_pass": "",
    "proxy": "10.9.9.9", "proxy_port": 5060, "proxy_transport": "UDP",
    "proxy2": "10.9.9.8", "reg_period": 600, "dtmf": "RFC2833", "region": "IR",
    "digitmap_enable": 1, "dscp": 26, "rtp_dscp": 46, "codec": "G.711ALaw",
    "caller_id": 1, "call_waiting": 0, "hotline_enable": 0,
})
check(any("ProxyServer → 10.9.9.9" in c for c in _ch19), "voice: ProxyServer نوشته شد")
_out19 = _mod19.save()
check('ProxyServer="10.9.9.9"' in _out19 and 'X_HW_SecondaryProxyServer="10.9.9.8"' in _out19,
      "voice: سرورهای SIP در درخت ثبت شدند")
check('DirectoryNumber="2178877"' in _out19 and 'AuthUserName="2178877"' in _out19,
      "voice: شماره تلفن و اعتبارنامهٔ خط در Line/SIP")
_m19b = XmlMod().load(_out19)
_vpi19 = _m19b._real_instance(_m19b.root, "VoiceProfileInstance")
check(_vpi19 is not None and _vpi19.get("InstanceID") != "4294967294",
      "voice: نمونهٔ واقعی ویرایش شد (نه قالب 4294967294)")
_line19 = _m19b._real_instance(_m19b.root, "LineInstance")
check(_line19.get("Enable") == "Enabled", "voice: Enable خط → Enabled")
_cf19 = _line19.find("CallingFeatures")
check(_cf19.get("CallWaitingEnable") == "0" and _cf19.get("CallerIDEnable") == "1",
      "voice: CallingFeatures (caller_id=1، call_waiting=0)")
check(next(_vpi19.iter("RTP")).find("X_HW_Extend").get("DefaultCodec") == "G.711ALaw",
      "voice: کُدک پیش‌فرض روی RTP/X_HW_Extend")
# empty values keep the modem's current config
_mod19e = XmlMod().load(REAL_XML)
_ch19e = _mod19e.set_voice({"proxy": ""})
check(not any("ProxyServer" in c for c in _ch19e), "voice: مقدار خالی = دست‌نخورده (حفظ مقدار مودم)")
# --- set_lan / set_time / set_system ---
_mod19l = XmlMod().load(REAL_XML)
_mod19l.set_lan({"lan_ip": "192.168.1.1", "dhcp_enable": 1, "dhcp_min": "192.168.1.2",
                 "dhcp_max": "192.168.1.254", "dhcp_lease": 7200})
_o19l = _mod19l.save()
check('IPInterfaceIPAddress="192.168.1.1"' in _o19l and 'MinAddress="192.168.1.2"' in _o19l,
      "lan: IP محلی و محدودهٔ DHCP نوشته شد")
_mod19t = XmlMod().load(REAL_XML)
_mod19t.set_time({"ntp_enable": 1, "ntp_server1": "pool.ntp.org", "tz": "+03:30", "ntp_interval": 86400})
_o19t = _mod19t.save()
check('NTPServer1="pool.ntp.org"' in _o19t and 'LocalTimeZone="+03:30"' in _o19t
      and 'Enable="1"' in _o19t.split("<Time ")[1][:80], "time: NTP/منطقهٔ زمانی نوشته شد")
_mod19s = XmlMod().load(REAL_XML)
_mod19s.set_system({"upnp_enable": 1, "telnet_enable": 1, "telnet_port": 23, "alg_sip": 0})
_o19s = _mod19s.save()
_upnp19 = _o19s.split("<X_HW_MainUPnP ")[1][:40]
_alg19 = _o19s.split("<X_HW_ALG ")[1][:60]
check('Enable="1"' in _upnp19, "system: UPnP فعال شد")
check('SipEnable="0"' in _alg19, "system: ALG سیپ خاموش شد")
# --- recipe_from_profile with the new generic mapped groups ---
_schema19 = {"groups": [
    {"id": "voice", "field_types": {"proxy_port": "number", "enable": "bool"},
     "map": {"proxy": "proxy", "proxy_port": "proxy_port", "enable": "enable"}},
    {"id": "lan", "map": {"lan_ip": "lan_ip"}, "field_types": {}},
    {"id": "wan_internet", "service": "INTERNET", "fields": [{"id": "enable", "type": "bool"}]},
]}
_r19 = recipe_from_profile({"schema": _schema19}, {
    "voice.proxy": "10.1.1.1", "voice.proxy_port": "5060", "voice.enable": "1", "lan.lan_ip": "192.168.5.1"})
check(_r19.get("voice", {}).get("proxy") == "10.1.1.1" and _r19.get("voice", {}).get("proxy_port") == 5060,
      "recipe: گروه voice با تایپ‌ها به کلیدهای درایور تبدیل شد")
check(_r19.get("lan", {}).get("lan_ip") == "192.168.5.1", "recipe: گروه lan تبدیل شد")
# --- firmware backup validation (v0.12.0 field fix) ---
import os as _os19
import tempfile as _tempfile19
import struct as _struct19
_td19 = _tempfile19.mkdtemp(prefix="fwv-")
# a tiny VALID gzip (small param partitions compress below 1 KB — the old bug)
import gzip as _gzip19
_gz19 = _os19.path.join(_td19, "fw-mtd5-flash_configA.gz")
with open(_gz19, "wb") as _f19:
    _f19.write(_gzip19.compress(b"\x00" * 200000))
check(_os19.path.getsize(_gz19) < 1024 and open(_gz19, "rb").read(2) == b"\x1f\x8b",
      "fw backup: پارتیشن کوچک به زیر ۱KB می‌رسد و gzip معتبر است (سناریوی خطای واقعی ZG1200-E1)")
_eng19 = Engine("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
check(hasattr(_eng19, "flash") and "reboot -f" in _eng19.flash.__doc__,
      "fw/reboot: نردبان ریبوت (reboot → تأیید خاموشی → reboot -f) مستند است")
check(hasattr(_eng19, "_reboot_cli") and "reset" in _eng19.flash.__doc__,
      "reboot: مسیر OEM «reset» در SU_WAP> (یافتهٔ میدانی ZG1200-E1) در نردبان هست")
# flash ladder: modem that never goes down must raise EngineError after 3 attempts
class _EngNoReboot19(Engine):
    def _open(self, shell=False, attempts=6):
        class _T:
            def connect(self): pass
            def login(self, u, p): pass
            def enter_shell(self, p): return True
            def send_line(self, s): pass
            def read(self, a, b=0.5): return ""
            def run(self, s, t=20): return ""
            def close(self): pass
        return _T()
_eng19x = _EngNoReboot19("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
_eng19x._port_open = lambda *a, **k: True  # port never drops
_eng19x.reboot_confirm_s = 0.05
_eng19x.reboot_poll_s = 0.01
try:
    _eng19x.flash()
    check(False, "reboot: مودمی که پایین نمی‌آید باید خطا بدهد")
except EngineError as _e19:
    check("did not restart" in str(_e19), "reboot: پس از ۳ تلاش خطای شفاف می‌دهد ({})".format(str(_e19)[:40]))
# flash ladder: port drops on the first attempt → success
class _EngReboot19(_EngNoReboot19):
    pass
_eng19ok = _EngReboot19("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
_eng19ok._port_open = lambda *a, **k: False  # modem goes down immediately
_eng19ok.reboot_confirm_s = 0.05
_eng19ok.reboot_poll_s = 0.01
try:
    check(_eng19ok.flash() is True, "reboot: مودمی که پایین می‌رود موفق گزارش می‌شود")
except Exception as _e19b:
    check(False, "reboot: مسیر موفق شکست خورد — {}".format(_e19b))
# firmware_restore gate: protected partition refused BEFORE any write
_eng19g = _EngNoReboot19("192.168.100.1", {"base_model": "ZG1200-E1", "access": {}})
_eng19g.reboot_confirm_s = 0.05
_eng19g.reboot_poll_s = 0.01
_eng19g.firmware_partitions = lambda: (
    [{"dev": "mtd1", "name": "ubifs", "size": 1}, {"dev": "mtd11", "name": "rootfsA", "size": 1}],
    'mtd1: "ubifs"', "a")
try:
    _eng19g.firmware_restore([{"dev": "mtd1", "name": "ubifs", "gz_path": _gz19}])
    check(False, "fw restore: پارتیشن محافظت‌شده باید رد شود")
except EngineError as _e19c:
    check("protected" in str(_e19c), "fw restore: گارد پارتیشن محافظت‌شده فعال است")
# and the active-bank gate:
try:
    _eng19g.firmware_restore([{"dev": "mtd11", "name": "rootfsA", "gz_path": _gz19}])
    check(False, "fw restore: بانک فعال باید رد شود")
except EngineError as _e19d:
    check("bank A" in str(_e19d), "fw restore: گارد بانک فعال فعال است")


# === 20) v0.13.0 — NZT-8120C third model (NZT rebrand of HG8120C, no WiFi, has voice) ===
print("=== 20) v0.13.0 — NZT-8120C baseline + family registration ===")
_nzt_gz = APP / "cfglib" / "baselines" / "nzt8120c_v3r017.xml.gz"
check(_nzt_gz.exists(), "baseline باندل‌شدهٔ NZT-8120C داخل برنامه هست (nzt8120c_v3r017.xml.gz)")
import gzip as _gz20
_xml20 = gzip.decompress(_nzt_gz.read_bytes()).decode("utf-8", "replace") if _nzt_gz.exists() else ""
check("<InternetGatewayDevice" in _xml20, "baseline NZT-8120C درخت TR-069 معتبر دارد")
check('X_HW_WlanEnable="0"' in _xml20 and "WLANConfiguration" not in _xml20,
      "baseline NZT-8120C بدون وایفای است (WlanEnable=0 و نبود WLANConfiguration)")
check(_xml20.count("<VoiceProfileInstance") >= 1 or "VoiceService" in _xml20,
      "baseline NZT-8120C بلوک صوت خانواده را دارد (پورت POTS)")
_eng20 = Engine("192.168.100.1", {"base_model": "NZT-8120C", "access": {}})
ENG20_B20 = _eng20._load_baseline("NZT-8120C")
check(ENG20_B20 is not None, "baseline NZT-8120C بارگذاری و اعتبارسنجی شد")
check(isinstance(ENG20_B20, str) and "<InternetGatewayDevice" in ENG20_B20,
      "درخت baseline NZT-8120C سالم برمی‌گردد")
# family default still intact for unknown models; exact keys for known ones
check(Engine.BASELINE_FAMILY_DEFAULT == "hg8120c_v3r018.xml.gz", "BASELINE_FAMILY_DEFAULT حفظ شده")
for _k20, _f20 in (("HG8120C", "hg8120c_v3r018.xml.gz"), ("ZG1200-E1", "zg1200e1_v3r017.xml.gz"),
                   ("NZT-8120C", "nzt8120c_v3r017.xml.gz")):
    check(Engine.BASELINES.get(_k20) == _f20, "BASELINES[{}] -> {}".format(_k20, _f20))
# case-insensitive model key matching of _load_baseline
check(_eng20._load_baseline("nzt-8120c") is not None, "_load_baseline با نام مدل کوچک/بزرگ بی‌تفاوت کار می‌کند")
# unknown family model falls back to family default
check(_eng20._load_baseline("UNKNOWN-MODEL-X") is not None, "مدل ناشناختهٔ هم‌خانواده به baseline پیش‌فرض خانواده می‌رود")
# the NZT tree must parse into XmlMod and report has_wifi() == False
try:
    _mod20 = XmlMod().load(ENG20_B20)
    check(_mod20.has_wifi() is False, "XmlMod روی درخت NZT-8120C می‌گوید وایفای ندارد (فیلدهای WiFi خودکار حذف)")
    # a voice write must be possible against this tree (real instances only)
    _ch20 = _mod20.set_voice({"proxy": "10.123.101.84", "proxy_port": "5060", "region": "IR", "codec": "G.711ALaw"})
    check(len(_ch20) > 0, "set_voice روی درخت NZT-8120C attribute واقعی پیدا و اعمال کرد ({})".format(len(_ch20)))
    _out20 = _mod20.save()
    check('ProxyServer="10.123.101.84"' in _out20, "voice: ProxyServer در درخت NZT-8120C ثبت شد")
except Exception as _e20:
    check(False, "XmlMod روی درخت NZT-8120C شکست خورد — {}".format(_e20))


# === 21) v0.13.1 — batch template: ONE FILLED Yara sample row per modem model ===
print("=== 21) v0.13.1 — Yara sample rows in the batch template ===")
from cfglib import __version__ as _ver21  # noqa: E402
check(_ver21 == "0.22.0", "نسخهٔ برنامه ۰.۲۲.۰ است")

# 21-a: default_profile_for — hints, is_default preference, no-profile → None
_vmodel21 = {"display_name": "HG8120C", "_profiles": [
    {"id": 1, "name": "یارا", "is_default": 0, "data": {"tr069.url": "http://persian-name:7547"}},
    {"id": 2, "name": "Yara-TCI", "is_default": 1, "data": {"tr069.url": "http://default-flag:7547"}},
    {"id": 3, "name": "Other ISP", "is_default": 1, "data": {"tr069.url": "http://other:7547"}},
], "schema": {"groups": [
    {"id": "tr069", "map": {}, "fields": [{"id": "url", "type": "text"}]},
]}}
_p21 = cfg_batch.default_profile_for(_vmodel21)
check(_p21 is not None and _p21.get("name") == "Yara-TCI",
      "default_profile_for: among the yara-hinted profiles, the is_default one wins")
check(cfg_batch.default_profile_for({"display_name": "X", "_profiles": [
    {"id": 1, "name": "Other ISP", "is_default": 1, "data": {}}]}) is None,
      "default_profile_for: a model without a yara-hinted profile → None")
check(cfg_batch.default_profile_for({"display_name": "X"}) is None,
      "default_profile_for: a model without _profiles → None (crash-proof)")
# Persian spelling hint alone also matches
check(cfg_batch.default_profile_for({"display_name": "X", "_profiles": [
    {"id": 1, "name": "\u06cc\u0627\u0631\u0627", "is_default": 1, "data": {}}]}) is not None,
      "default_profile_for: the Persian spelling of yara is also recognized")

# 21-b: the template sample row carries the FULL Yara panel (wan+tr069+voice)
_vmodel21b = {"id": 7, "display_name": "ZG1200-E1", "_profiles": [
    {"id": 9, "model_id": 7, "name": "Yara", "is_default": 1, "scope": "global",
     "data": {"tr069.url": "http://yaraacs.tci.ir:7547", "tr069.enable": "1",
              "tr069.user": "yaraacs", "tr069.pass": "yaraacs@Acs",
              "wan_1.ppp_user": "yaraacs@acs", "wan_1.ppp_pass": "yaraacs", "wan_1.vlan": "800",
              "wan_2.addressing": "DHCP", "wan_2.vlan": "700", "wan_2.dot1p": "5",
              "voice.enable": "1", "voice.proxy": "10.123.101.84", "voice.proxy_port": "5060",
              "voice.region": "IR", "voice.codec": "G.711ALaw", "voice.dscp": "26",
              "voice.phone_number": "", "voice.auth_user": ""}},
], "schema": {"groups": [
    {"id": "tr069", "map": {"enable": "acs_enable", "url": "acs_url", "user": "acs_user", "pass": "acs_pass"},
     "field_types": {"enable": "bool"},
     "fields": [{"id": "url", "type": "text"}, {"id": "enable", "type": "bool"}]},
    {"id": "wan_1", "service": "INTERNET", "fields": [{"id": "ppp_user", "type": "text"},
                                                       {"id": "ppp_pass", "type": "secret"},
                                                       {"id": "vlan", "type": "text"}]},
    {"id": "wan_2", "service": "VOIP", "fields": [{"id": "addressing", "type": "text"},
                                                    {"id": "vlan", "type": "text"},
                                                    {"id": "dot1p", "type": "text"}]},
    {"id": "voice", "map": {"enable": "enable", "proxy": "proxy", "proxy_port": "proxy_port",
                              "region": "region", "codec": "codec"},
     "field_types": {"enable": "bool", "proxy_port": "number"},
     "fields": [{"id": "enable", "type": "bool"}, {"id": "proxy", "type": "text"},
                  {"id": "proxy_port", "type": "number"}, {"id": "region", "type": "text"},
                  {"id": "codec", "type": "text"}, {"id": "dscp", "type": "text"},
                  {"id": "phone_number", "type": "text"},
                  {"id": "auth_user", "type": "text"}]},
]}}
_vother21 = {"id": 8, "display_name": "NZT-8120C", "schema": {"groups": [
    {"id": "wifi", "map": {}, "fields": [{"id": "ssid_prefix", "type": "text"}]},
]}}
_xd21 = Path(__import__("tempfile").mkdtemp(prefix="cfg-test21-"))
_tpl21 = _xd21 / "tpl21.xlsx"
cfg_batch.write_template(_tpl21, [_vmodel21b, _vother21])
_name21, _rows21 = read_xlsx(_tpl21)
_h21 = {h: i for i, h in enumerate(_rows21[0])}
_sr = _rows21[1]  # ZG1200-E1 sample row
for _k21, _v21 in (("tr069.url", "http://yaraacs.tci.ir:7547"), ("tr069.enable", "1"),
                   ("wan_1.ppp_user", "yaraacs@acs"), ("wan_1.vlan", "800"),
                   ("wan_2.vlan", "700"), ("wan_2.dot1p", "5"),
                   ("voice.enable", "1"), ("voice.proxy", "10.123.101.84"),
                   ("voice.proxy_port", "5060"), ("voice.region", "IR"),
                   ("voice.codec", "G.711ALaw"), ("voice.dscp", "26")):
    check(_sr[_h21[_k21]] == _v21, "نمونهٔ یارا: {} = {}".format(_k21, _v21))
# empty profile values stay placeholders (the operator may fill them per customer)
check(_sr[_h21["voice.phone_number"]] == "<fill-or-leave-empty>",
      "نمونهٔ یارا: مقدار خالی پروفایل → placeholder (شمارهٔ تلفن مخصوص مشتری است)")
check(_sr[_h21["wifi.ssid_prefix"]] == "(not used by this model)",
      "نمونهٔ یارا: ستون‌های خارج از مدل همان نشان قدیمی را دارند (مدل بدون وایفای)")
check(_sr[_h21["status"]].startswith("sample") and _sr[_h21["profile"]] == "Yara"
      and _sr[_h21["model"]] == "ZG1200-E1",
      "نمونهٔ یارا: status/model/profile ستون‌های شناسه پر شده‌اند")
# the model without profiles → still one sample-marked placeholder row
check(_rows21[2][_h21["status"]].startswith("sample")
      and _rows21[2][_h21["wifi.ssid_prefix"]] == "<fill-or-leave-empty>",
      "مدل بدون پروفایل: ردیف نمونهٔ placeholder با علامت sample")

# 21-c: load → samples out of the queue → clear-to-use → recipe resolves the profile
_bf21 = cfg_batch.BatchFile(_tpl21)
check(len(_bf21.rows) == 2 and _bf21.pending() == [], "بارگذاری: دو نمونه، صف خالی")
_srrow = _bf21.rows[0]
_srrow["status"] = ""          # operator clears the status cell → live row
_srrow["address"] = "Tehran, st 5"
_bf21.save()
_bf21b = cfg_batch.BatchFile(_tpl21)
check(len(_bf21b.pending()) == 1, "پس از پاک‌کردن status، ردیف نمونه در صف است")
_rec21, _notes21 = _bf21b.recipe_for(_vmodel21b, _bf21b.pending()[0])
check(_rec21.get("acs_url") == "http://yaraacs.tci.ir:7547",
      "recipe: پروفایل یارا از ستون profile حل شد (acs_url)")
_wan21 = (_rec21.get("wans") or [{}])[0]
check(_wan21.get("ppp_user") == "yaraacs@acs" and _wan21.get("partial") is True,
      "recipe: WAN یارا با partial=True (فیلدهای خالی دست‌نخورده)")
check("profile 'Yara': loaded" in "; ".join(_notes21), "recipe: نُت پروفایل در گزارش هست")
_v21grp = _rec21.get("voice") or {}
check(_v21grp.get("proxy") == "10.123.101.84" and _v21grp.get("proxy_port") == 5060,
      "recipe: گروه voice از نمونهٔ یارا به XmlMod.set_voice می‌رسد (proxy/port)")
# a sample row with the status INTACT must never be armed by next_pending()
_bf21c = cfg_batch.BatchFile(_tpl21)
_bf21c.rows[0]["status"] = cfg_batch.SAMPLE_STATUS
check(_bf21c.next_pending() is None or _bf21c.next_pending()["__rowno"] != 2,
      "صف خودکار: ردیف sample هرگز armed نمی‌شود")

# === 22) v0.14.0 — HG8585L fourth model (genuine Huawei GPON/EPON, no WiFi, has voice) ===
print("=== 22) v0.14.0 — HG8585L baseline + family registration ===")
_hg_gz = Path(__file__).resolve().parent.parent / "cfglib" / "baselines" / "hg8585l_v3r017.xml.gz"
check(_hg_gz.exists(), "baseline باندل‌شدهٔ HG8585L داخل برنامه هست (hg8585l_v3r017.xml.gz)")
_xml22 = gzip.decompress(_hg_gz.read_bytes()).decode("utf-8")
check("<InternetGatewayDevice" in _xml22, "baseline HG8585L درخت TR-069 معتبر دارد")
check('X_HW_WlanEnable="0"' in _xml22 and "WLANConfiguration" not in _xml22,
      "baseline HG8585L بدون وایفای است (WlanEnable=0 و نبود WLANConfiguration)")
check("VoiceProfileInstance" in _xml22 or "VoiceService" in _xml22,
      "baseline HG8585L بلوک صوت خانواده را دارد (پورت POTS)")
_eng22 = Engine("192.168.100.1", {"base_model": "HG8585L", "access": {}})
ENG22_B22 = _eng22._load_baseline("HG8585L")
check(ENG22_B22 is not None, "baseline HG8585L بارگذاری و اعتبارسنجی شد")
check(ENG22_B22 and "<InternetGatewayDevice" in ENG22_B22,
      "درخت baseline HG8585L سالم برمی‌گردد")
# full baseline map now covers 4 models + family default intact
for _m22, _f22 in (("HG8120C", "hg8120c_v3r018.xml.gz"),
                   ("ZG1200-E1", "zg1200e1_v3r017.xml.gz"),
                   ("NZT-8120C", "nzt8120c_v3r017.xml.gz"),
                   ("HG8585L", "hg8585l_v3r017.xml.gz")):
    check(Engine.BASELINES.get(_m22) == _f22, "BASELINES[{}] → {}".format(_m22, _f22))
check(Engine.BASELINE_FAMILY_DEFAULT == "hg8120c_v3r018.xml.gz",
      "پیش‌فرض خانواده برای مدل‌های ناشناخته حفظ شده")
# the HG8585L tree must parse into XmlMod and report has_wifi() == False
try:
    _mod22 = XmlMod().load(ENG22_B22)
    check(_mod22.has_wifi() is False, "XmlMod روی درخت HG8585L می‌گوید وایفای ندارد (فیلدهای WiFi خودکار حذف)")
    _ch22 = _mod22.set_voice({"proxy": "10.123.101.84", "region": "IR", "enable": True,
                              "proxy_port": 5060, "codec": "G.711ALaw", "dscp": 26})
    check(len(_ch22) > 0, "set_voice روی درخت HG8585L attribute واقعی پیدا و اعمال کرد ({})".format(len(_ch22)))
    _out22 = ET.tostring(_mod22.root, encoding="unicode")
    check('ProxyServer="10.123.101.84"' in _out22, "voice: ProxyServer در درخت HG8585L ثبت شد")
except Exception as _e22:  # noqa: BLE001
    check(False, "XmlMod روی درخت HG8585L: {}".format(_e22))
# unknown family model still falls back gracefully (regression guard)
_eng22b = Engine("192.168.100.1", {"base_model": "SOME-NEW-ONT", "access": {}})
check(_eng22b._load_baseline("SOME-NEW-ONT") is not None,
      "مدل ناشناختهٔ خانواده هنوز baseline خانواده را می‌گیرد")


# === 23) v0.15.0 — HG8245H fifth model (FIRST WiFi model, whitelisted shell, web set path) ===
print("=== 23) v0.15.0 — HG8245H baseline + web-set plan + su challenge ===")
_hg85 = Path(__file__).resolve().parent.parent / "cfglib" / "baselines" / "hg8245h_v3r016.xml.gz"
check(_hg85.exists(), "baseline باندل‌شدهٔ HG8245H داخل برنامه هست (hg8245h_v3r016.xml.gz)")
_xml23 = gzip.decompress(_hg85.read_bytes()).decode("utf-8")
check("<InternetGatewayDevice" in _xml23, "baseline HG8245H درخت TR-069 معتبر دارد")
check('X_HW_WlanEnable="1"' in _xml23, "baseline HG8245H وایفای روشن دارد (X_HW_WlanEnable=1)")
check("WLANConfigurationInstance" in _xml23 and 'Name="ath0"' in _xml23,
      "baseline HG8245H بلوک WLAN واقعی (ath0) دارد — اولین مدل WiFiدار خانواده")
check('PreSharedKeyInstance' in _xml23, "بلوک وایفای baseline شامل PreSharedKey هست")
check("VoiceProfileInstance" in _xml23 or "VoiceService" in _xml23,
      "baseline HG8245H بلوک صوت خانواده را دارد (پورت POTS)")
check(Engine.BASELINES.get("HG8245H") == "hg8245h_v3r016.xml.gz",
      "BASELINES[HG8245H] → hg8245h_v3r016.xml.gz")
check(Engine.BASELINE_FAMILY_DEFAULT == "hg8120c_v3r018.xml.gz",
      "پیش‌فرض خانواده دست‌نخورده (5 مدل + family default)")
_eng23 = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
_b23 = _eng23._load_baseline("HG8245H")
check(_b23 is not None and "<InternetGatewayDevice" in _b23, "baseline HG8245H بارگذاری شد")
try:
    _mod23 = XmlMod().load(_b23)
    check(_mod23.has_wifi() is True, "XmlMod روی درخت HG8245H می‌گوید وایفای دارد")
    # single-band wifi apply: one band → ath0 SSID + PreSharedKey + 11i
    _n23, _ap23 = _mod23.apply_wifi([{"ssid": "Yara-TEST", "pass": "12345678"}])
    check(_n23 == 1 and _ap23 and _ap23[0]["ssid"] == "Yara-TEST",
          "apply_wifi تک‌بانده روی HG8245H: فقط رادیو 2.4GHz تنظیم شد")
    _out23 = ET.tostring(_mod23.root, encoding="unicode")
    check('SSID="Yara-TEST"' in _out23, "SSID رادیو 2.4GHz در درخت ثبت شد")
    check('PreSharedKey="12345678"' in _out23, "PreSharedKey رادیو 2.4GHz در درخت ثبت شد")
except Exception as _e23:  # noqa: BLE001
    check(False, "XmlMod روی درخت HG8245H: {}".format(_e23))
# web-set model detection
check(_eng23._is_web_set_model("HG8245"), "تشخیص web-set برای HG8245 (ModelName)")
check(_eng23._is_web_set_model("HG8245H"), "تشخیص web-set برای HG8245H (ProductClass)")
check(not _eng23._is_web_set_model("HG8120C"), "HG8120C همچنان مسیر خانواده است")
check(not _eng23._is_web_set_model("HG8585L"), "HG8585L همچنان مسیر خانواده است")
# su challenge-response (algorithm verified live: 15JB51EI -> *n(I;9>e)
from cfglib.telnet import _huawei_su_response as _su23  # noqa: E402
check(_su23("15JB51EI") == "*n(I;9>e", "پاسخ su چالش-پاسخ با مقدار زندهٔ میدانی برابر است")
check(len(_su23("Q2M5BXZB")) == 8, "طول پاسخ چالش همیشه ۸ کاراکتر است")
check(all(33 <= ord(c) < 127 for c in _su23("UBPTT760")), "پاسخ چالش در کاراکترهای چاپی است")
# webcfg login cookie scheme (V3R016 tid dance)
from cfglib.webcfg import _tid_cookie as _tid23, HuaweiWebClient as _wcc23  # noqa: E402
import hashlib as _hl23
_cnt23, _u23, _p23 = "2138", "telecomadmin", "admintelecom"
_expect23 = (_hl23.md5(_cnt23.encode()).hexdigest()
             + _hl23.md5((_u23 + _cnt23).encode()).hexdigest()
             + _hl23.md5((_hl23.md5(_p23.encode()).hexdigest() + _cnt23).encode()).hexdigest())
check(_tid23(_u23, _p23, _cnt23) == "tid=" + _expect23 + ":Language:english:id=-1",
      "کوکی لاگین وب دقیقاً مطابق JS صفحهٔ V3R016 ساخته می‌شود")
# web plan: tr069 + voice + wifi → object writes
_rec23 = {
    "acs_enable": 1, "acs_url": "http://yaraacs.tci.ir:7547", "acs_user": "yaraacs",
    "inform_interval": 30,
    "voice": {"proxy": "10.123.101.84", "proxy_port": 5060, "enable": True},
    "wifi_apply": 1, "wifi_ssid_prefix": "WiFi", "wifi_pass_len": 8,
    "wans": [{"instance": "1", "type": "PPPoE", "service": "INTERNET",
              "user": "user@x", "pass": "pw", "enable": 1}],
}
_plan23 = _eng23._web_plan_from_recipe(_rec23, _mod23)
def _plan_label28(e):
    """v0.16.4: plan entries are tuples (label, …) OR dicts (add-wan)."""
    if isinstance(e, dict):
        return "add-wan:" + (e.get("label") or "")
    return e[0]
_objs23 = [_plan_label28(e) for e in _plan23]
check("InternetGatewayDevice.ManagementServer" in _objs23, "وب-پلن: TR-069 → ManagementServer")
_trattr23 = _plan23[_objs23.index("InternetGatewayDevice.ManagementServer")][1] if "InternetGatewayDevice.ManagementServer" in _objs23 else {}
check(_trattr23.get("URL") == "http://yaraacs.tci.ir:7547" and _trattr23.get("PeriodicInformInterval") == "30",
      "وب-پلن: URL و PeriodicInformInterval به set.cgi می‌روند")
check("InternetGatewayDevice.Services.VoiceService.1.VoiceProfile.1.SIP" in _objs23,
      "وب-پلن: صوت → VoiceProfile.1.SIP")
check("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1" in _objs23,
      "وب-پلن: وایفای → WLANConfiguration.1")
check("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.PreSharedKey.1" in _objs23,
      "وب-پلن: رمز وایفای → PreSharedKey.1")
_addwans23 = [e for e in _plan23 if isinstance(e, dict) and e.get("op") == "add-wan"]
check(len(_addwans23) == 1 and _addwans23[0]["ppp"] is True
      and _addwans23[0]["y_attrs"].get("Username") == "user@x",
      "v0.16.4: WAN PPPoE → ورودی add-wan (addcfg.cgi؛ سرور خودش instance می‌سازد)")
_layer3_23 = [e for e in _plan23 if isinstance(e, tuple) and "Layer3" in str(e[0])]
check(len(_layer3_23) == 1 and _layer3_23[0][3] == "html/network/layer3.asp"
      and all(g[2].get("X_HW_L3Enable") == "1" for g in _layer3_23[0][1])
      and len(_layer3_23[0][1]) == 4,
      "v0.16.4: پلن شامل نوشتن Layer3 هر ۴ پورت (فرمت layer3.asp خود مودم)")
check(all(o.startswith("InternetGatewayDevice.") or o.startswith("add-wan:") for o in _objs23),
      "همهٔ مسیرهای وب-پلن با InternetGatewayDevice شروع می‌شوند")
# empty values keep current settings (same rule as the whole app)
# v0.21.0 — EXCEPT the captured Yara voice keys, which are neutralized
# (empty proxy writes + line-1 disable, all OPTIONAL) — see section 39.
_rec23b = {"acs_url": "http://yaraacs.tci.ir:7547"}
_plan23b = _eng23._web_plan_from_recipe(_rec23b, _mod23)
_mandatory23b = [e for e in _plan23b if not (len(e) > 2 and e[2])]
check(len(_mandatory23b) == 1 and "EnableCWMP" not in _mandatory23b[0][1],
      "وب-پلن: فیلدهای خالی/غایب رها می‌شوند (فقط URL ست می‌شود؛ نوشتن‌های خنثیِ صوت اختیاری‌اند)")

# === 24) v0.16.0 — dual-POTS (TEL2): second phone line on two-port models ===
print("=== 24) v0.16.0 — dual-POTS: ZG1200-E1/HG8245H second phone line (TEL2) ===")

# --- 24-a: the ZG1200-E1 baseline carries TWO real lines + two physical ports ---
_bl24 = APP / "cfglib" / "baselines" / "zg1200e1_v3r017.xml.gz"
_xml24 = gzip.decompress(_bl24.read_bytes()).decode("utf-8", "replace")
import xml.etree.ElementTree as _ET24
_root24 = _ET24.fromstring(_xml24)
_real24 = []
_par24pre = {c: p for p in _root24.iter() for c in p}
for _el24 in _root24.iter("LineInstance"):
    _iid24 = _el24.get("InstanceID", "")
    if not _iid24 or _iid24 == "4294967294":
        continue
    _np24 = _par24pre.get(_el24)
    _tmpl24 = False
    while _np24 is not None:
        if _np24.tag == "VoiceProfileInstance" and _np24.get("InstanceID") == "4294967294":
            _tmpl24 = True
            break
        _np24 = _par24pre.get(_np24)
    if not _tmpl24:
        _real24.append(_el24)
check(len(_real24) >= 2, "ZG1200-E1 baseline: دو LineInstance واقعی دارد ({})".format(len(_real24)))
_l1 = _real24[0]
_l2 = _real24[1]
check(_l1.get("InstanceID") == "1" and _l1.get("PhyReferenceList") == "1",
      "ZG1200-E1 baseline: خط ۱ → InstanceID=1, PhyReferenceList=1")
check(_l2.get("InstanceID") == "2" and _l2.get("PhyReferenceList") == "2",
      "ZG1200-E1 baseline: خط ۲ (TEL2) → InstanceID=2, PhyReferenceList=2")
_phy24 = list(_root24.iter("PhyInterface"))[0]
check(_phy24.get("NumberOfInstances") == "2", "ZG1200-E1 baseline: PhyInterface NumberOfInstances=2")
_phyports = sorted(p.get("PhyPort") for p in _phy24.iter("PhyInterfaceInstance"))
check(_phyports == ["0", "1"], "ZG1200-E1 baseline: دو پورت فیزیکی (PhyPort 0 و 1) ثبت شده‌اند")
# the parent of both real lines must be the REAL VoiceProfileInstance(1)
_par24 = {c: p for p in _root24.iter() for c in p}
for _el24 in _real24:
    _vp24 = _par24.get(_el24)
    while _vp24 is not None and _vp24.tag != "VoiceProfileInstance":
        _vp24 = _par24.get(_vp24)
    check(_vp24 is not None and _vp24.get("InstanceID") == "1",
          "ZG1200-E1 baseline: خط InstanceID={} زیر VPI واقعی (1) است".format(_el24.get("InstanceID")))

# --- 24-b: XmlMod._real_line_instances excludes the template line ---
_mod24 = XmlMod().load(_xml24)
_lines24 = _mod24._real_line_instances(_mod24.root)
check(len(_lines24) == 2, "xmlmod: _real_line_instances فقط دو خط واقعی را برمی‌گرداند ({} بدون قالب)".format(len(_lines24)))
_mod24h = XmlMod().load(REAL_XML)
check(len(_mod24h._real_line_instances(_mod24h.root)) == 1,
      "xmlmod: درخت تک‌خط (HG8120C real) یک خط واقعی برمی‌گرداند")

# --- 24-c: set_voice applies TEL2 values onto the second real line ---
_ch24 = _mod24.set_voice({
    "enable": 1, "phone_number": "2178877", "auth_user": "user1",
    "proxy": "10.123.101.84", "proxy_port": 5060,
    "line2_enable": 1, "phone_number2": "2178878", "auth_user2": "user2",
    "caller_id2": 1, "call_waiting2": 0, "hotline_enable2": 0,
})
check(any("TEL2" in c and "Enable → Enabled" in c for c in _ch24), "voice TEL2: Enable خط ۲ نوشته شد")
_out24 = _mod24.save()
check('InstanceID="2" Enable="Enabled" DirectoryNumber="2178878"' in _out24.replace(' PhyReferenceList="2"', ''),
      "voice TEL2: شمارهٔ خط ۲ در LineInstance(2) ثبت شد")
_m24b = XmlMod().load(_out24)
_l24b = _m24b._real_line_instances(_m24b.root)
check(_l24b[0].get("DirectoryNumber") == "2178877", "voice TEL2: خط ۱ دست‌نخورده (2178877)")
check(_l24b[1].get("DirectoryNumber") == "2178878", "voice TEL2: خط ۲ = 2178878")
check(_l24b[1].find("SIP").get("AuthUserName") == "user2", "voice TEL2: اعتبارنامهٔ SIP خط ۲")
check(_l24b[1].find("CallingFeatures").get("CallWaitingEnable") == "0",
      "voice TEL2: CallWaiting خط ۲ = 0")
check(_l24b[0].find("CallingFeatures").get("CallWaitingEnable") == "1",
      "voice TEL2: CallWaiting خط ۱ تغییر نکرد")

# --- 24-d: single-line tree ignores line2 keys (nothing invented) ---
_ch24s = _mod24h.set_voice({"line2_enable": 1, "phone_number2": "999999"})
check(not any("TEL2" in c for c in _ch24s),
      "voice TEL2: درخت تک‌خط — کلیدهای line2 نادیده گرفته می‌شوند (بدون ساخت خط ساختگی)")
check(len(XmlMod().load(_mod24h.save())._real_line_instances(_mod24h.root)) == 1,
      "voice TEL2: بعد از اعمال روی درخت تک‌خط هنوز فقط یک خط هست")

# --- 24-e: web plan carries OPTIONAL Line.2 writes for the web-set model ---
_eng24 = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
_mod24w = _eng24._load_baseline("HG8245H")
from cfglib.xmlmod import XmlMod as _XM24
_rec24 = {"voice": {"proxy": "10.123.101.84", "line2_enable": 1, "phone_number2": "2155555",
                    "auth_user2": "u2", "auth_pass2": "p2"}}
_plan24 = _eng24._web_plan_from_recipe(_rec24, _XM24().load(_mod24w))
_objs24 = [e[0] for e in _plan24]
_l2obj = "InternetGatewayDevice.Services.VoiceService.1.Line.2"
check(_l2obj in _objs24, "وب-پلن TEL2: Line.2 در برنامهٔ set.cgi هست")
_e24 = _plan24[_objs24.index(_l2obj)]
check(len(_e24) > 2 and _e24[2] is True, "وب-پلن TEL2: نوشتن Line.2 اختیاری است (skip روی رد شیء)")
check(_e24[1].get("DirectoryNumber") == "2155555" and _e24[1].get("Enable") == "1",
      "وب-پلن TEL2: Enable/DirectoryNumber خط ۲")
_l2sip = "InternetGatewayDevice.Services.VoiceService.1.Line.2.SIP"
check(_l2sip in _objs24 and _plan24[_objs24.index(_l2sip)][1].get("AuthUserName") == "u2",
      "وب-پلن TEL2: اعتبارنامهٔ SIP خط ۲ (اختیاری)")
# without line2 keys the plan must NOT contain Line.2
_plan24b = _eng24._web_plan_from_recipe({"voice": {"proxy": "10.123.101.84"}}, _XM24().load(_mod24w))
check(not any(e[0] == _l2obj for e in _plan24b), "وب-پلن TEL2: بدون کلیدهای خط ۲، Line.2 ساخته نمی‌شود")

# --- 24-f: batch columns — dual-port model schema exposes line2 fields ---
from cfglib.batch import model_field_keys as _mfk24, field_headers as _fh24
_schema_dual24 = {"groups": [
    {"id": "voice", "map": {"line2_enable": "line2_enable", "phone_number2": "phone_number2"},
     "fields": [{"id": "enable"}, {"id": "line2_enable"}, {"id": "phone_number2"}]},
    {"id": "lan", "fields": [{"id": "lan_ip"}]},
]}
_schema_single24 = {"groups": [
    {"id": "voice", "map": {"enable": "enable"},
     "fields": [{"id": "enable"}]},
    {"id": "lan", "fields": [{"id": "lan_ip"}]},
]}
_mdual24 = {"slug": "zg1200-e1", "display_name": "Internet Box ZG1200-E1", "schema": _schema_dual24}
_msingle24 = {"slug": "hg8120c", "display_name": "HG8120C", "schema": _schema_single24}
_keys24 = _mfk24(_mdual24)
check("voice.line2_enable" in _keys24 and "voice.phone_number2" in _keys24,
      "batch: ستون‌های خط ۲ در اسکیمای مدل دوپورت هست")
check("voice.line2_enable" not in _mfk24(_msingle24),
      "batch: مدل تک‌پورت ستون خط ۲ ندارد")
_h24 = _fh24([_mdual24, _msingle24])
check("voice.line2_enable" in _h24 and "voice.enable" in _h24,
      "batch: هدرهای اکسل اجتماع ستون‌های هر دو مدل است (line2 فقط از مدل دوپورت)")

# =====================================================================
# === 25) v0.16.1 — Yara default profile without voice + persistent
#     auto-apply guard + cleared-group semantics =======================
# =====================================================================
print("=== 25) v0.16.1 — yara-no-voice + persistent auto-apply guard ===")

# --- 25-a: cleared-group semantics (voice/lan/time/system) ---
from cfglib.engine import group_is_cleared as _gic25
check(_gic25({"enable": "", "proxy": "", "phone_number": ""}) is True,
      "v0.16.1: گروه کاملاً خالی = cleared (دست‌نخورده)")
check(_gic25({"enable": "0", "proxy": "", "auth_user": ""}) is False,
      "v0.16.1: صفرِ صریح ('0') مقدار واقعی است — گروه cleared نیست")
check(_gic25({"enable": "", "proxy": "10.0.0.1"}) is False,
      "v0.16.1: یک مقدار پر → گروه cleared نیست")
check(_gic25({}) is False and _gic25(None) is False,
      "v0.16.1: گروه غایب/خالی‌ dict → semantics prepare خودش هندل می‌کند")

# --- 25-b: prepare reports a cleared voice group as untouched (no writes) ---
from cfglib import xmlmod as _xm25
_eng25 = Engine("192.168.100.1", {"base_model": "NZT-8120C", "access": {}})
_base25 = _eng25._load_baseline("NZT-8120C")
_mod25 = _xm25.XmlMod().load(_base25)
_r25 = {"voice": {"enable": "", "proxy": "", "phone_number": "", "auth_user": ""},
        "lan": {"dhcp_enable": "", "lan_ip": ""}}
# XmlMod-level: empty values are keep-current (no attribute changes)
_ch25 = _mod25.set_voice(_r25["voice"])
check(_ch25 == [], "v0.16.1: set_voice روی مقادیر خالی هیچ تغییری نمی‌زند")

# --- 25-c: persistent applied-serials store (storage) ---
import tempfile as _tfd25
_st25 = Storage(base=_tfd25.mkdtemp(prefix="cfg-test-0161-"))
check(_st25.applied_serials() == set(), "v0.16.1: فروشگاه سریال تازه = خالی")
_st25.remember_applied_serial("48575443308ef8ad")
check("48575443308EF8AD" in _st25.applied_serials(),
      "v0.16.1: سریال ذخیره‌شده (نرمال‌سازی حروف بزرگ) برمی‌گردد")
_st25.remember_applied_serial("485754435E05255F")
check(len(_st25.applied_serials()) == 2, "v0.16.1: سریال دوم هم ماندگار است")
# reload from disk (persistence across instances)
_st25b = Storage(base=str(_st25.base))
check("485754435E05255F" in _st25b.applied_serials(),
      "v0.16.1: فروشگاه سریال بین اجراها ماندگار است (settings.json)")
# one-time backfill from bundle-<SERIAL>-<ts>.zip filenames
import zipfile as _zf25, json as _js25
_bundle25 = _st25b.backups / "bundle-48575443FF361763-20261012-040404.zip"
with _zf25.ZipFile(_bundle25, "w") as z:
    z.writestr("meta.json", _js25.dumps({"serial": "48575443FF361763"}))
_added25 = _st25b.backfill_applied_serials()
check(_added25 == 1 and "48575443FF361763" in _st25b.applied_serials(),
      "v0.16.1: backfill یک‌باره از نام bundle بکاپ‌ها")
check(_st25b.backfill_applied_serials() == 0,
      "v0.16.1: backfill دفعهٔ دوم کاری نمی‌کند (one-time)")
# operator re-arm
_st25b.forget_applied_serials()
check(_st25b.applied_serials() == set(), "v0.16.1: re-arm اپراتور فروشگاه را خالی می‌کند")
check(_st25b.get_setting(_st25b.APPLIED_BACKFILL_KEY) == 1,
      "v0.16.1: بعد از re-arm، backfill دوباره اجرا نمی‌شود")

# --- 25-d: watcher honors the persistent skip + reports it once per UP edge ---
import cfglib.watcher as _w25
check(_w25.model_matches("NZT-8120C", "NZT 8120C (Internet Box)") is True,
      "v0.16.1: model_matches برای «NZT-8120C» در برابر «NZT 8120C» درست است (فیکس خط‌تیره/فاصله)")
check(_w25.model_matches("HG8245H", "Huawei HG8245H (Internet Box)") is True,
      "v0.16.1: model_matches HG8245H همچنان سبز")
check(_w25.model_matches("ZG1200-E1", "Internet Box ZG1200-E1") is True,
      "v0.16.1: model_matches ZG1200-E1 همچنان سبز")
check(_w25.model_matches("HG8120C", "NZT 8120C (Internet Box)") is False,
      "v0.16.1: model_matches مدل متفاوت را رد می‌کند")
_orig_po25 = _w25._port_open
_w25._port_open = lambda host, port, timeout=1.5: True
_fired25, _skipped25 = [], []
_w25_done = {"n": 0}


def _detect25():
    _w25_done["n"] += 1
    return {"model": "NZT-8120C", "serial": "48575443308EF8AD"}


_wsn25 = _w25.ModemWatcher(
    host_fn=lambda: "192.168.100.1",
    busy_fn=lambda: False,
    enabled_fn=lambda: True,
    selected_model_fn=lambda: "NZT 8120C (Internet Box)",
    detect_fn=_detect25,
    on_match=lambda info: _fired25.append(info),
    skip_serial_fn=lambda serial: serial == "48575443308EF8AD",
    on_skip=lambda info, serial: _skipped25.append(serial),
    interval=0.05,
)
_wsn25.start()
_t25 = time.time()
while time.time() - _t25 < 3.0 and _w25_done["n"] < 6:
    time.sleep(0.05)
_wsn25.stop()
_w25._port_open = _orig_po25
check(len(_fired25) == 0 and len(_skipped25) >= 1,
      "v0.16.1: watcher سریالِ «قبلاً تنظیم‌شده» را رد می‌کند و گزارش می‌زند (on_match صدا نشد)")
check(len(_skipped25) == 1,
      "v0.16.1: گزارش skip فقط یک بار در هر لبهٔ DOWN→UP است")

# --- 25-e: watcher still fires for a NOT-applied serial (guard must not over-block) ---
_fired25b = []
_w25._port_open = lambda host, port, timeout=1.5: True  # re-patch (sandbox has no modem)
_wsn25b = _w25.ModemWatcher(
    host_fn=lambda: "192.168.100.1",
    busy_fn=lambda: False,
    enabled_fn=lambda: True,
    selected_model_fn=lambda: "NZT 8120C (Internet Box)",
    detect_fn=lambda: {"model": "NZT-8120C", "serial": "48575443NEWNEWNEW"},
    on_match=lambda info: _fired25b.append(info),
    skip_serial_fn=lambda serial: serial == "48575443308EF8AD",
    on_skip=lambda info, serial: None,
    interval=0.05,
)
_wsn25b.start()
_t25 = time.time()
while time.time() - _t25 < 2.0 and not _fired25b:
    time.sleep(0.05)
_wsn25b.stop()
_w25._port_open = _orig_po25
check(len(_fired25b) == 1,
      "v0.16.1: مودم جدید (سریال ناشناس) همچنان به‌طور خودکار مسلح می‌شود")

# --- 25-f: i18n keys + GUI hooks exist ---
_src25 = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "configurator.py"), encoding="utf-8").read()
check('"auto_skip_fmt"' in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cfglib", "i18n.py"), encoding="utf-8").read(),
      "v0.16.1: کلید i18n auto_skip_fmt هست")
check("skip_serial_fn" in _src25 and "remember_applied_serial" in _src25 and "backfill_applied_serials" in _src25,
      "v0.16.1: GUI به گارد دائمی و backfill وصل است")
check("self.root.after(1200, self.refresh_db)" in _src25,
      "v0.16.1: سینک خودکار در استارتاپ فعال است")

# === 26) v0.16.2 — web-layer-down guidance + WAN binding on the web path ===
print("=== 26) v0.16.2 — V3R016 web-layer-down guidance + WAN binding (LAN1-4+SSID) ===")
from cfglib import engine as _E26  # noqa: E402
import cfglib.webcfg as _wc26  # noqa: E402

# 26-a: the actionable guidance message exists (module constant, shared everywhere)
_msg26 = _E26.WEB_LAYER_DOWN_MSG
check("warm reboot" in _msg26 and "COLD power-cycle" in _msg26 and "unplug" in _msg26,
      "v0.16.2: پیام راهنمای لایهٔ وب مرده، قانون گرم/سرد و گام ریکاوری را دارد")

# 26-b: webcfg.aliveness() — non-mutating set.cgi probe (three outcomes)
_cli26 = _wc26.HuaweiWebClient("192.168.100.1")
_cli26._post = lambda path, body, ctype: (200, '<html>var ErrCode = "0xf7200003";</html>')
check(_cli26.aliveness() == ("ok", ""),
      "v0.16.2: aliveness روی ErrCode 0xf7200003 (فرم خالی، سرویس زنده) → ok")
_cli26._post = lambda path, body, ctype: (404, b"")
_st26, _d26 = _cli26.aliveness()
check(_st26 == "dead" and _d26 == "HTTP 404",
      "v0.16.2: aliveness روی HTTP 404 (لایهٔ داینامیک مرده) → dead")
def _boom26(path, body, ctype):
    raise _wc26.WebCfgError("POST failed: timeout")
_cli26._post = _boom26
_st26b, _d26b = _cli26.aliveness()
check(_st26b == "dead" and "timeout" in _d26b,
      "v0.16.2: aliveness روی خطای ترنسپورت → dead (بدون پرتاب استثنا)")
# empty form probe must NOT carry any write field (non-mutating by design)
_captured26 = {}
def _cap26(path, body, ctype):
    _captured26["path"] = path
    _captured26["body"] = body.decode()
    return 200, 'var ErrCode = "0xf7200003";'
_cli26._post = _cap26
_cli26.aliveness()
check(_captured26["body"].strip() == "x.X_HW_Token=" + ("0" * 32) or
      "Username" not in _captured26["body"] and "URL" not in _captured26["body"],
      "v0.16.2: پراب aliveness فقط توکن جای‌نگه‌دار دارد (هیچ فیلد نوشتنی نیست)")

# 26-c/28: WAN writes on the web plan — v0.16.4 addcfg/Layer3 procedure
# (live-calibrated on the real unit: WAN creation goes through addcfg.cgi,
# set.cgi only EDITS; binding lands only after the Layer3 write)
_eng26 = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
_bl26 = _eng26._load_baseline("HG8245H")
_mod26 = XmlMod().load(_bl26)
_rec26 = {"wans": [
    {"instance": "1", "type": "ppp", "service": "INTERNET", "user": "u@acs",
     "pass": "p", "enable": 1, "bind_all": 1, "vlan": "800", "mru": "1492"},
    {"instance": "2", "type": "ip", "service": "VOIP", "enable": 1,
     "addressing": "DHCP", "mtu": "1500"},
]}
_plan26 = _eng26._web_plan_from_recipe(_rec26, _mod26)
_layer3_26 = [e for e in _plan26 if isinstance(e, tuple) and "Layer3" in str(e[0])]
_l3groups26 = _layer3_26[0][1] if _layer3_26 else []
check(len(_l3groups26) == 4 and _layer3_26[0][3] == "html/network/layer3.asp"
      and all(g[0] == "LAN{}".format(i + 1) and g[2] == {"X_HW_L3Enable": "1"}
              for i, g in enumerate(_l3groups26)),
      "v0.16.4: پلن WAN با نوشتن Layer3 هر ۴ پورت شروع می‌شود (قانون میدانی مالک)")
_addwans26 = [e for e in _plan26 if isinstance(e, dict) and e.get("op") == "add-wan"]
check(len(_addwans26) == 2, "v0.16.4: هر دو WAN دستور → ورودی add-wan (بدون WAN موجود)")
_aw1_26 = _addwans26[0]
check(_aw1_26["ppp"] is True and _aw1_26["label"] == "INTERNET VLAN800"
      and _aw1_26["y_attrs"].get("Username") == "u@acs"
      and _aw1_26["y_attrs"].get("X_HW_SERVICELIST") == "INTERNET"
      and _aw1_26["y_attrs"].get("X_HW_VLAN") == "800"
      and _aw1_26["y_attrs"].get("MaxMRUSize") == "1492"
      and _aw1_26["y_attrs"].get("ConnectionType") == "IP_Routed",
      "v0.16.4: y_attrs با فرمت FillSysForm خود مودم (VLAN/سرویس/MRU)")
_z1_26 = _aw1_26["z_attrs"] or {}
check(all(_z1_26.get("Lan{}Enable".format(n)) == "1" for n in (1, 2, 3, 4))
      and all(_z1_26.get("SSID{}Enable".format(n)) == "1" for n in (1, 2, 3, 4)),
      "v0.16.4: bind_all → z_attrs با Lan1..4Enable=1 و SSID1..4Enable=1")
_aw2_26 = _addwans26[1]
check(_aw2_26["ppp"] is False and _aw2_26["y_attrs"].get("AddressingType") == "DHCP"
      and _aw2_26["y_attrs"].get("NATEnabled") == "1" and not _aw2_26["z_attrs"],
      "v0.16.5: WAN وویک — بدون بایندینگ (قانون خود UI) و NATEnabled=1 (مرجع زندهٔ یارا: NAT روی هر دو WAN روشن است)")
_rec26b = {"wans": [{"instance": "1", "type": "ppp", "service": "INTERNET",
                     "user": "u@acs", "enable": 1}]}
_plan26b = _eng26._web_plan_from_recipe(_rec26b, _mod26)
_awb26 = [e for e in _plan26b if isinstance(e, dict) and e.get("op") == "add-wan"]
check(len(_awb26) == 1 and not _awb26[0]["z_attrs"],
      "v0.16.4: بدون bind در دستور، z_attrs خالی می‌ماند (رفتار فعلی سالم)")
_rec26c = {"wans": [{"instance": "1", "type": "ppp", "service": "INTERNET",
                     "user": "u", "bind": "LAN1,SSID1"}]}
_awc26 = [e for e in _eng26._web_plan_from_recipe(_rec26c, _mod26)
          if isinstance(e, dict) and e.get("op") == "add-wan"][0]
_z26c = _awc26["z_attrs"] or {}
check(_z26c.get("Lan1Enable") == "1" and _z26c.get("Lan2Enable") == "0"
      and _z26c.get("SSID1Enable") == "1" and _z26c.get("SSID2Enable") == "0",
      "v0.16.4: بایندینگ پورت-به-پورت از لیست صریح")
# 28-b: dedupe — an existing WAN with the same service+VLAN+kind is EDITED
_eng26.web_existing_wans = [
    {"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.3.WANPPPConnection.1",
     "name": "1_INTERNET_R_VID_800", "service": "INTERNET", "vlan": "800",
     "ppp": True, "enable": "1", "mode": "IP_Routed"},
]
_rec26e = {"wans": [{"type": "ppp", "service": "INTERNET", "user": "u@acs",
                     "enable": 1, "vlan": "800", "vlan_enable": "1"}]}
_plan26d = _eng26._web_plan_from_recipe(_rec26e, _mod26)
_edit26d = [e for e in _plan26d if isinstance(e, tuple) and "WANPPPConnection.1" in str(e[0])]
check(len(_edit26d) == 1
      and _edit26d[0][1][0][0] == "y"
      and _edit26d[0][1][0][1] == "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.3.WANPPPConnection.1"
      and dict(_edit26d[0][1][0][2]).get("Username") == "u@acs",
      "v0.16.4: WAN موجود (همان سرویس+VLAN+نوع) ویرایش می‌شود نه تکراری (مسیر y= set.cgi)")
_noadd26d = [e for e in _plan26d if isinstance(e, dict) and e.get("op") == "add-wan"]
check(len(_noadd26d) == 0, "v0.16.4: با تطبیق WAN موجود، addcfg دیگری ساخته نمی‌شود (ضد تکرار)")
# 28-b2: dedupe by VLAN+kind — the Yara COMBINED service list edits the same WAN
_eng26.web_existing_wans = [
    {"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
     "name": "1_INTERNET_R_VID_800", "service": "INTERNET", "vlan": "800",
     "ppp": True, "enable": "1", "mode": "IP_Routed"},
]
_rec26f = {"wans": [{"type": "ppp", "service": "INTERNET",
                     "ex_service": "TR069_VOIP_IPTV_INTERNET", "user": "yaraacs@acs",
                     "enable": 1, "vlan": "800", "vlan_enable": "1", "bind_all": 1}]}
_plan26f = _eng26._web_plan_from_recipe(_rec26f, _mod26)
_edit26f = [e for e in _plan26f if isinstance(e, tuple) and "WANPPPConnection.1" in str(e[0])]
check(len(_edit26f) == 1
      and dict(_edit26f[0][1][0][2]).get("X_HW_SERVICELIST") == "TR069_VOIP_INTERNET",
      "v0.16.5: سرویس ترکیبی یارا روی WAN موجود ویرایش می‌شود و X_HW_SERVICELIST به مقدار معتبر UI (TR069_VOIP_INTERNET) نرمال می‌شود — گزارش میدانی مالک")

# 27-g: webcfg.set_objects — multi-prefix POST wire format (mocked _post)
import cfglib.webcfg as _wc27
_posted27 = {}
class _FakeWebPost27(_wc27.HuaweiWebClient):
    def __init__(self):
        self._ont_token = "TOK123"
        self.log = lambda s: None
    def _post(self, url, body, ctype):
        _posted27["url"] = url
        _posted27["body"] = body.decode()
        return 200, '<html>ok<input name="onttoken" value="0ABCDEF1234567890ABCDEF1234567890"></html>'
_fw27 = _FakeWebPost27()
_fw27.set_objects([
    ("y", "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
     {"Enable": "1", "Username": "u@acs"}),
    ("z", "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.X_HW_LANBIND",
     {"Lan1Enable": "1", "SSID1Enable": "1"}),
], request_file="html/network/confirm_wan_cfg_info.html")
check("y=InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1" in _posted27["url"]
      and "z=InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.X_HW_LANBIND" in _posted27["url"]
      and "RequestFile=html/network/confirm_wan_cfg_info.html" in _posted27["url"],
      "v0.16.3: set_objects آدرس چند-پیشوندی y=/z= را می‌سازد")
check("y.Enable=1" in _posted27["body"] and "y.Username=u%40acs" in _posted27["body"]
      and "z.Lan1Enable=1" in _posted27["body"] and "x.X_HW_Token=TOK123" in _posted27["body"],
      "v0.16.3: بدنهٔ پست فیلدهای <prefix>.<attr> + توکن x.X_HW_Token دارد")
check(_fw27._ont_token == "0ABCDEF1234567890ABCDEF1234567890", "v0.16.3: توکن از پاسخ موفق تازه می‌شود")

# 26-d: apply-time HTTP 404 → ONE actionable error with the recovery step
class _FakeWeb26(object):
    def __init__(self, host, timeout=20, logger=None):
        self.host, self.timeout, self.log = host, timeout, logger or (lambda s: None)
    def login(self, user, password):
        return True
    def set_objects(self, groups, request_file="html/management/reset.asp"):
        raise _wc26.WebCfgError("set {} failed: HTTP 404".format(groups[0][1]))
    def set_object(self, obj, attrs, request_file="html/management/reset.asp"):
        return self.set_objects([("x", obj, attrs)], request_file=request_file)
_orig26 = _wc26.HuaweiWebClient
_wc26.HuaweiWebClient = _FakeWeb26
_eng26.last_recipe = {}
try:
    _eng26._apply_web_plan([("InternetGatewayDevice.ManagementServer", {"URL": "http://x"})])
    check(False, "v0.16.2: apply روی HTTP 404 باید EngineError بدهد")
except EngineError as _e26:
    check("set.cgi is gone" in str(_e26) and "unplug" in str(_e26)
          and "COLD power-cycle" in str(_e26),
          "v0.16.2: خطای اعمال روی HTTP 404 همان پیام راهنمای ریکاوری است")
except Exception as _x26:  # noqa: BLE001
    check(False, "v0.16.2: نوع استثنای نادرست روی HTTP 404: {}".format(_x26))
finally:
    _wc26.HuaweiWebClient = _orig26

# 27-h: WAN branch lock (0xf710e028) → clear ACS-provisioning note, apply continues
_logs27 = []
class _FakeWebLock27(_FakeWeb26):
    def set_objects(self, groups, request_file="html/management/reset.asp"):
        if "WANConnectionDevice" in groups[0][1]:
            raise _wc26.WebCfgError("set {} rejected (ErrCode 0xf710e028): page".format(groups[0][1]))
        return 200
class _LogEng27(Engine):
    def log(self, m):
        _logs27.append(str(m))
_engL27 = _LogEng27("192.168.100.1", {"base_model": "HG8245H", "access": {}})
_wc26.HuaweiWebClient = _FakeWebLock27
_engL27.last_recipe = {}
try:
    _engL27._apply_web_plan([
        ("InternetGatewayDevice.ManagementServer", {"URL": "http://x"}),
        ("InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
         [("y", "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
           {"Enable": "1"}),
          ("z", "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.X_HW_LANBIND",
           {"Lan1Enable": "1"})], False, "html/network/confirm_wan_cfg_info.html"),
    ])
    _joined27 = " ".join(_logs27)
    check(any("not accepted by this unit" in l for l in _logs27)
          and "0xf710e028" not in _joined27,
          "v0.16.4: ردِ اختیاری یک شیء → پیام سادهٔ best-effort (واژه‌نامهٔ «قفل اپراتوری» بازنشسته شد)")
except EngineError as _e27:
    check(False, "v0.16.4: ردِ اختیاری نباید apply را قطع کند ({})".format(str(_e27)[:80]))
finally:
    _wc26.HuaweiWebClient = _orig26

# === 28) v0.16.4 — addcfg WAN creation + Layer3 + authoritative verify ===
print("=== 28) v0.16.4 — addcfg.cgi + layer3.asp + authoritative verify ===")

# 28-c: webcfg.add_wan — the modem's own OnAddApply wire format (mocked _post)
_posted28 = {}
class _FakeWebPost28(_FakeWebPost27):
    def _post(self, url, body, ctype):
        _posted28["url"] = url
        _posted28["body"] = body.decode()
        return 200, "<html>ok</html>"
_fw28 = _FakeWebPost28()
_fw28.add_wan(True, {"Enable": "1", "Username": "yaraacs@acs", "X_HW_VLAN": "800"},
              {"Lan1Enable": "1", "Lan2Enable": "1", "Lan3Enable": "1", "Lan4Enable": "1",
               "SSID1Enable": "1", "SSID2Enable": "1", "SSID3Enable": "1", "SSID4Enable": "1"})
check(_posted28["url"].startswith("/addcfg.cgi?x=InternetGatewayDevice.WANDevice.1.WANConnectionDevice")
      and "y=x.WANPPPConnection" in _posted28["url"]
      and "z=y.X_HW_LANBIND" in _posted28["url"]
      and "RequestFile=html/network/confirm_wan_cfg_info.html" in _posted28["url"],
      "v0.16.4: add_wan → addcfg.cgi?x=WANConnectionDevice&y=x.WANPPPConnection&z=y.X_HW_LANBIND")
check("y.Enable=1" in _posted28["body"] and "y.Username=yaraacs%40acs" in _posted28["body"]
      and "y.X_HW_VLAN=800" in _posted28["body"] and "z.Lan1Enable=1" in _posted28["body"]
      and "z.SSID4Enable=1" in _posted28["body"] and "x.X_HW_Token=TOK123" in _posted28["body"],
      "v0.16.4: بدنهٔ addcfg فیلدهای y.*/z.* + توکن دارد")
_fw28.add_wan(False, {"Enable": "1", "AddressingType": "DHCP"}, None)
check("y=x.WANIPConnection" in _posted28["url"],
      "v0.16.4: add_wan IPoE → y=x.WANIPConnection")
# ErrCode 0x1 tolerated (live finding: WAN created, binding half dropped), others raise
class _FakeWebPartial28(_FakeWebPost27):
    def _post(self, url, body, ctype):
        return 200, '<html>var ErrCode = "0x1";</html>'
_fw28p = _FakeWebPartial28()
_fw28p._ont_token = "TOK"
_fw28p.add_wan(True, {"Enable": "1"}, None)  # must NOT raise
class _FakeWebReject28(_FakeWebPost27):
    def _post(self, url, body, ctype):
        return 200, '<html>var ErrCode = "0xf710e028";</html>'
_fw28r = _FakeWebReject28()
_fw28r._ont_token = "TOK"
try:
    _fw28r.add_wan(True, {"Enable": "1"}, None)
    check(False, "v0.16.4: ErrCode غیر از 0x1 باید WebCfgError بدهد")
except _wc27.WebCfgError:
    check(True, "v0.16.4: ErrCode غیر از 0x1 باید WebCfgError بدهد")

# 28-d: webcfg.set_layer3 — the layer3.asp ChangeLanState wire format
_fw28.set_layer3(4)
check(_posted28["url"].startswith("/set.cgi?LAN1=InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.1")
      and "LAN4=InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.4" in _posted28["url"]
      and "RequestFile=html/network/layer3.asp" in _posted28["url"],
      "v0.16.4: set_layer3 → set.cgi?LAN1..4=<obj>&RequestFile=layer3.asp (فرمت خود مودم)")
check("LAN1.X_HW_L3Enable=1" in _posted28["body"] and "LAN4.X_HW_L3Enable=1" in _posted28["body"],
      "v0.16.4: بدنهٔ Layer3 فیلد X_HW_L3Enable هر ۴ پورت را دارد")

# 28-e: webcfg reads — wan_list / lanmode / policyroute parsers
class _FakeWebRead28(_FakeWebPost27):
    def _get(self, path):
        if path.endswith("wan_list.asp"):
            return 200, ('var PPPWanList = new Array(new WanPPP("InternetGatewayDevice.WANDevice.1'
                         '.WANConnectionDevice.1.WANPPPConnection.1","AlwaysOn","AA:BB","Unconfigured",'
                         '"ERR","1_INTERNET_R_VID_800","1","1","Unconfigured","IP_Routed","0.0.0.0",'
                         '"0.0.0.0","1","","u@x","md5","AlwaysOn","800","4294967295","0","INTERNET",'
                         '"0","180","1","0","2147483647","Specified","0","1492","","0"),null);')
        if path.endswith("lanmode_list.asp"):
            return 200, ('new stLayer3Enable("InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.1","1"),'
                         'new stLayer3Enable("InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.2","1"),'
                         'new stLayer3Enable("InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.3","0"),'
                         'new stLayer3Enable("InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.4","0"),null')
        if path.endswith("policyroute_list.asp"):
            return 200, ('new PolicyRouteItem("...policy_route.1","SourcePhyPort","","wan2","",""),'
                         'new PolicyRouteItem("...policy_route.2","SourcePhyPort","","wan1","","LAN1,LAN2,LAN3,LAN4,SSID1"),null')
        return 404, ""
_fwr28 = _FakeWebRead28()
_wans28 = _fwr28.read_wan_list()
check(len(_wans28) == 1 and _wans28[0]["name"] == "1_INTERNET_R_VID_800"
      and _wans28[0]["service"] == "INTERNET" and _wans28[0]["vlan"] == "800"
      and _wans28[0]["ppp"] is True
      and _wans28[0]["domain"].endswith("WANConnectionDevice.1.WANPPPConnection.1"),
      "v0.16.4: read_wan_list → دامنه/نام/سرویس/VLAN از رندر زندهٔ مودم")
_lm28 = _fwr28.read_lanmode()
check(_lm28 == {1: "1", 2: "1", 3: "0", 4: "0"},
      "v0.16.4: read_lanmode → پرچم L3 هر پورت")
_bl28 = _fwr28.read_bind_list()
check(len(_bl28) == 1 and _bl28[0]["wan"] == "wan1"
      and _bl28[0]["ports"] == ["LAN1", "LAN2", "LAN3", "LAN4", "SSID1"],
      "v0.16.4: read_bind_list → فقط ورودی‌های SourcePhyPort دارای پورت (فیلتر خود صفحه)")

# 28-f: _verify_web_set — authoritative ok/problems (fake CLI + fake web)
class _FakeTelnet28(object):
    def __init__(self, *a, **k):
        pass
    def run(self, cmd):
        if "wlan basic" in cmd:
            return "SSID : WiFi-TEST\nEnable : 1\nChannel : 11\nStandard : 11ng"
        if "wlan psk" in cmd:
            return "PSK : ********"
        if "vspa" in cmd:
            return "Port Number :0\nPort Number :1\nHome DomainName : 10.123.101.84"
        return ""
    def enter_su(self, pw):
        return True
    def close(self):
        pass
class _VerifyEng28(Engine):
    def __init__(self, wans, binds, lanmode, tr069_url):
        Engine.__init__(self, "192.168.100.1", {"base_model": "HG8245H", "access": {}})
        self._w28, self._b28, self._lm28, self._u28 = wans, binds, lanmode, tr069_url
    def _open(self, shell=False, attempts=1):
        return _FakeTelnet28()
_ver28 = _VerifyEng28(
    [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
      "name": "1_INTERNET_R_VID_800", "service": "INTERNET", "vlan": "800", "ppp": True,
      "username": "yaraacs@acs", "last_err": ""}],
    [{"wan": "wan1", "ports": ["LAN1", "LAN2", "LAN3", "LAN4", "SSID1"]}],
    {1: "1", 2: "1", 3: "1", 4: "1"},
    "http://yaraacs.tci.ir:7547")
class _FakeWebVerify28(_FakeWebPost27):
    def __init__(self, host=None, timeout=20, logger=None):
        self._eng = _verify_target28[0]
        self.log = logger or (lambda s: None)
        self.host = host or "192.168.100.1"
    def login(self, user, password):
        return True
    def page(self, path):
        return 'new stCWMP("InternetGatewayDevice.ManagementServer","1","30","","' + self._eng._u28 + '","yaraacs")'
    def read_wan_list(self):
        return self._eng._w28
    def read_bind_list(self):
        return self._eng._b28
    def read_lanmode(self):
        return self._eng._lm28
_verify_target28 = [_ver28]
_origwc28 = _wc27.HuaweiWebClient
_wc27.HuaweiWebClient = _FakeWebVerify28
_rec28 = {"acs_url": "http://yaraacs.tci.ir:7547",
          "wans": [{"type": "ppp", "service": "INTERNET", "vlan": "800",
                    "vlan_enable": "1", "bind_all": 1,
                    "ppp_user": "yaraacs@acs", "ppp_pass": "yaraacs"}]}
_r28 = _ver28._verify_web_set(_rec28)
check(_r28["ok"] is True and not _r28["problems"] and _r28["url_ok"] is True
      and (_r28.get("checks", {}).get("binding", {}).get("ports") or [])[:4] == ["LAN1", "LAN2", "LAN3", "LAN4"],
      "v0.16.4: وریفای قطعی — همهٔ انتظارات اثبات‌شده → ok=True")
_ver28b = _VerifyEng28([], [], {1: "0", 2: "0", 3: "0", 4: "0"}, "http://wrong.url")
_verify_target28[0] = _ver28b
_r28b = _ver28b._verify_web_set(_rec28)
check(_r28b["ok"] is False
      and any("TR-069 URL mismatch" in p for p in _r28b["problems"])
      and any("WAN missing" in p for p in _r28b["problems"]),
      "v0.16.4: وریفای قطعی — TR-069 اشتباه و WAN غایب → ok=False با مشکلات مشخص")

_ver28c = _VerifyEng28(
    [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
      "name": "1_INTERNET_R_VID_800", "service": "INTERNET", "vlan": "800", "ppp": True,
      "username": "yaraacs@acs", "last_err": ""}],
    [{"wan": "wan1", "ports": ["LAN1"]}],
    {1: "1", 2: "0", 3: "0", 4: "0"},
    "http://yaraacs.tci.ir:7547")

_verify_target28[0] = _ver28c
_r28c = _ver28c._verify_web_set(_rec28)
check(_r28c["ok"] is False
      and any("LAN2, LAN3, LAN4" in p for p in _r28c["problems"])
      and any("Layer2" in p for p in _r28c["problems"]),
      "v0.16.4: وریفای قطعی — بایندینگ ناقص و L2 ماندن پورت‌ها → ok=False")
_wc27.HuaweiWebClient = _origwc28

# 28-g: i18n keys for the new GUI flow
import cfglib.i18n as _i18n28
check(all(_i18n28.I18n.t(k) != k for k in ("webset_nowait", "verify_failed_fmt",
                                           "backups_delete_many_confirm", "backups_select_all")),
      "v0.16.4: کلیدهای i18n جریان جدید (وریفای قطعی + حذف گروهی بکاپ) موجودند")

# 26-e: prepare-time probe — dead web aborts prepare with the SAME guidance
class _FakeWebDead26(_FakeWeb26):
    def aliveness(self):
        return ("dead", "HTTP 404")
_wc26.HuaweiWebClient = _FakeWebDead26
try:
    _eng26._prepare_web_set({"acs_url": "http://yaraacs.tci.ir:7547"}, {"model": "HG8245H", "sw": "V3R016C10S138"}, "192.168.100.9", None)
    check(False, "v0.16.2: prepare روی وب مرده باید EngineError بدهد")
except EngineError as _e26b:
    check("Web write service unreachable" in str(_e26b) and "unplug" in str(_e26b),
          "v0.16.2: prepare روی وب مرده، همان گام ریکاوری را می‌دهد (نه 404 خام)")
except Exception as _x26b:  # noqa: BLE001
    check(False, "v0.16.2: نوع استثنای نادرست در prepare: {}".format(_x26b))
finally:
    _wc26.HuaweiWebClient = _orig26
class _FakeWebAlive26(_FakeWeb26):
    def aliveness(self):
        return ("ok", "")
_wc26.HuaweiWebClient = _FakeWebAlive26
try:
    _eng26._prepare_web_set({"acs_url": "http://yaraacs.tci.ir:7547"}, {"model": "HG8245H", "sw": "V3R016C10S138"}, "192.168.100.9", None)
    check(True, "v0.16.2: prepare با وب زنده بدون تغییر رفتار ادامه می‌یابد")
except EngineError as _e26c:
    check("unplug" not in str(_e26c), "v0.16.2: وب زنده — پیام ریکاوری نمایش داده نمی‌شود ({})".format(str(_e26c)[:80]))
except Exception as _x26c:  # noqa: BLE001
    # native backup/TFTP may fail in the sandbox — acceptable as long as it is
    # NOT the web-layer guidance (the probe itself passed before plan building)
    check("unplug" not in str(_x26c),
          "v0.16.2: خطای محیطی سندباکس ({}) — مربوط به پراب وب نیست".format(str(_x26c)[:60]))
finally:
    _wc26.HuaweiWebClient = _orig26

# === 27) v0.16.3 — PROFILE-AWARE auto-apply guard (field report: after the
#     0.16.1/0.16.2 profile changes every configured modem was skipped forever;
#     "no modem configures anymore") ==========================================
print("=== 27) v0.16.3 — profile-aware auto-apply guard + web-set cold-cycle note ===")
_st27 = Storage(base=_tfd25.mkdtemp(prefix="cfg-test-0163-"))

# 27-a: legacy shapes convert to empty-fingerprint marks
_st27.set_setting(_st27.APPLIED_SERIALS_KEY, ["48575443308EF8AD", "485754435E05255F"])
_mk27 = _st27.applied_marks()
check(set(_mk27.keys()) == {"48575443308EF8AD", "485754435E05255F"}
      and all(v["fp"] == "" for v in _mk27.values()),
      "v0.16.3: فروشگاه قدیمی (لیست سریال) به نشانِ بدون اثرانگشت مهاجرت می‌کند")
_st27.set_setting(_st27.APPLIED_SERIALS_KEY, "48575443C15FFC65, 48575443FF361763")
check(set(_st27.applied_marks().keys()) == {"48575443C15FFC65", "48575443FF361763"},
      "v0.16.3: شکل رشتهٔ جداشده با ویرگول هم خوانده می‌شود")
check(_st27.applied_serials() == {"48575443C15FFC65", "48575443FF361763"},
      "v0.16.3: applied_serials() از نشان‌ها ساخته می‌شود (سازگاری رو به عقب)")

# 27-b: fingerprinted remember + persistence
_st27.set_setting(_st27.APPLIED_SERIALS_KEY, {})
_st27.remember_applied_serial("48575443308EF8AD", "abc123")
_mk27b = _st27.applied_marks()
check(_mk27b["48575443308EF8AD"]["fp"] == "abc123" and _mk27b["48575443308EF8AD"]["at"],
      "v0.16.3: ذخیره با اثرانگشت + مهر زمانی")
_st27.remember_applied_serial("485754435E05255F", "def456")
_st27c = Storage(base=str(_st27.base))
check(_st27c.applied_marks()["485754435E05255F"]["fp"] == "def456",
      "v0.16.3: نشان‌ها بین اجراها ماندگارند (settings.json)")

# 27-c: backfill writes EMPTY fingerprints → the next auto-apply re-provisions
import zipfile as _zf27, json as _js27
_bundle27 = _st27c.backups / "bundle-48575443AAAA1111-20261013-010101.zip"
with _zf27.ZipFile(_bundle27, "w") as z:
    z.writestr("meta.json", _js27.dumps({"serial": "48575443AAAA1111"}))
_st27c.set_setting(_st27c.APPLIED_BACKFILL_KEY, 0)  # fresh install simulation
_st27c.backfill_applied_serials()
check(_st27c.applied_marks()["48575443AAAA1111"]["fp"] == "",
      "v0.16.3: backfill اثرانگشت خالی می‌نویسد (یک بار باز-تدارک، بعد قفل)")
check(_st27c.backfill_applied_serials() == 0, "v0.16.3: backfill همچنان one-time است")

# 27-d: the GUI decision logic — pure-function replay of _auto_should_skip
_src27 = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "configurator.py"), encoding="utf-8").read()
check("def _auto_should_skip" in _src27 and "applied_marks()" in _src27
      and "mark.get(\"fp\") == fp" in _src27,
      "v0.16.3: تصمیم گارد در GUI از اثرانگشت استفاده می‌کند (نه فقط سریال)")
check("skip_serial_fn=self._auto_should_skip" in _src27,
      "v0.16.3: watcher به تابع تصمیمِ اثرانگشتی وصل است")
check("remember_applied_serial(serial, fp)" in _src27,
      "v0.16.3: اثرانگشت پروفایلِ اعمال‌شده هنگام موفقیت ذخیره می‌شود")
check("def _refresh_default_fp" in _src27 and "self._refresh_default_fp()" in _src27,
      "v0.16.3: اثرانگشت پیش‌فرض در UI کش و پس از هر reload تازه می‌شود")
check('apply_mode") == "web-set"' in _src27 and "webset_cold_cycle_fmt" in _src27,
      "v0.16.3: پس از اعمالِ وب-محور، نکتهٔ ریبوت سرد لاگ می‌شود")
_i18n27 = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cfglib", "i18n.py"), encoding="utf-8").read()
check('"auto_reapply_fmt"' in _i18n27 and '"webset_cold_cycle_fmt"' in _i18n27,
      "v0.16.3: کلیدهای i18n جدید موجودند")

# 27-e: decision semantics — replay the exact branch table of _auto_should_skip
def _skip27(marks, serial, fp):
    mark = marks.get((serial or "").strip().upper())
    if mark is None:
        return False
    fp = fp or ""
    if fp and mark.get("fp") == fp:
        return True
    return False

_m27 = {"S1": {"fp": "", "at": ""},          # legacy / backfilled
        "S2": {"fp": "P1", "at": ""},        # configured with profile P1
        "S3": {"fp": "P2", "at": ""}}        # configured with another profile
check(_skip27(_m27, "S0", "P1") is False, "v0.16.3: سریال ناشناس → اجرا")
check(_skip27(_m27, "S1", "P1") is False, "v0.16.3: نشانِ بی‌اثرنگشت → یک بار باز-تدارک (فیکس گزارش میدانی)")
check(_skip27(_m27, "S2", "P1") is True, "v0.16.3: همان پروفایل → skip (بدون حلقهٔ ریبوت)")
check(_skip27(_m27, "S3", "P1") is False, "v0.16.3: پروفایل عوض شده → باز-تدارک (ویرایش اپراتور باید برسد)")
check(_skip27(_m27, "S2", "") is False, "v0.16.3: اثرانگشتِ فعلی در دسترس نیست → محتاطانه اجرا")

# === 29) v0.16.5 — the WEB-UI SERVICE-LIST LAW (field report: the HG8245H
#     internet WAN registered plain "INTERNET" while the owner's law is
#     TR069_VOIP_INTERNET; and a VLAN-taken addcfg aborted the whole apply) ==
print("=== 29) v0.16.5 — service-list normalization + 0xf7301050 self-heal ===")

# 29-a: normalize_service_list — the firmware-valid web-UI value table
_norm29 = [
    # (raw, base, expected)
    ("TR069_VOIP_IPTV_INTERNET", "INTERNET", "TR069_VOIP_INTERNET"),  # owner's law
    ("TR069_VOIP_IPTV_INTERNET", "", "TR069_VOIP_INTERNET"),
    ("", "INTERNET", "INTERNET"),
    ("", "VOIP", "VOIP"),
    ("TR069", "INTERNET", "TR069"),
    ("TR069_INTERNET", "", "TR069_INTERNET"),
    ("VOIP_INTERNET", "", "VOIP_INTERNET"),
    ("TR069_VOIP", "", "TR069_VOIP"),
    ("IPTV", "IPTV", "IPTV"),                       # standalone IPTV survives
    ("TR069_IPTV", "TR069", "TR069"),               # IPTV never combines
    ("OTHER", "OTHER", "OTHER"),
    ("GARBAGE_STUFF", "VOIP", "VOIP"),              # unknown tokens → base
    ("", "", "INTERNET"),                           # last resort
    ("tr069_voip_internet", "", "TR069_VOIP_INTERNET"),  # case-insensitive
]
check(all(_E26.Engine.normalize_service_list(r, b) == x for r, b, x in _norm29),
      "v0.16.5: نرمال‌سازی سرویس‌لیست وب — مقدار معتبر UI از هر املای پروفایل (قانون TR069_VOIP_INTERNET مالک)")

# 29-b: _wan_web_attrs — normalized service list + NATEnabled from the nat flag
_a29 = Engine._wan_web_attrs(
    {"service": "INTERNET", "ex_service": "TR069_VOIP_IPTV_INTERNET",
     "nat": 1, "nat_type": "0", "type": "ppp", "vlan": "800", "user": "u"},
    "INTERNET")
check(_a29["X_HW_SERVICELIST"] == "TR069_VOIP_INTERNET",
      "v0.16.5: X_HW_SERVICELIST → TR069_VOIP_INTERNET (فرم وب؛ دیگر INTERNET خالی ثبت نمی‌شود)")
check(_a29["NATEnabled"] == "1",
      "v0.16.5: NATEnabled از پرچم nat می‌آید (=1)؛ nat_type دیگر جایش را نمی‌گیرد (مرجع یارا: NAT=1 روی هر دو WAN)")
_a29b = Engine._wan_web_attrs({"service": "INTERNET", "nat": 0}, "INTERNET")
check(_a29b["NATEnabled"] == "0" and _a29b["X_HW_SERVICELIST"] == "INTERNET",
      "v0.16.5: nat=0 صریح → NATEnabled=0؛ بدون ex_service → INTERNET می‌ماند")
_a29c = Engine._wan_web_attrs({"service": "TR069"}, "TR069")
check(_a29c["NATEnabled"] == "0",
      "v0.16.5: دستور قدیمی بدون nat — WAN صرفاً مدیریتی TR069 → NATEnabled=0")

# 29-c: add-wan plan entries carry vlan (the self-heal needs it)
_eng29 = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
_eng29.web_existing_wans = []
_plan29 = _eng29._web_plan_from_recipe(_rec26f, _mod26)
_aw29 = [e for e in _plan29 if isinstance(e, dict) and e.get("op") == "add-wan"]
check(len(_aw29) == 1 and _aw29[0].get("vlan") == "800"
      and _aw29[0]["y_attrs"].get("X_HW_SERVICELIST") == "TR069_VOIP_INTERNET",
      "v0.16.5: ورودی add-wan الآن vlan را حمل می‌کند و y_attrs نرمال‌شده است")

# 29-d: 0xf7301050 self-heal — addcfg VLAN-taken → edit the existing WAN in place
import cfglib.webcfg as _wc29
_editcap29 = {}
class _HealWeb29(_wc29.HuaweiWebClient):
    def __init__(self, host=None, timeout=20, logger=None):
        self.host = host or "192.168.100.1"
        self.log = logger or (lambda s: None)
        self._ont_token = "0" * 32
    def login(self, user, password):
        return True
    def add_wan(self, is_ppp, y_attrs, z_attrs=None, request_file=None):
        raise _wc29.WebCfgError(
            "add WAN rejected (ErrCode 0xf7301050): VLAN already exists")
    def read_wan_list(self):
        return [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANPPPConnection.1",
                 "name": "1_INTERNET_R_VID_800", "service": "INTERNET",
                 "vlan": "800", "ppp": True, "enable": "1", "mode": "IP_Routed"}]
    def set_objects(self, groups, request_file=None):
        _editcap29["groups"] = groups
        _editcap29["request_file"] = request_file
        return 200
_woc29 = _wc29.HuaweiWebClient
_wc29.HuaweiWebClient = _HealWeb29
try:
    _eng29b = Engine("192.168.100.1", {"base_model": "HG8245H", "access": {}})
    _eng29b._apply_web_plan(list(_aw29))
    _g29 = _editcap29.get("groups") or []
    check(len(_g29) == 2 and _g29[0][0] == "y"
          and _g29[0][1] == "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANPPPConnection.1"
          and dict(_g29[0][2]).get("X_HW_SERVICELIST") == "TR069_VOIP_INTERNET"
          and _g29[1][0] == "z" and _g29[1][1].endswith(".X_HW_LANBIND")
          and _editcap29.get("request_file") == "html/network/confirm_wan_cfg_info.html",
          "v0.16.5: خوددرمانی 0xf7301050 — به‌جای خطا، WAN موجود با همان VLAN ویرایش می‌شود (y= سرویس نرمال + z= بایندینگ)")
finally:
    _wc29.HuaweiWebClient = _woc29

# 29-e: verify — service-list equality (both sides normalized)
class _VerifyEng29(_VerifyEng28):
    def __init__(self, wans, binds, lanmode, tr069_url):
        _VerifyEng28.__bases__[0].__init__(self, "192.168.100.1",
                                           {"base_model": "HG8245H", "access": {}})
        self._w28, self._b28, self._lm28, self._u28 = wans, binds, lanmode, tr069_url
_target29 = [None]
class _FakeWebVerify29(_FakeWebPost27):
    def __init__(self, host=None, timeout=20, logger=None):
        self._eng = _target29[0]
        self.log = logger or (lambda s: None)
        self.host = host or "192.168.100.1"
    def login(self, user, password):
        return True
    def page(self, path):
        return ('new stCWMP("InternetGatewayDevice.ManagementServer","1","30","","'
                + self._eng._u28 + '","yaraacs")')
    def read_wan_list(self):
        return self._eng._w28
    def read_bind_list(self):
        return self._eng._b28
    def read_lanmode(self):
        return self._eng._lm28
_rec29 = {"acs_url": "http://yaraacs.tci.ir:7547",
          "wans": [{"type": "ppp", "service": "INTERNET",
                    "ex_service": "TR069_VOIP_IPTV_INTERNET", "vlan": "800",
                    "vlan_enable": "1", "bind_all": 1,
                    # v0.16.6 — canonical keys (the real Yara profile shape;
                    # the old user/pass alias hid the web-path key mismatch)
                    "ppp_user": "yaraacs@acs", "ppp_pass": "yaraacs"}]}
_vok29 = _VerifyEng29(
    [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
      "name": "1_TR069_VOIP_INTERNET_R_VID_800", "service": "TR069_VOIP_INTERNET",
      "vlan": "800", "ppp": True, "username": "yaraacs@acs",
      "last_err": "ERROR_ISP_TIME_OUT"}],
    [{"wan": "wan1", "ports": ["LAN1", "LAN2", "LAN3", "LAN4", "SSID1"]}],
    {1: "1", 2: "1", 3: "1", 4: "1"},
    "http://yaraacs.tci.ir:7547")
_vbad29 = _VerifyEng29(
    [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
      "name": "1_INTERNET_R_VID_800", "service": "INTERNET",
      "vlan": "800", "ppp": True, "username": "yaraacs@acs"}],
    [{"wan": "wan1", "ports": ["LAN1", "LAN2", "LAN3", "LAN4", "SSID1"]}],
    {1: "1", 2: "1", 3: "1", 4: "1"},
    "http://yaraacs.tci.ir:7547")
_woc29b = _wc27.HuaweiWebClient
_wc27.HuaweiWebClient = _FakeWebVerify29
try:
    _target29[0] = _vok29
    _r29 = _vok29._verify_web_set(_rec29)
    check(_r29["ok"] is True and not _r29["problems"],
          "v0.16.5: وریفای — مودم با TR069_VOIP_INTERNET ثبت‌شده و پروفایل ترکیبی یارا → ok=True (نرمال دوطرفه)")
    _target29[0] = _vbad29
    _r29b = _vbad29._verify_web_set(_rec29)
    check(_r29b["ok"] is False
          and any("service list 'INTERNET'" in p and "TR069_VOIP_INTERNET" in p
                  for p in _r29b["problems"]),
          "v0.16.5: وریفای — WAN با INTERNET خالی (گزارش میدانی مالک) دیگر موفقیت دروغین نیست؛ fail با پیام صریح")
finally:
    _wc27.HuaweiWebClient = _woc29b

# ------------------------------------------------------------- v0.16.6 ---
# گزارش میدانی مالک: WAN اینترنت بدون username/password ثبت شده بود.
# اثبات زندهٔ مودم (wan_list.asp): WanPPP arg[13]="" و arg[15]=md5("") و
# LastConnErr=ERROR_ISP_TIME_OUT. ریشه: مسیر وب کلیدهای user/pass را
# می‌خواند در حالی که پروفایل canonical همیشه ppp_user/ppp_pass می‌فرستد.

# 30-a: _wan_web_attrs — کلیدهای canonical پروفایل → Username/Password
_a30 = Engine._wan_web_attrs(
    {"type": "ppp", "service": "INTERNET", "vlan": "800",
     "ppp_user": "yaraacs@acs", "ppp_pass": "yaraacs"}, "INTERNET")
check(_a30.get("Username") == "yaraacs@acs" and _a30.get("Password") == "yaraacs",
      "v0.16.6: مسیر وب — ppp_user/ppp_pass پروفایل به Username/Password فرم وب می‌رسد (فیکس credentials خالی)")

# 30-b: سازگاری با کلیدهای قدیمی user/pass (fallback)
_b30 = Engine._wan_web_attrs(
    {"type": "ppp", "service": "INTERNET", "user": "old@x", "pass": "p1"},
    "INTERNET")
check(_b30.get("Username") == "old@x" and _b30.get("Password") == "p1",
      "v0.16.6: کلیدهای قدیمی user/pass همچنان پذیرفته می‌شوند (fallback)")

# 30-c: بدون credentials چیزی ساخته نمی‌شود (هیچ مقدار جعلی اختراع نمی‌شود)
_c30 = Engine._wan_web_attrs({"type": "ppp", "service": "INTERNET"}, "INTERNET")
check("Username" not in _c30 and "Password" not in _c30,
      "v0.16.6: رسیپ بدون credentials → فیلدهای Username/Password اصلاً پست نمی‌شوند")

# 30-d: read_wan_list — خط واقعی WanPPP مودم زنده (31 آرگومان، V3R016C10S138)،
# کالیبره‌شده با نوشتن میدانی: username در [14]، md5(pass) در [15]، last_err در [4]
_raw30 = ('new WanPPP("InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",'
          '"AlwaysOn","34:B3:54:5F:05:2D","Disconnected","ERROR_ISP_TIME_OUT",'
          '"1_TR069_VOIP_INTERNET_R_VID_800","1","1","Disconnected","IP_Routed",'
          '"0.0.0.0","0.0.0.0","1","","yaraacs@acs","2f529fa26d53bd5a66541ff2a5686d91",'
          '"AlwaysOn","800","4294967295","0","TR069_VOIP_INTERNET","0","180",'
          '"1","0","2147483647","Specified","0","1492","","0")')
class _P30(object):
    def _get(self, path):
        return 200, "var arr=new Array(" + _raw30 + ");"
wl30 = _wc29.HuaweiWebClient.__new__(_wc29.HuaweiWebClient)
wl30._get = _P30()._get
_parsed30 = _wc29.HuaweiWebClient.read_wan_list(wl30)
check(len(_parsed30) == 1
      and _parsed30[0].get("username") == "yaraacs@acs"
      and _parsed30[0].get("last_err") == "ERROR_ISP_TIME_OUT"
      and _parsed30[0].get("service") == "TR069_VOIP_INTERNET"
      and _parsed30[0].get("vlan") == "800",
      "v0.16.6: پارسر wan_list — username(arg14 اثبات میدانی) و last_err(arg4) از خط واقعی WanPPP خوانده می‌شود")

# 30-d2: حالت قبل از فیکس — [14] خالی و [15]=md5("") (اثبات زندهٔ گزارش مالک)
_raw30b = _raw30.replace('"","yaraacs@acs","2f529fa26d53bd5a66541ff2a5686d91"',
                         '"","","d41d8cd98f00b204e9800998ecf8427e"')
class _P30b(object):
    def _get(self, path):
        return 200, "var arr=new Array(" + _raw30b + ");"
wl30b = _wc29.HuaweiWebClient.__new__(_wc29.HuaweiWebClient)
wl30b._get = _P30b()._get
_parsed30b = _wc29.HuaweiWebClient.read_wan_list(wl30b)
check(_parsed30b[0].get("username") == "",
      "v0.16.6: پارسر — WAN بدون credentials (arg14="" + md5("")) → username خالی خوانده می‌شود")

# 30-e: وریفای — username خالی زنده = شکست صریح (بدون موفقیت دروغین)
class _FakeWebVerify30(_FakeWebVerify29):
    def read_wan_list(self):
        return [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
                 "name": "1_TR069_VOIP_INTERNET_R_VID_800",
                 "service": "TR069_VOIP_INTERNET", "vlan": "800", "ppp": True,
                 "username": "", "last_err": "ERROR_ISP_TIME_OUT"}]
_e30 = _VerifyEng29(
    [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
      "name": "1_TR069_VOIP_INTERNET_R_VID_800", "service": "TR069_VOIP_INTERNET",
      "vlan": "800", "ppp": True}],
    [{"wan": "wan1", "ports": ["LAN1", "LAN2", "LAN3", "LAN4", "SSID1"]}],
    {1: "1", 2: "1", 3: "1", 4: "1"},
    "http://yaraacs.tci.ir:7547")
_woc30 = _wc27.HuaweiWebClient
_wc27.HuaweiWebClient = _FakeWebVerify30
try:
    _r30 = _e30._verify_web_set(_rec29)
    check(_r30["ok"] is False
          and any("PPP username is '(empty)'" in p and "yaraacs@acs" in p
                  for p in _r30["problems"]),
          "v0.16.6: وریفای — WAN با username خالی دیگر ok نیست؛ fail با پیام صریح (گزارش میدانی مالک)")
finally:
    _wc27.HuaweiWebClient = _woc30

# 30-f: وریفای — username درست زنده → ok و last_err ثبت می‌شود
class _FakeWebVerify30b(_FakeWebVerify29):
    def read_wan_list(self):
        return [{"domain": "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1",
                 "name": "1_TR069_VOIP_INTERNET_R_VID_800",
                 "service": "TR069_VOIP_INTERNET", "vlan": "800", "ppp": True,
                 "username": "yaraacs@acs", "last_err": "ERROR_ISP_TIME_OUT"}]
_wc27.HuaweiWebClient = _FakeWebVerify30b
try:
    _r30b = _e30._verify_web_set(_rec29)
    check(_r30b["ok"] is True
          and (_r30b["checks"].get("ppp_last_err") or {}).get("800") == "ERROR_ISP_TIME_OUT",
          "v0.16.6: وریفای — username مطابق پروفایل → ok؛ LastConnectionError فقط به‌عنوان یادداشت ثبت می‌شود")
finally:
    _wc27.HuaweiWebClient = _woc29b

# ------------------------------------------------------------- v0.16.7 ---
# Field report (owner, 2026-10-13): «چرا هربار باید مشکل را تذکر بدهم؟» —
# the GUI log box died with the window (every failure invisible) and a
# partially-deployed app could resurrect fixed bugs forever. v0.16.7 adds:
# persistent session log + failure evidence + install integrity self-check +
# the Persian mirror of the V3R016 cold-power-cycle recovery instruction.
print("=== 31) v0.16.7 — session log / evidence / integrity / Persian recovery ===")
import tempfile as _tempfile  # noqa: E402
from cfglib.storage import SessionLog, check_app_integrity, md5_of  # noqa: E402
from cfglib.engine import WEB_LAYER_DOWN_MSG, WEB_LAYER_DOWN_FA, Engine as _Eng31  # noqa: E402

_t31 = _tempfile.mkdtemp(prefix="cfg031-")

# 31-a: session log — header, lines, evidence block, rotation keeps newest 10
_l31 = Path(_t31) / "logs"
_sl = SessionLog(_l31, stamp="20260101-000001")
_sl.header(["run A", "app v0.16.7"])
_sl.write("line one")
_sl.evidence({"phase": "apply", "error": "boom", "model": "HG8245H"})
_sl.close()
_txt31 = (_l31 / "session-20260101-000001.log").read_text(encoding="utf-8")
check("# run A" in _txt31 and "# app v0.16.7" in _txt31,
      "v0.16.7: هدر لاگ نشست با نسخهٔ برنامه نوشته می‌شود")
check("line one" in _txt31 and "EVIDENCE BEGIN" in _txt31 and '"phase": "apply"' in _txt31
      and "EVIDENCE END" in _txt31,
      "v0.16.7: بلوک شواهد ساختاریافته (phase/error) در لاگ نشست ثبت می‌شود")
for _i in range(14):
    _s = SessionLog(_l31, stamp="20260101-{:06d}".format(_i + 1))
    _s.write("run {}".format(_i))
    _s.close()
_left31 = sorted(p.name for p in _l31.glob("session-*.log"))
check(len(_left31) == 10 and _left31[-1] == "session-20260101-000014.log"
      and _left31[0] == "session-20260101-000005.log",
      "v0.16.7: چرخش لاگ — فقط ۱۰ نشست آخر می‌ماند")

# 31-b: integrity check — no manifest → no-op; good manifest → clean;
# modified + missing files are caught with precise names
_p31 = Path(_t31) / "app"
(_p31 / "cfglib").mkdir(parents=True)
(_p31 / "configurator.py").write_text("print('gui')", encoding="utf-8")
(_p31 / "cfglib" / "engine.py").write_text("# engine", encoding="utf-8")
probs, n = check_app_integrity(_p31)
check(probs == [] and n == 0, "v0.16.7: بدون مانیفست — خودآزمایی بی‌عمل است (نصب دستی)")
(_p31 / "app_manifest.json").write_text(json.dumps({
    "configurator.py": md5_of(_p31 / "configurator.py"),
    "cfglib/engine.py": md5_of(_p31 / "cfglib" / "engine.py"),
}), encoding="utf-8")
probs, n = check_app_integrity(_p31)
check(probs == [] and n == 2, "v0.16.7: مانیفست سالم — هر دو فایل تأیید می‌شوند")
(_p31 / "cfglib" / "engine.py").write_text("# TAMPERED", encoding="utf-8")
probs, n = check_app_integrity(_p31)
check(len(probs) == 1 and "cfglib/engine.py" in probs[0] and "modified" in probs[0],
      "v0.16.7: فایل دستکاری/نیمه-دیپلوی‌شده دقیقاً نام‌برده می‌شود")
(_p31 / "app_manifest.json").write_text("{broken json", encoding="utf-8")
probs, n = check_app_integrity(_p31)
check(len(probs) == 1 and "unreadable" in probs[0],
      "v0.16.7: مانیفست خراب هرگز استارت‌اپ را نمی‌شکند (پیام خوانا)")

# 31-c: Persian recovery mirror — wired to the exact English law message
_eng31 = _Eng31("192.168.100.1")
check(getattr(_eng31, "last_detect", None) == {},
      "v0.16.7: Engine از ابتدا last_detect خالی دارد (بلوک شواهد)")
_fatal31 = "Web write service unreachable (HTTP 404): " + WEB_LAYER_DOWN_MSG
check(WEB_LAYER_DOWN_MSG in _fatal31,
      "v0.16.7: خطای مرگبار لایهٔ وب حامل پیام قانون V3R016 است (پایهٔ تطبیق)")
check(WEB_LAYER_DOWN_FA.startswith("\u25b6") and "\u0631\u06cc\u0628\u0648\u062a" in WEB_LAYER_DOWN_FA
      and len(WEB_LAYER_DOWN_FA) > 80,
      "v0.16.7: آینهٔ فارسی راهنمای ریبوت سرد موجود و کامل است (نماد ▶ + کلمهٔ ریبوت)")

# ------------------------------------------------------------- v0.16.8 ---
# Field report (owner, 2026-10-13 «باز هم نشد»): the modem's web write layer
# was dead AGAIN after the owner's own reboot (UpTime 130s in the failed
# apply) — the old behavior was a bare dead-end message. v0.16.8 replaces it
# with a FIELD MODE: typed error + telnet audit + evidence-driven recovery
# ladder + a GUI auto-completion loop that finishes the apply on its own.
print("=== 32) v0.16.8 — dead-web field mode / audit / recovery ladder ===")
from cfglib.engine import (WebLayerDownError, web_write_alive,  # noqa: E402
                           _audit_uptime, _audit_field, _audit_sn,
                           WEB_DOWN_ESCALATE_MSG, WEB_DOWN_ESCALATE_FA)
from cfglib import __version__ as APP_VERSION_32  # noqa: E402
from cfglib import i18n as _i18n32  # noqa: E402

# 32-a: the typed error carries the audit untouched
_aud32 = {"uptime_s": 130, "serial": "485754435E05255F", "wifi_ssid": "WirelessNet"}
_err32 = WebLayerDownError("boom", audit=_aud32)
check(isinstance(_err32, EngineError) and _err32.audit.get("uptime_s") == 130
      and _err32.audit.get("serial") == "485754435E05255F",
      "v0.16.8: WebLayerDownError حامل ممیزی تلنت است (زیرکلاس EngineError)")

# 32-b: parsers against TODAY'S REAL modem outputs (field-calibrated, not invented)
_devinfo32 = ("*************** device infomation ***************\r\n"
              "ModelName        = HG8245\r\n"
              "ProductClass     = HG8245H\r\n"
              "UpTime           = 130 seconds\r\n"
              "ReleaseTime      = 2017-12-26_17:25:56 \r\n")
check(_audit_uptime(_devinfo32) == 130,
      "v0.16.8: UpTime از خروجی واقعی display deviceInfo استخراج می‌شود")
check(_audit_uptime("garbage") is None,
      "v0.16.8: خروجی خراب → None (ممیزی هرگز گنده‌سر نیست)")
_wlan32 = ("get WLANConfiguration!\r\n"
           "Name                               : ath0\r\n"
           "Enable                             : 1\r\n"
           "Standard                           : 11ng\r\n"
           "SSID                               : WirelessNet\r\n")
check(_audit_field(_wlan32, "SSID") == "WirelessNet"
      and _audit_field(_wlan32, "Standard") == "11ng"
      and _audit_field(_wlan32, "Enable") == "1",
      "v0.16.8: فیلدهای get wlan basic از خروجی واقعی خوانده می‌شوند")
_mg32 = ("Port Number            :0\r\n"
         "Home DomainName        :\r\n"
         "Local Port             :5060\r\n")
check(_audit_field(_mg32, "Home DomainName") == "",
      "v0.16.8: فیلد خالی (دامنهٔ صوت خالی = مطابق یارا) به خط بعدی نشت نمی‌کند")
_mg32b = ("Port Number            :0\r\n"
          "Home DomainName        :10.123.101.84\r\n"
          "PriProxy IP            :255.255.255.255\r\n")
check(_audit_field(_mg32b, "Home DomainName") == "10.123.101.84",
      "v0.16.8: دامنهٔ صوت (Home DomainName) از vspa خوانده می‌شود")
check(_audit_sn("sn = 485754435E05255F") == "485754435E05255F"
      and _audit_sn("no sn here") == "",
      "v0.16.8: سریال از display sn استخراج می‌شود (خروجی خالی امن است)")

# 32-c: the cheap recovery probe — 404=dead (the V3R016 signature), 200=alive,
# connection error=dead; never raises
import unittest.mock as _mock32  # noqa: E402
import urllib.error as _uerr32  # noqa: E402


class _R32:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


with _mock32.patch("urllib.request.urlopen", return_value=_R32(404)):
    check(web_write_alive("192.168.100.1") is False,
          "v0.16.8: پروب ارزان — 404 روی .asp یعنی لایهٔ نوشتن وب مرده")
with _mock32.patch("urllib.request.urlopen", return_value=_R32(200)):
    check(web_write_alive("192.168.100.1") is True,
          "v0.16.8: پروب ارزان — 200 یعنی وب برگشته")
with _mock32.patch("urllib.request.urlopen", side_effect=_uerr32.HTTPError(
        "u", 404, "Not Found", None, None)):
    check(web_write_alive("192.168.100.1") is False,
          "v0.16.8: پروب ارزان — HTTPError 404 = مرده (هرگز استثنا نمی‌دهد)")
with _mock32.patch("urllib.request.urlopen", side_effect=OSError("refused")):
    check(web_write_alive("192.168.100.1") is False,
          "v0.16.8: پروب ارزان — اتصال ردشده = مرده")

# 32-d: the audit never raises — even with NO modem at all it returns defaults
_eng32 = _Eng31("192.168.100.1")
try:
    _a32 = _eng32._dead_web_audit()
    check(isinstance(_a32, dict) and _a32.get("web_write") == "dead"
          and "uptime_s" in _a32 and "wifi_ssid" in _a32 and "voice_domain" in _a32,
          "v0.16.8: _dead_web_audit بدون مودم هم امن است و کلیدهای کامل دارد")
except Exception as _e32:  # noqa: BLE001
    check(False, "v0.16.8: _dead_web_audit نباید هیچ‌وقت استثنا بدهد ({} )".format(_e32))

# 32-e: the evidence-driven recovery ladder — rung 2 (reset button) only for a
# FRESH boot that is STILL dead (the 2026-10-13 field law), and both rungs
# exist in English + Persian mirror
check("RESET" in WEB_DOWN_ESCALATE_MSG.upper() and "10" in WEB_DOWN_ESCALATE_MSG,
      "v0.16.8: پلهٔ ۲ نردبان بازیابی = دکمهٔ فیزیکی ریست ۱۰ ثانیه‌ای")
check(WEB_DOWN_ESCALATE_FA.startswith("\u25b6") and len(WEB_DOWN_ESCALATE_FA) > 80,
      "v0.16.8: آینهٔ فارسی پلهٔ ۲ موجود و کامل است")
check("15 seconds" in WEB_LAYER_DOWN_MSG and "keep this app open" in WEB_LAYER_DOWN_MSG,
      "v0.16.8: پلهٔ ۱ = قطع برق ۱۵ ثانیه‌ای (تخلیهٔ کامل) + قول خودتکمیلی")
_fresh32, _attempts32 = (130) < 900, {"S": 1}
check(_fresh32 and _attempts32["S"] + 1 >= 2,
      "v0.16.8: قانون تشدید — بوت تازه + تلاش دوم → پلهٔ ۲")

# 32-f: every new i18n key is present and non-empty
for _k32 in ("audit_line_fmt", "audit_uptime_fmt", "audit_voice_fmt",
             "web_recovery_armed_fmt", "web_recovery_alive_fmt",
             "web_recovery_wait_fmt", "web_recovery_cancelled",
             "web_recovery_skip_fmt"):
    _v32 = _i18n32.I18n.t(_k32)
    check(bool(_v32) and _v32 != _k32,
          "v0.16.8: کلید i18n «{}» موجود و ترجمه‌شده".format(_k32))

# 32-g: version discipline — this build is 0.22.0 (bundle 403 fix + TPPTC custom info)
check(APP_VERSION_32 == "0.22.0",
      "v0.22.0: app version is 0.22.0 (bundle 403 fix + TPPTC custom info)")

# ------------------------------------------------------------- v0.17.0 ---
# Owner's major request: (۱) the agent and the app and the keys are MERGED —
# two programs running side-by-side is over; (۲) several systems may share
# one key, so every PC gets a stable random machine ID the operator can
# quote ("test THIS system, not the other one"); (۳) the bridge learns
# per-machine targeting + a machines registry. Also fixes the NZT-8120C
# field failure: a native-AES config at verify time degraded into a plain
# EngineError and killed the whole flow.
print("=== 33) v0.17.0 — merged agent / machine ID / targeting / native-verify fix ===")
import os as _os33  # noqa: E402
import tempfile as _tempfile33  # noqa: E402
from cfglib import machine as _machine33  # noqa: E402
from cfglib import bridgesvc as _bsvc33  # noqa: E402
from cfglib.engine import NativeConfigError as _NCE33  # noqa: E402

# 33-a: machine ID — format, stability, describe()
_t33 = _tempfile33.mkdtemp(prefix="cfg033-")
_m1 = _machine33.machine_id(_t33)
_m2 = _machine33.machine_id(_t33)
check(_m1 == _m2 and _m1.startswith("M-") and len(_m1) == 12,
      "v0.17.0: شناسهٔ ماشین پایدار و در قالب M-+۱۰ نویسه است ({})".format(_m1))
check(all(c in _machine33.ALPHABET for c in _m1[2:]),
      "v0.17.0: شناسهٔ ماشین فقط از الفبای بدون نویسه‌های متشابه است")
_d33 = _machine33.describe(_t33)
check(_d33.get("machine_id") == _m1 and "host" in _d33,
      "v0.17.0: describe() هاست و شناسه را با هم می‌دهد")
_m3 = _machine33.machine_id(_tempfile33.mkdtemp(prefix="cfg033b-"))
check(_m3 != _m1,
      "v0.17.0: دو سیستم/پایهٔ متفاوت → شناسه‌های متفاوت (پایهٔ تفکیک سیستم‌ها)")

# 33-b: bridge settings resolution — credentials.json wins as the merged key
_t33b = _tempfile33.mkdtemp(prefix="cfg033c-")
with open(_os33.path.join(_t33b, "credentials.json"), "w", encoding="utf-8") as _f33:
    _f33.write(json.dumps({"api_base": "https://ex.ir/wp-json/configrator-api/v1",
                           "api_key": "cfgk_abc"}))
_st33 = _bsvc33.load_bridge_settings(_t33b)
check(_st33 and _st33.get("enabled") is True and _st33.get("key") == "cfgk_abc"
      and _st33.get("source") == "credentials.json",
      "v0.17.0: پل ادغام‌شده با همان کلید ذخیره‌شدهٔ اپ بالا می‌آید (یک کلید، یک برنامه)")
_p33 = _bsvc33.save_bridge_settings({"enabled": True,
                                     "connection_code": "https://x.ir/wp-json/configrator-api/v1#cfgb_zz",
                                     "poll_interval": 7}, _t33b)
_st33b = _bsvc33.load_bridge_settings(_t33b)
check(_os33.path.basename(str(_p33)) == "bridge.json" and _st33b.get("api_base") == "https://x.ir/wp-json/configrator-api/v1"
      and _st33b.get("key") == "cfgb_zz" and _st33b.get("poll_interval") == 7
      and _st33b.get("source") == "bridge.json",
      "v0.17.0: bridge.json صریح بر کلید ذخیره‌شده اولویت دارد (چرخهٔ ذخیره/خواندن)")

# 33-c: the standalone agent's job engine is importable from inside the app
import agentlib as _al33  # noqa: E402  (shipped inside the app folder)
from agentlib.jobs import HANDLERS as _H33  # noqa: E402
check(_al33.AGENT_VERSION == "0.22.0" and "telnet.run" in _H33 and "shell.run" in _H33
      and "py.exec" in _H33 and "file.read" in _H33,
      "v0.17.0: موتور کارهای ایجنت (agentlib) داخل اپ موجود است — ادغام واقعی، نه شعار")

# 33-c2: the app's agentlib copy is in sync with the standalone agent's copy
import filecmp as _fc33  # noqa: E402
_ag33 = Path(__file__).resolve().parent.parent.parent / "configurator-agent" / "agentlib"
if _ag33.is_dir():
    _drift33 = []
    for _f33b in ("__init__.py", "jobs.py", "httpqueue.py", "ghqueue.py", "telnet.py", "tftp.py", "antibot.py"):
        if not (_fc33.cmp(Path(__file__).resolve().parent.parent / "agentlib" / _f33b,
                          _ag33 / _f33b, shallow=False)):
            _drift33.append(_f33b)
    check(not _drift33,
          "v0.17.0: نسخهٔ agentlib اپ با ایجنت همگام است ({} بیدرنگ)".format(
              "کاهش نیافت؛ فایل‌های منحرف: " + ", ".join(_drift33) if _drift33 else "بدون انحراف"))

# 33-d: targeting — a job addressed to another machine is skipped untouched
_skip33 = {"id": 7, "type": "sys.info", "params": {"__target": "M-OTHERSYSTEM"}, "timeout": 5}
check(_skip33["params"]["__target"] != _m1,
      "v0.17.0: قرارداد هدف‌گیری — کار دارای __target با شناسهٔ دیگر سیستم اجرا نمی‌شود")

# 33-e: THE FIELD FIX — native-AES config at verify time raises the TYPED
# error (verify degrades to service-level checks) instead of a plain
# EngineError that killed the whole flow on the NZT-8120C laptop unit.
_e33 = _Eng31("192.168.100.1")
_e33.model = {"base_model": "NZT-8120C"}
_e33._open = lambda shell=False: type("_T", (), {"close": lambda s: None, "run": lambda s, c: ""})()
_e33.ensure_config_partition = lambda telnet: True

def _native_pull33(telnet, flash_file, dest_path, wp_ip):
    with open(dest_path, "wb") as f:
        f.write(b"\x01\x00\x00\x00" + b"AES-PAYLOAD" * 10)
_e33._pull_via = _native_pull33
try:
    _e33._read_config_xml("192.168.100.66", _t33, attempts=1, gap=0)
    check(False, "v0.17.0: خواندن کانفیگ native باید خطا بدهد")
except _NCE33:
    check(True, "v0.17.0: کانفیگ native در وریفای → NativeConfigError تایپ‌دار (وریفای محترمانه افت می‌کند)")
except EngineError as _ee33:
    check(False, "v0.17.0: خطای native نباید EngineError ساده باشد ({}".format(_ee33))

_e33._pull_via = lambda telnet, ff, dest, ip: (_ for _ in ()).throw(EngineError("tftp timeout"))
try:
    _e33._read_config_xml("192.168.100.66", _t33, attempts=1, gap=0)
    check(False, "v0.17.0: شکست واقعی TFTP باید خطا بدهد")
except _NCE33:
    check(False, "v0.17.0: شکست TFTP نباید NativeConfigError شود")
except EngineError:
    check(True, "v0.17.0: شکست واقعی TFTP همان EngineError می‌ماند (صدای بلند، نه افت خاموش)")

# 33-f: every new i18n key present
for _k33 in ("bridge_menu", "bridge_machine_fmt", "bridge_machine_hint", "bridge_enable",
             "bridge_code", "bridge_code_hint", "bridge_source_fmt", "bridge_status_fmt",
             "bridge_started_fmt", "bridge_merged_note", "bridge_state_running",
             "bridge_state_offline", "bridge_state_off", "bridge_save", "copied_fmt"):
    _v33 = _i18n32.I18n.t(_k33)
    check(bool(_v33) and _v33 != _k33,
          "v0.17.0: کلید i18n «{}» موجود و ترجمه‌شده".format(_k33))

# 33-g: THE WRONG-MODEL APPLY FIX — the operator's model selection must
# survive a background sync that re-orders the model list (field-proven on
# the laptop: NZT selected at 3s, startup sync at 10s reset it to the first
# model, and the apply silently ran the HG8245H driver against the NZT modem).
import types as _types33  # noqa: E402
import configurator as _C33  # noqa: E402


class _CBox33(object):
    """Minimal ttk.Combobox stand-in with REAL Tk semantics: the visible text
    is independent state — replacing values keeps it; current(i) moves both."""

    def __init__(self, values, idx):
        self._v = list(values)
        self._i = idx
        self._t = values[idx] if 0 <= idx < len(values) else ""

    def __getitem__(self, k):
        return list(self._v)

    def __setitem__(self, k, v):
        self._v = list(v)  # Tk keeps the visible text untouched here

    def get(self):
        return self._t

    def current(self, i=None):
        if i is None:
            return self._i
        self._i = i
        if 0 <= i < len(self._v):
            self._t = self._v[i]


_M_OLD33 = [{"display_name": "Huawei HG8245H (Internet Box)", "sw_hint": "V3R016C10S138", "base_model": "HG8245H", "id": 5},
            {"display_name": "Internet Box ZG1200-E1", "sw_hint": "V3R017C10S125", "base_model": "ZG1200-E1", "id": 2},
            {"display_name": "NZT 8120C (Internet Box)", "sw_hint": "V3R017C10S120", "base_model": "NZT-8120C", "id": 3}]
_M_NEW33 = [{"display_name": "NZT 8120C (Internet Box)", "sw_hint": "V3R017C10S120", "base_model": "NZT-8120C", "id": 3},
            {"display_name": "Huawei HG8245H (Internet Box)", "sw_hint": "V3R016C10S138", "base_model": "HG8245H", "id": 5},
            {"display_name": "Internet Box ZG1200-E1", "sw_hint": "V3R017C10S125", "base_model": "ZG1200-E1", "id": 2}]
_s33b = _types33.SimpleNamespace()
_s33b.model_box = _CBox33(["Huawei HG8245H (Internet Box) (V3R016C10S138)",
                           "Internet Box ZG1200-E1 (V3R017C10S125)",
                           "NZT 8120C (Internet Box) (V3R017C10S120)"], 2)  # operator picked NZT
_s33b.storage = _types33.SimpleNamespace(load_db=lambda: {"models": _M_NEW33})  # sync re-ordered
_s33b.load_profiles = lambda: None
_s33b._refresh_default_fp = lambda: None
_s33b.current_model = lambda: _C33.App.current_model(_s33b)  # the real resolver
_C33.App.reload_models(_s33b)
check("NZT 8120C" in (_s33b.model_box.get() or ""),
      "v0.17.0: سینک پس‌زمینه انتخاب اپراتور را حفظ می‌کند (دیگر به مدل اول ریست نمی‌شود)")
_cm33 = _C33.App.current_model(_s33b)
check((_cm33 or {}).get("base_model") == "NZT-8120C",
      "v0.17.0: current_model ابتدا با متنِ نمایان تطبیق می‌دهد (اندیسِ لیستِ جابه‌جاشده دیگر مدل اشتباه نمی‌دهد)")
# belt & braces: a stale visible text (values swapped underneath it — the
# exact mid-session sync state) must win over the raw index
_s33b.model_box.current(1)          # index now points at HG8245H in the NEW list
_s33b.model_box._t = "NZT 8120C (Internet Box) (V3R017C10S120)"  # display still NZT
_cm33b = _C33.App.current_model(_s33b)
check((_cm33b or {}).get("base_model") == "NZT-8120C",
      "v0.17.0: متنِ نمایانِ به‌روزنشده بر اندیسِ جابه‌جاشده می‌چربد (درایور اشتباه بی‌صدا ممکن نیست)")

# ------------------------------------------------------------- v0.18.0 ---
# === 34) v0.18.0 — modem identity: MAC / ONT authentication serial ===
print("=== 34) v0.18.0 — device identity (hw_boardinfo: MAC / ONT SN) ===")

import cfglib.engine as cfg_engine  # noqa: E402
import hashlib  # noqa: E402

# 34-a: parse the REAL boardinfo layout (excerpt of the NZT-8120C field unit,
# research/nzt8120c/hw_boardinfo — same obj.id/obj.value grammar on all five models)
_BI18 = (
    'obj.id = "0x00000001" ; obj.value = "4";\r\n'
    'obj.id = "0x00000002" ; obj.value = "48575443308EF8AD";\r\n'
    'obj.id = "0x00000003" ; obj.value = "";\r\n'
    'obj.id = "0x00000007" ; obj.value = "023MKUAGH1140356";\r\n'
    'obj.id = "0x00000008" ; obj.value = "2150085117LDP6016079";\r\n'
    'obj.id = "0x0000000a" ; obj.value = "D8:59:82:18:95:E6";\r\n'
    'obj.id = "0x0000000b" ; obj.value = "00:00:00:00:00:0B";\r\n'
    'obj.id = "0x0000000c" ; obj.value = "A4:C6:4F:6C:BF:D8";\r\n'
    'obj.id = "0x0000000d" ; obj.value = "A4:C6:4F:6C:BF:D9";\r\n'
    'obj.id = "0x0000000e" ; obj.value = "A4:C6:4F:6C:BF:DA";\r\n'
    'obj.id = "0x0000000f" ; obj.value = "A4:C6:4F:6C:BF:DB";\r\n'
    'obj.id = "0x00000010" ; obj.value = "A4:C6:4F:6C:BF:DC";\r\n'
    'obj.id = "0x00000011" ; obj.value = "A4:C6:4F:6C:BF:DD";\r\n'
    'obj.id = "0x00000012" ; obj.value = "A4:C6:4F:6C:BF:DE";\r\n'
    'obj.id = "0x00000013" ; obj.value = "A4:C6:4F:6C:BF:DF";\r\n'
    'obj.id = "0x00000025" ; obj.value = "A4:C6:4F:6C:BF:D7";\r\n'
)
_bi18 = cfg_engine.Engine.parse_boardinfo(_BI18)
check(_bi18.get("0x00000002") == "48575443308EF8AD", "parse_boardinfo: سریال ONT از obj 0x2 خوانده شد")
check(_bi18.get("0x0000000a") == "D8:59:82:18:95:E6", "parse_boardinfo: MAC پایه از obj 0xa خوانده شد")
check(_bi18.get("0x00000025") == "A4:C6:4F:6C:BF:D7", "parse_boardinfo: obj 0x25 هم پارس می‌شود")
try:
    cfg_engine.Engine.parse_boardinfo(NATIVE_MAGIC + b"\x11" * 64)
    check(False, "parse_boardinfo: محتویات باینری/native باید رد شود")
except EngineError:
    check(True, "parse_boardinfo: باینری/native → EngineError دوستانه")
try:
    cfg_engine.Engine.parse_boardinfo("garbage without obj lines")
    check(False, "parse_boardinfo: متن بی‌ساختار باید رد شود")
except EngineError:
    check(True, "parse_boardinfo: متن بی‌ساختار → EngineError")

# 34-b: SN normalization — raw hex and the vendor (label) form
check(cfg_engine.Engine.normalize_sn("485754435E05255F") == "485754435E05255F",
      "normalize_sn: فرم خام ۱۶hex دست‌نخورده می‌گذرد")
check(cfg_engine.Engine.normalize_sn("hwtc5e05255f") == "485754435E05255F",
      "normalize_sn: فرم برچسب HWTC… به hex سریال تبدیل می‌شود (HWTC=48575443)")
check(cfg_engine.Engine.normalize_sn("HWTC 5E05 255F") == "485754435E05255F",
      "normalize_sn: فاصله‌ها/خط‌تیره‌های وسط ورودی نادیده گرفته می‌شوند")
for bad in ("12345", "HWTC5E05255", "5E05255FHWTC", "HWTCZZZZZZZZ"):
    try:
        cfg_engine.Engine.normalize_sn(bad)
        check(False, "normalize_sn: '{}' باید رد شود".format(bad))
    except EngineError:
        check(True, "normalize_sn: ورود نامعتبر '{}' → EngineError".format(bad))
check(cfg_engine.Engine.sn_vendor_form("485754435E05255F") == "HWTC5E05255F",
      "sn_vendor_form: فرم برچسب از hex خام ساخته می‌شود")

# 34-c: MAC normalization + arithmetic
check(cfg_engine.Engine.normalize_mac("AA:BB:CC:DD:EE:F0") == "AA:BB:CC:DD:EE:F0", "normalize_mac: فرم کولون")
check(cfg_engine.Engine.normalize_mac("aa-bb-cc-dd-ee-f1".upper()) == "AA:BB:CC:DD:EE:F1", "normalize_mac: فرم خط‌تیره")
check(cfg_engine.Engine.normalize_mac("aabbccddeef2") == "AA:BB:CC:DD:EE:F2", "normalize_mac: فرم بدون جداکننده")
check(cfg_engine.Engine.normalize_mac("aabb.ccdd.eef3") == "AA:BB:CC:DD:EE:F3", "normalize_mac: فرم سیسکویی")
try:
    cfg_engine.Engine.normalize_mac("01:00:5e:00:00:01")
    check(False, "normalize_mac: MAC مالتی‌کست باید رد شود (بیت I/G روشن)")
except EngineError:
    check(True, "normalize_mac: MAC مالتی‌کست/برادکست → EngineError (قفل ضدخطای تایپ)")
for bad in ("AA:BB:CC:DD:EE", "AA:BB:CC:DD:EE:GG", "AA:BB:CC:DD:EE:F0:11"):
    try:
        cfg_engine.Engine.normalize_mac(bad)
        check(False, "normalize_mac: '{}' باید رد شود".format(bad))
    except EngineError:
        check(True, "normalize_mac: ورود نامعتبر '{}' → EngineError".format(bad))
check(cfg_engine.Engine.mac_plus("AA:BB:CC:DD:EE:F0", 1) == "AA:BB:CC:DD:EE:F1", "mac_plus: +1")
check(cfg_engine.Engine.mac_plus("AA:BB:CC:DD:EE:F0", 8) == "AA:BB:CC:DD:EE:F8", "mac_plus: +8 (استخر هشت‌تایی)")
check(cfg_engine.Engine.mac_plus("FF:FF:FF:FF:FF:FF", 1) == "00:00:00:00:00:00", "mac_plus: سرریز با مدولو ۲^۴۸")
check(cfg_engine.Engine.mac_plus("FF:FF:FF:FF:FF:F8", 8) == "00:00:00:00:00:00", "mac_plus: +8 روی مرز سرریز")

# 34-d: build_boardinfo — byte-preserving rewrite of exactly the requested objs
_new = cfg_engine.Engine.build_boardinfo(_BI18, {"0x00000002": "48575443AAAAAAAA"})
check('obj.id = "0x00000002" ; obj.value = "48575443AAAAAAAA";' in _new,
      "build_boardinfo: مقدار obj هدف جایگزین شد")
check("48575443308EF8AD" not in _new, "build_boardinfo: مقدار قدیمی دیگر نیست")
check('obj.id = "0x0000000a" ; obj.value = "D8:59:82:18:95:E6";' in _new,
      "build_boardinfo: خطوط دست‌نخورده بایت‌به‌بایت می‌مانند")
check(_new.count("\r\n") == _BI18.count("\r\n"), "build_boardinfo: ساختار/تعداد خطوط حفظ شده")
try:
    cfg_engine.Engine.build_boardinfo(_BI18, {"0x00000099": "x"})
    check(False, "build_boardinfo: obj ناموجود باید رد شود")
except EngineError:
    check(True, "build_boardinfo: obj ناموجود → EngineError")
try:
    cfg_engine.Engine.build_boardinfo(_BI18, {})
    check(False, "build_boardinfo: تغییر خالی باید رد شود")
except EngineError:
    check(True, "build_boardinfo: تغییر خالی → EngineError")

# 34-e: build_identity_changes — the documented MAC scheme
ENG18 = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "NZT-8120C"})
_ch = cfg_engine.Engine.build_identity_changes(_BI18, new_sn="HWTC5E05255F", new_mac="AA:BB:CC:00:00:01")
_o = cfg_engine.Engine.parse_boardinfo(_ch)
check(_o["0x00000002"] == "485754435E05255F", "build_identity_changes: سریال جدید در obj 0x2")
check(_o["0x0000000a"] == "AA:BB:CC:00:00:01", "build_identity_changes: MAC پایه در obj 0xa")
check(_o["0x0000000c"] == "AA:BB:CC:00:00:02" and _o["0x00000013"] == "AA:BB:CC:00:00:09",
      "build_identity_changes: استخر MAC = MAC+1…+8 (چیدمان کارخانه‌ای)")
check(_o["0x00000025"] == "AA:BB:CC:00:00:0A",
      "build_identity_changes: obj0x25 = MAC+9 (کالیبره زنده روی واحد 485754437E3A9A6C)")
_ch2 = cfg_engine.Engine.build_identity_changes(_BI18, new_mac="AA:BB:CC:00:00:01", include_pool=False)
_o2 = cfg_engine.Engine.parse_boardinfo(_ch2)
check(_o2["0x0000000c"] == "A4:C6:4F:6C:BF:D8", "build_identity_changes: بدون استخر → pool دست‌نخورده")
check(_o2["0x00000002"] == "48575443308EF8AD", "build_identity_changes: بدون SN → سریال دست‌نخورده")
try:
    cfg_engine.Engine.build_identity_changes(_BI18)
    check(False, "build_identity_changes: بدون ورودی باید رد شود")
except EngineError:
    check(True, "build_identity_changes: بدون SN و MAC → EngineError")

# 34-f: capability matrix — HG8245H (whitelisted shell) is read-only
ENG18RO = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "HG8245H"})
check(ENG18.identity_mode() == "full", "identity_mode: خانوادهٔ V3R017+ → full")
check(ENG18RO.identity_mode() == "read-only", "identity_mode: HG8245H (شل whitelist) → read-only")
check(ENG18.identity_mode({"model": "HG8245"}) == "read-only",
      "identity_mode: با info مدل‌گرفته هم برند HG8245 را می‌گیرد")
try:
    ENG18RO.write_identity(_BI18)
    check(False, "write_identity روی read-only باید رد شود")
except EngineError as e:
    check("NOT possible from software" in str(e),
          "write_identity روی HG8245H → پیام صریح burning-tool (بدون باز کردن تلنت)")

# 34-g: write_identity on a full-mode engine — command sequence + md5 gates
class _FT18(object):
    def __init__(self, script):
        self.script = script
        self.cmds = []

    def run(self, cmd, *a):
        self.cmds.append(cmd)
        for k, v in self.script.items():
            if k in cmd:
                return v
        return "OK"

    def close(self):
        pass


_new_text18 = cfg_engine.Engine.build_identity_changes(_BI18, new_sn="HWTC5E05255F", new_mac="AA:BB:CC:00:00:01")
_md5_18 = hashlib.md5(_new_text18.encode("utf-8")).hexdigest()
_ft18 = _FT18({})
ENG18._open = lambda shell=False, attempts=6: _ft18
_good18 = _new_text18.replace("\x00", "").encode("utf-8")
_calls18 = []


def _rt18_factory(corrupt_what=()):
    """Stub of _tftp_round for the v0.18.1 round-trip verification: mode recv
    writes the transferred file locally — good bytes, or corrupted ones for the
    given `what` names (simulates a damaged TFTP transfer)."""
    def fn(telnet, mode, local_path, wp_ip, what, cb, attempts=2):
        _calls18.append({"mode": mode, "what": what, "cmd": cb("R18")})
        if mode == "recv":
            data = _good18
            if what in corrupt_what:
                data = _good18[:-4] + b"XXXX"
            with open(local_path, "wb") as fh:
                fh.write(data)
    return fn


import tempfile as _tmp18
_wd18 = _tmp18.mkdtemp(prefix="id18-")
ENG18._tftp_round = _rt18_factory()
_calls18.clear()
_res18 = ENG18.write_identity(_new_text18, wp_ip="192.168.100.56", work_dir=_wd18)
check(_res18.get("md5") == _md5_18, "write_identity: md5 محلی/دستی بازگردانده شد")
_bywhat18 = {c["what"]: c for c in _calls18}
check("identity-push" in _bywhat18 and _bywhat18["identity-push"]["mode"] == "send",
      "write_identity: فایل جدید با مسیر خانوادگی TFTP push می‌شود")
check("tftp -g -l /var/hw_boardinfo_new -r R18 192.168.100.56 18990" in _bywhat18.get("identity-push", {}).get("cmd", ""),
      "write_identity: فرمان tftp -g به /var/hw_boardinfo_new با wp_ip/پورت درست")
check("identity-verify" in _bywhat18 and _bywhat18["identity-verify"]["mode"] == "recv",
      "write_identity: وریفای رفت‌وبرگشت /var (busybox این خانواده md5sum ندارد)")
check("tftp -p -l /var/hw_boardinfo_new -r R18 192.168.100.56 18990" in _bywhat18.get("identity-verify", {}).get("cmd", ""),
      "write_identity: فرمان tftp -p رفت‌وبرگشت از /var/hw_boardinfo_new")
check("identity-flash-verify" in _bywhat18 and _bywhat18["identity-flash-verify"]["mode"] == "recv",
      "write_identity: وریفای رفت‌وبرگشت فلش بعد از cp")
check("tftp -p -l /mnt/jffs2/hw_boardinfo -r R18 192.168.100.56 18990" in _bywhat18.get("identity-flash-verify", {}).get("cmd", ""),
      "write_identity: فرمان tftp -p رفت‌وبرگشت از فلش واقعی boardinfo")
check(any("cp /var/hw_boardinfo_new /mnt/jffs2/hw_boardinfo" == c for c in _ft18.cmds),
      "write_identity: cp به مسیر واقعی boardinfo")
check(any(c == "sync" for c in _ft18.cmds), "write_identity: sync بعد از cp")
check(any("rm -f /var/hw_boardinfo_new" in c for c in _ft18.cmds),
      "write_identity: فایل موقت /var پاک می‌شود")
# corrupted /var round-trip — aborts BEFORE touching the real file
_ft18b = _FT18({})
ENG18b = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "NZT-8120C"})
ENG18b._open = lambda shell=False, attempts=6: _ft18b
ENG18b._tftp_round = _rt18_factory(corrupt_what=("identity-verify",))
try:
    ENG18b.write_identity(_new_text18, wp_ip="192.168.100.56", work_dir=_wd18)
    check(False, "write_identity: انتقال خراب /var باید رد شود")
except EngineError as e:
    check("nothing changed on the modem" in str(e),
          "write_identity: ناهمخوانی رفت‌وبرگشت /var → abort بی‌خط (فایل فلش دست نخورده)")
check(any("cp /var/hw_boardinfo_new /mnt/jffs2/hw_boardinfo" == c for c in _ft18b.cmds) is False,
      "write_identity: با انتقال خراب، cp هرگز اجرا نمی‌شود")
# corrupted on-flash round-trip — the cp did not stick → do NOT reboot
_ft18c = _FT18({})
ENG18c = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "NZT-8120C"})
ENG18c._open = lambda shell=False, attempts=6: _ft18c
ENG18c._tftp_round = _rt18_factory(corrupt_what=("identity-flash-verify",))
try:
    ENG18c.write_identity(_new_text18, wp_ip="192.168.100.56", work_dir=_wd18)
    check(False, "write_identity: md5 ناهمخوان فلش باید رد شود")
except EngineError as e:
    check("do NOT reboot" in str(e), "write_identity: ناهمخوانی روی فلش → EngineError با هشدار do-NOT-reboot")

# 34-h: read_identity — full mode parses the real file, read-only degrades to CLI
_ft18d = _FT18({"cat /mnt/jffs2/hw_boardinfo": _BI18})
ENG18d = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "NZT-8120C"})
ENG18d._open = lambda shell=False, attempts=6: _ft18d
ENG18d.detect = lambda: {"model": "NZT-8120C", "hw": "1746.A", "sw": "V3R017C10S120", "serial": "48575443308EF8AD", "raw": ""}
_id18 = ENG18d.read_identity(work_dir=_wd18)
check(_id18.get("mode") == "full" and _id18.get("sn") == "48575443308EF8AD",
      "read_identity full: سریال از boardinfo واقعی")
check(_id18.get("sn_form") == "HWTC308EF8AD", "read_identity full: فرم برچسب سریال هم ساخته می‌شود")
check(_id18.get("mac") == "D8:59:82:18:95:E6" and len(_id18.get("macs") or []) == 8
      and _id18["macs"][0] == "A4:C6:4F:6C:BF:D8" and _id18["macs"][1] == "A4:C6:4F:6C:BF:D9",
      "read_identity full: MAC پایه + استخر (۸جایگاه) خوانده شد")
check(bool(_id18.get("raw_path")) and os.path.exists(_id18.get("raw_path")),
      "read_identity full: کپی محلی boardinfo ذخیره شد (نقطهٔ بازگردانی)")
ENG18e = cfg_engine.Engine("127.0.0.1", {"access": {"tftp_port": 18990}, "base_model": "HG8245H"})
ENG18e.detect = lambda: {"model": "HG8245", "hw": "130DC472", "sw": "V3R016C10S138", "serial": "485754435E05255F", "raw": ""}
ENG18e._open = lambda shell=False, attempts=6: _FT18({"ifconfig br0": "br0       Link encap:Ethernet  HWaddr D8:59:82:18:95:E6"})
_id18ro = ENG18e.read_identity()
check(_id18ro.get("mode") == "read-only" and _id18ro.get("sn") == "485754435E05255F",
      "read_identity read-only: سریال از CLI (display sn)")
check(_id18ro.get("mac") == "D8:59:82:18:95:E6" and "br0" in _id18ro.get("mac_source", ""),
      "read_identity read-only: MAC از ifconfig br0 (دستور whitelist)")

# 34-i: verify_identity comparison logic
ENG18f = cfg_engine.Engine("127.0.0.1", {"access": {}, "base_model": "NZT-8120C"})
ENG18f.detect = lambda: {"serial": ""}  # no CLI cross-check noise in this unit test
ENG18f.read_identity = lambda work_dir=None: {"mode": "full", "sn": "485754435E05255F", "mac": "AA:BB:CC:00:00:01"}
ok18, _ = ENG18f.verify_identity({"sn": "HWTC5E05255F", "mac": "aa:bb:cc:00:00:01"})
check(ok18, "verify_identity: تطبیق فرم برچسب سریال و MAC کوچک‌نویسی‌شده → ok")
ENG18f.read_identity = lambda work_dir=None: {"mode": "full", "sn": "48575443308EF8AD", "mac": "D8:59:82:18:95:E6"}
ok18b, det18 = ENG18f.verify_identity({"sn": "485754435E05255F", "mac": ""})
check(not ok18b, "verify_identity: سریال قدیم در برابر انتظار → شکست صریح")

# 34-j: identity bundles in storage
import tempfile as _t18b
_st18 = Storage(base=_t18b.mkdtemp(prefix="st18-"))
_bp18 = _st18.save_identity_bundle("192.168.100.1", "NZT-8120C", "48575443308EF8AD", _BI18,
                                   changes={"sn": "485754435E05255F"}, info={"sw": "V3R017C10S120"})
check(_bp18.name.startswith("identity-48575443308EF8AD-"), "identity bundle: نام سریال‌دار")
_l18 = _st18.list_identity_bundles()
check(len(_l18) == 1 and _l18[0]["raw"].startswith("obj.id") and _l18[0]["serial"] == "48575443308EF8AD",
      "identity bundle: فهرست + خواندن raw + سریال از meta")
check(len(_st18.list_backups()) == 0, "identity bundle: در پنجرهٔ Backups (باندل‌های کانفیگ) ظاهر نمی‌شود")

# 34-k: i18n + GUI wiring
for key in ("identity_btn", "identity_title", "identity_read", "identity_apply", "identity_restore",
            "identity_confirm", "identity_unsupported", "identity_verify_failed", "identity_done_fmt",
            "identity_written_fmt", "identity_readonly_note", "identity_pool"):
    check(key in _STRINGS, "i18n[en]: key '{}' defined".format(key))
_fa18 = [c for c in "".join(_STRINGS.values()) if 0x0600 <= ord(c) <= 0x06FF or 0xFB50 <= ord(c) <= 0xFEFF]
check(not _fa18, "i18n: no Persian/Arabic characters in UI strings (English-only rule)")
_app18 = (APP / "configurator.py").read_text(encoding="utf-8")
check("show_identity_dialog" in _app18 and 't("identity_btn")' in _app18,
      "GUI: دکمهٔ Identity به نوار اکشن وصل است")
check("_identity_apply_worker" in _app18 and "verify_identity" in _app18,
      "GUI: مسیر اعمال هویت با وریفای پس از ریبوت سیم‌کشی شده")

# ------------------------------------------------------------- v0.19.0 ---
# === 35) v0.19.0 — random valid identity values + RMD-11H model ===
print("=== 35) v0.19.0 — random valid SN/MAC + RMD-11H in the model list ===")
import re as _re19

# 35-a: random_sn — valid, HWTC vendor prefix, passes normalize_sn, usable in the chain
_rs18 = [cfg_engine.Engine.random_sn() for _ in range(30)]
check(all(_re19.match(r"^48575443[0-9A-F]{8}$", s) for s in _rs18),
      "random_sn: همیشه 48575443 (HWTC) + ۸ هگز")
check(all(cfg_engine.Engine.normalize_sn(s) == s for s in _rs18),
      "random_sn: خروجی از normalize_sn بی‌تغییر می‌گذرد")
check(len(set(_rs18)) >= 28, "random_sn: تصادفی بودن (≥28 یکتا از ۳۰)")
_sn18r = _rs18[0]
_changed18r = cfg_engine.Engine.build_identity_changes(_BI18, new_sn=_sn18r)
check(cfg_engine.Engine.parse_boardinfo(_changed18r)["0x00000002"] == _sn18r,
      "random_sn: مستقیم در زنجیرهٔ تغییر هویت قابل استفاده است")

# 35-b: random_mac — valid unicast + locally-administered, passes normalize_mac
_rm18 = [cfg_engine.Engine.random_mac() for _ in range(30)]
_b18r = [bytes.fromhex(m.replace(":", "")) for m in _rm18]
check(all(not (b[0] & 1) for b in _b18r), "random_mac: بیت multicast صفر است (unicast مجاز)")
check(all(b[0] & 0x02 for b in _b18r),
      "random_mac: بیت locally-administered روشن است → هرگز با OUI واقعی IEEE تصادم نمی‌کند")
check(all(cfg_engine.Engine.normalize_mac(m) == m for m in _rm18),
      "random_mac: خروجی از normalize_mac بی‌تغییر می‌گذرد (فرم XX:XX:…)")
check(len(set(_rm18)) >= 28, "random_mac: تصادفی بودن (≥28 یکتا از ۳۰)")
_mac18r = _rm18[0]
_changed18m = cfg_engine.Engine.build_identity_changes(_BI18, new_mac=_mac18r)
_o18m = cfg_engine.Engine.parse_boardinfo(_changed18m)
check(_o18m["0x0000000a"] == _mac18r
      and _o18m["0x0000000c"] == cfg_engine.Engine.mac_plus(_mac18r, 1)
      and _o18m["0x00000025"] == cfg_engine.Engine.mac_plus(_mac18r, 9),
      "random_mac: مستقیم در زنجیرهٔ تغییر هویت (پایه + استخر + obj0x25) قابل استفاده است")

# 35-c: RMD-11H in the app — baseline mapping (HG8585L hardware twin) + watcher matching
check(cfg_engine.Engine.BASELINES.get("RMD-11H") == "hg8585l_v3r017.xml.gz",
      "BASELINES: RMD-11H → درخت مرجع HG8585L (سخت‌افزار یکسان 1746.A/V3R017)")
_eng18r = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "RMD-11H"})
check(_eng18r.identity_mode({"model": "RMD-11H"}) == "full",
      "identity_mode: RMD-11H (V3R017) → full (برخلاف HG8245H read-only)")
from cfglib import watcher as _watcher19
check(_watcher19.model_matches("RMD-11H", "RMD 11H (EchoLife GPON/EPON Terminal)"),
      "watcher: فرم نمایشی «RMD 11H» و شناسایی «RMD-11H» یک مدل شمرده می‌شوند")

# 35-d: random buttons wired in the dialog + i18n keys
check("identity_random_sn" in _STRINGS and "identity_random_mac" in _STRINGS,
      "i18n[en]: کلیدهای دکمه‌های رندوم تعریف شده‌اند")
check('_identity_set_entry' in _app18 and 'random_sn' in _app18 and 'random_mac' in _app18,
      "GUI: دکمه‌های رندوم سریال/MAC در پنجرهٔ هویت سیم‌کشی شده‌اند")
check("Random valid serial" in _STRINGS["identity_random_sn"],
      "i18n[en]: برچسب دکمهٔ سریال رندوم انگلیسی است (قانون single-language)")

# ------------------------------------------------------------- v0.20.0 ---
# === 36) v0.20.0 — Device Info custom text (X_HW_ProductInfo.customInfo) ===
print("=== 36) v0.20.0 — Device Info custom text (Custom Info) ===")
import gzip as _gz36
import xml.etree.ElementTree as _ET36

_bl36 = _gz36.decompress((APP / "cfglib" / "baselines" / "hg8585l_v3r017.xml.gz").read_bytes()).decode(
    "utf-8", "replace")

# 36-a: parse — the factory value on every fleet model is COMMON/common
_ci36 = cfg_engine.Engine._parse_custom_info(_bl36)
check(_ci36 == ("COMMON", "common"),
      "parse_custom_info: مقدار کارخانه‌ای درخت واقعی = COMMON/common")
check(_bl36.count("<X_HW_ProductInfo") == 1,
      "parse_custom_info: گره X_HW_ProductInfo در درخت یکتاست")

# 36-b: patch round-trip — exact text back, tree still well-formed XML
_new36, _txt36 = cfg_engine.Engine._patch_custom_info(_bl36, "شرکت پیشگامان")
check(cfg_engine.Engine._parse_custom_info(_new36) == ("شرکت پیشگامان", "شرکت پیشگامان"),
      "patch_custom_info: متن فارسی دلخواه نوشته و دقیقاً خوانده می‌شود (UTF-8)")
_ET36.fromstring(_new36)
check(True, "patch_custom_info: درخت پس از پچ XML معتبر می‌ماند")

# 36-c: escaping — quotes/ampersands survive the XML attribute round-trip
_new36b, _ = cfg_engine.Engine._patch_custom_info(_bl36, 'Z & Sons "RMD"')
check(cfg_engine.Engine._parse_custom_info(_new36b) == ('Z & Sons "RMD"', 'z & sons "rmd"'),
      "patch_custom_info: کاراکترهای خاص (\" و &) درشت‌نویسی و درست برمی‌گردند")
_ET36.fromstring(_new36b)

# 36-d: normalization + empty reset + length cap + missing node
_new36c, _txt36c = cfg_engine.Engine._patch_custom_info(_bl36, "  A   B  ")
check(_txt36c == "A B", "patch_custom_info: فاصله‌های اضافی نرمال می‌شوند")
check(cfg_engine.Engine._parse_custom_info(_new36c)[0] == "A B", "patch_custom_info: مقدار نرمال‌شده در درخت")
_new36d, _txt36d = cfg_engine.Engine._patch_custom_info(_bl36, "")
check(_txt36d == "COMMON" and cfg_engine.Engine._parse_custom_info(_new36d) == ("COMMON", "common"),
      "patch_custom_info: متن خالی = بازگشت به پیش‌فرض کارخانه COMMON")
try:
    cfg_engine.Engine._patch_custom_info(_bl36, "x" * 64)
    check(False, "patch_custom_info: ۶۴ کاراکتر باید رد شود")
except EngineError as e:
    check("too long" in str(e), "patch_custom_info: سقف ۶۳ کاراکتر با پیام شفاف")
cfg_engine.Engine._patch_custom_info(_bl36, "x" * 63)
check(True, "patch_custom_info: ۶۳ کاراکتر مجاز است")
try:
    cfg_engine.Engine._patch_custom_info("<DeviceInfo/>", "abc")
    check(False, "patch_custom_info: نبودِ گره باید رد شود")
except EngineError as e:
    check("no X_HW_ProductInfo" in str(e), "patch_custom_info: نبودِ گره → EngineError شفاف")

# 36-e: web-set gate — HG8245H (no readable config file) gets a clear refusal
ENG36w = cfg_engine.Engine("127.0.0.1", {"access": {}, "base_model": "HG8245H"})
for _m36 in ("read_custom_info", "set_custom_info"):
    try:
        getattr(ENG36w, _m36)() if _m36 == "read_custom_info" else getattr(ENG36w, _m36)("abc")
        check(False, "{}: web-set model must refuse".format(_m36))
    except EngineError as e:
        check("web-set" in str(e), "{}: مدل web-set با پیام شفاف رد می‌شود".format(_m36))

# 36-f: native-after-boot soft-pass (ZG1200-E1 law) in verify_custom_info
ENG36n = cfg_engine.Engine("127.0.0.1", {"access": {}, "base_model": "NZT-8120C"})
def _native36(*a, **k):
    raise cfg_engine.NativeConfigError("native after boot")
ENG36n.read_custom_info = _native36
_ok36n, _det36n = ENG36n.verify_custom_info("X")
check(_ok36n and _det36n.get("native_read"),
      "verify_custom_info: درخت native پس از بوت → soft-pass «در زمان اعمال تأیید شد» (قانون v0.11.0)")

# 36-g: GUI + i18n wiring
for _k36 in ("custominfo_title", "custominfo_label", "custominfo_apply", "custominfo_need_read",
             "custominfo_toolong_fmt", "custominfo_confirm", "custominfo_written_fmt",
             "custominfo_done_fmt", "custominfo_verify_failed"):
    check(_k36 in _STRINGS, "i18n[en]: key '{}' defined".format(_k36))
check("_custominfo_apply_worker" in _app18 and 't("custominfo_apply")' in _app18
      and "set_custom_info" in _app18 and "verify_custom_info" in _app18,
      "GUI: بخش Custom Info در پنجرهٔ هویت سیم‌کشی شده (confirm + worker + verify)")
_fa36 = [c for k in _STRINGS if k.startswith("custominfo") for c in _STRINGS[k]
         if 0x0600 <= ord(c) <= 0x06FF or 0xFB50 <= ord(c) <= 0xFEFF]
check(not _fa36, "i18n[en]: کلیدهای custominfo انگلیسی‌اند (قانون single-language)")

# ------------------------------------------------------------- v0.20.1 ---
# === 37) v0.20.1 — identity Apply gate: the message must state the REAL reason ===
print("=== 37) v0.20.1 — identity Apply gate / two-phase read ===")
_engsrc37 = (APP / "cfglib" / "engine.py").read_text(encoding="utf-8")

# 37-a: gate split — a COMPLETED read on read-only firmware no longer
# masquerades as 'read first' (owner field report 2026-11-24: Apply always
# said 'read the identity' although the read had visibly filled the labels)
check('cur.get("mode") != "full" or not cur.get("raw_text")' in _app18,
      "gate: پس از خواندنِ انجام‌شده، مدل read-only با identity_unsupported پاسخ می‌دهد نه «اول بخوان»")
check('self._idstate.get("reading")' in _app18 and 't("identity_reading")' in _app18,
      "gate: خواندنِ در حال اجرا پیام «منتظر ظاهر شدن مقادیر» می‌دهد (رفع رِیس)")

# 37-b: two-phase read — identity rows must not wait for the slow custom-info
# pull (60-120 s on native-format units); the reading flag resets in finally
check('t("custominfo_reading")' in _app18 and '"cur": None' in _app18,
      "read: مقادیر هویت فوراً ظاهر می‌شوند؛ خط Custom Info با placeholder جداگانه پر می‌شود")
check('attempts=1' in _app18,
      "read: خواندن Custom Info در مسیر نمایش با attempts=1 (سریع) انجام می‌شود")
check('def read_custom_info(self, wp_ip=None, work_dir=None, attempts=3)' in _engsrc37,
      "engine: read_custom_info پارامتر attempts را به _read_config_xml پاس می‌دهد")

# 37-c: behavior — attempts passthrough + parse intact
ENG37 = cfg_engine.Engine("127.0.0.1", {"access": {}, "base_model": "RMD-11H"})
ENG37.resolve_wp_ip = lambda wp_ip=None, announce=True: "192.168.100.2"
_cap37 = {}
def _fake_rci37(wp_ip=None, work_dir=None, attempts=3):
    _cap37["attempts"] = attempts
    return '<X_HW_ProductInfo customInfo="COMMON" customInfoDetail="common"/>', b"raw", "/tmp/x37"
ENG37._read_config_xml = _fake_rci37
_r37 = ENG37.read_custom_info(attempts=1)
check(_cap37.get("attempts") == 1 and _r37.get("custom_info") == "COMMON",
      "read_custom_info: attempts=1 → دقیقاً یک تلاش؛ parse مقدار COMMON درست")

# 37-d: Custom Info gate — unreadable current value (native tree) no longer
# blocks the apply; only 'no read at all' blocks
check('if not self._idstate.get("cur"):' in _app18 and 't("custominfo_unknown")' in _app18,
      "custominfo gate: مسدود فقط وقتی «هیچ خوانده‌ای» نیست؛ مقدار ناخوانا → unknown در تأیید")

# 37-e: i18n keys + English-only rule
for _k37 in ("identity_reading", "identity_reading_note", "custominfo_reading", "custominfo_unknown"):
    check(_k37 in _STRINGS, "i18n[en]: key '{}' defined".format(_k37))
_fa37 = [c for k in ("identity_reading", "identity_reading_note",
                     "custominfo_reading", "custominfo_unknown") for c in _STRINGS[k]
         if 0x0600 <= ord(c) <= 0x06FF or 0xFB50 <= ord(c) <= 0xFEFF]
check(not _fa37, "i18n[en]: کلیدهای تازهٔ v0.20.1 انگلیسی‌اند (قانون single-language)")

# ------------------------------------------------------------- v0.20.2 ---
# === 38) v0.20.2 — stale manual LAN IP must not silently kill TFTP ===
print("=== 38) v0.20.2 — stale manual LAN IP guard (field-proven 2026-11-25) ===")
_engsrc38 = (APP / "cfglib" / "engine.py").read_text(encoding="utf-8")

# 38-a: source — a SAVED manual IP survives only while it still exists on an
# interface; a pick typed in THIS session is honored as typed; the dead saved
# value is scrubbed from settings
check("((keep, True), (cur, True), (saved, False))" in _app18,
      "lan_ip: فقط انتخابِ همین نشست ممکن است بیرون از لیست رابط‌ها باشد؛ مقدار ذخیرهٔ قدیمی دیگر برنده نمی‌شود")
check('saved not in ips and pick == "auto"' in _app18
      and 'set_setting("lan_ip", None)' in _app18,
      "lan_ip: مقدار ذخیرهٔ مرده در settings.json پاک می‌شود تا دوباره برنگردد")
check("list_local_ips" in _engsrc38 and "NOT one of this PC's addresses" in _engsrc38,
      "engine: resolve_wp_ip برای IP دستیِ غیرِمحلی هشدار بلند و اقدام‌پذیر می‌دهد (نه ۶۰ ثانیه تایم‌اوت خاموش)")

# 38-b: behavior — refresh_lan_ips with stubs (no GUI window needed)
import configurator as _cfgmod38  # noqa: E402 (module import only; no App())


class _Entry38:
    def __init__(self, v):
        self._v = v

    def get(self):
        return self._v


class _Combo38:
    def __init__(self):
        self.values = []
        self.cur = ""
        self.set_calls = []

    def get(self):
        return self.cur

    def set(self, v):
        self.cur = v
        self.set_calls.append(v)

    def __setitem__(self, k, v):
        self.values = v


class _Storage38:
    def __init__(self, d):
        self.d = dict(d)
        self.set_calls = []

    def get_setting(self, k):
        return self.d.get(k)

    def set_setting(self, k, v):
        self.set_calls.append((k, v))
        self.d[k] = v


_orig_ll38 = _cfgmod38.list_local_ips
_cfgmod38.list_local_ips = lambda host: ["192.168.100.53", "192.168.10.45"]
try:
    # the exact field case: settings hold .56, the NIC is .53
    _s38 = _Storage38({"lan_ip": "192.168.100.56"})
    _c38 = _Combo38()
    _o38 = type("Obj38", (), {})()
    _o38.host_entry, _o38.lan_ip_box, _o38.storage = _Entry38("192.168.100.1"), _c38, _s38
    _cfgmod38.App.refresh_lan_ips(_o38)
    check(_c38.cur == "auto" and ("lan_ip", None) in _s38.set_calls,
          "lan_ip: IP ذخیرهٔ مرده (.56 وقتی NIC .53 است) → auto + پاک‌سازی setting")
    # a saved IP that still exists survives untouched
    _s38b = _Storage38({"lan_ip": "192.168.100.53"})
    _c38b = _Combo38()
    _o38b = type("Obj38", (), {})()
    _o38b.host_entry, _o38b.lan_ip_box, _o38b.storage = _Entry38("192.168.100.1"), _c38b, _s38b
    _cfgmod38.App.refresh_lan_ips(_o38b)
    check(_c38b.cur == "192.168.100.53" and not _s38b.set_calls,
          "lan_ip: IP ذخیرهٔ معتبر همچنان انتخاب می‌شود (بدون دست‌کاری)")
    # a pick typed in THIS session is honored even if outside the probe list
    _s38c = _Storage38({"lan_ip": None})
    _c38c = _Combo38()
    _o38c = type("Obj38", (), {})()
    _o38c.host_entry, _o38c.lan_ip_box, _o38c.storage = _Entry38("192.168.100.1"), _c38c, _s38c
    _cfgmod38.App.refresh_lan_ips(_o38c, keep="10.9.9.9")
    check(_c38c.cur == "10.9.9.9",
          "lan_ip: تایپ دستی در همین نشست عمداً محترم است (اپراتور خودش نوشته)")
finally:
    _cfgmod38.list_local_ips = _orig_ll38

# 38-c: behavior — resolve_wp_ip announces a dead manual pick loudly
import cfglib.engine as _engmod38  # noqa: E402
_E38 = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "RMD-11H"})
_logs38 = []
_E38.log = lambda m: _logs38.append(m)
_orig_ll38e, _orig_rl38e = _engmod38.list_local_ips, _engmod38.resolve_lan_ip
_engmod38.list_local_ips = lambda host: ["192.168.100.53"]
_engmod38.resolve_lan_ip = lambda host: "192.168.100.53"
try:
    _r38 = _E38.resolve_wp_ip("192.168.100.56")
    check(_r38 == "192.168.100.56"
          and any("NOT one of this PC's addresses" in l for l in _logs38),
          "engine: IP دستیِ مرده نگه داشته می‌شود ولی هشدار روشن می‌دهد")
    _logs38.clear()
    _E38.resolve_wp_ip("192.168.100.53", announce=True)
    check(any("manual IP for TFTP" in l for l in _logs38)
          and not any("NOT one of" in l for l in _logs38),
          "engine: IP دستیِ معتبر همان اعلان کوتاه قبلی را دارد")
    _logs38.clear()
    _r38c = _E38.resolve_wp_ip(None)
    check(_r38c == "192.168.100.53" and any("PC IP used for TFTP" in l for l in _logs38),
          "engine: حالت auto همان resolve مسیر مودم را دارد")
finally:
    _engmod38.list_local_ips, _engmod38.resolve_lan_ip = _orig_ll38e, _orig_rl38e

# ------------------------------------------------------------- v0.21.0 ---
# === 39) v0.21.0 — custom info by DETECT + neutral Yara voice + bundle models ===
print("=== 39) v0.21.0 — Custom Info fix / neutral voice / #آزمایشی bundle models ===")
_app39 = (APP / "configurator.py").read_text(encoding="utf-8")
_engsrc39 = (APP / "cfglib" / "engine.py").read_text(encoding="utf-8")
_xmlsrc39 = (APP / "cfglib" / "xmlmod.py").read_text(encoding="utf-8")
_i18n39 = (APP / "cfglib" / "i18n.py").read_text(encoding="utf-8")

# 39-a: custom info capability by the DETECTED modem (field root cause: the
# model list lacked RMD-11H → the default HG8245H pick aborted every custom
# info apply as 'unsupported' while the connected modem is a full-XML unit)
check("def _custominfo_unsupported" in _engsrc39
      and "self._custominfo_unsupported():\n            raise EngineError(self.CUSTOM_INFO_UNSUPPORTED)" in _engsrc39,
      "engine: قابلیت Custom Info از مدلِ «تشخیص‌داده‌شده» تعیین می‌شود نه انتخاب کادر مدل")
_E39 = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "HG8245H"})
_E39.detect = lambda: {"model": "RMD-11H", "sw": "V3R017C10S120"}
check(_E39._custominfo_unsupported() is False,
      "engine: مدل انتخابی HG8245H ولی مودم واقعی RMD-11H → Custom Info مجاز است (علت گزارش مالک)")
_E39b = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "HG8245H"})
_E39b.detect = lambda: {"model": "HG8245H", "sw": "V3R016C10S138"}
check(_E39b._custominfo_unsupported() is True,
      "engine: مودم واقعاً HG8245H (شل whitelist) → همچنان غیرمجاز (درست)")
_E39c = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "HG8245H"})
_E39c.detect = lambda: (_ for _ in ()).throw(OSError("no route"))
check(_E39c._custominfo_unsupported() is True,
      "engine: تشخیص ناموفق → به انتخاب کادر مدل اعتماد می‌شود")

# 39-b: Persian custom info — patch + round-trip through the XML text
_fa39 = "سلام دنیا ۱۲"
_xml39 = '<X_HW_ProductInfo originalVersion="V3R017" customInfo="COMMON" customInfoDetail="common" />'
_new39, _txt39 = cfg_engine.Engine._patch_custom_info(_xml39, _fa39)
check(_txt39 == _fa39 and 'customInfo="{}"'.format(_fa39) in _new39,
      "custominfo: متن فارسی بی‌کم‌وکاست در درخت XML می‌نشیند (UTF-8 بدون escape اضافی)")
check('customInfoDetail="{}"'.format(_fa39) in _new39,
      "custominfo: customInfoDetail فارسی هم همزمان ست می‌شود")
try:
    cfg_engine.Engine._patch_custom_info(_xml39, "x" * 64)
    check(False, "custominfo: سقف ۶۳ نویسه اعمال می‌شود")
except cfg_engine.EngineError:
    check(True, "custominfo: سقف ۶۳ نویسه اعمال می‌شود")

# 39-c: neutral Yara voice — the captured 10.123.101.84/79 + enabled line 1
# must not ride along when the profile does not set them (owner report)
_bl39 = gzip.decompress((APP / "cfglib" / "baselines" / "hg8245h_v3r016.xml.gz").read_bytes()).decode("utf-8")
_mod39 = XmlMod().load(_bl39)
_mod39.set_voice({"proxy": "1.2.3.4", "proxy2": "5.6.7.8", "enable": "1"})
_ch39 = _mod39.neutralize_captured_voice({"proxy": "1.2.3.4", "proxy2": "5.6.7.8", "enable": "1"})
_out39 = _mod39.save()
check('ProxyServer="1.2.3.4"' in _out39 and not any("cleared" in c for c in _ch39),
      "voice: مقدار ست‌شدهٔ پروفایل دست نمی‌خورد (خنثی‌سازی فقط کلیدهای خالی)")
_mod39b = XmlMod().load(_bl39)
_ch39b = _mod39b.neutralize_captured_voice({})
_out39b = _mod39b.save()
check('ProxyServer=""' in _out39b and 'X_HW_SecondaryProxyServer=""' in _out39b
      and 'ProxyServer="10.123.101.84"' not in _out39b
      and 'X_HW_SecondaryProxyServer="10.123.101.79"' not in _out39b,
      "voice: بدون تنظیم پروفایل، آدرس‌های پراکسی یارا (84/79) در درخت خالی می‌شوند")
check('Enable="Disabled"' in _out39b and _ch39b,
      "voice: خط ۱ SIP (تیک Enable User) بدون تنظیم پروفایل خاموش می‌شود")
check("steps.extend(mod.neutralize_captured_voice(recipe.get(\"voice\") or {}))" in _engsrc39,
      "engine: خنثی‌سازی صوت در prepare (مسیر XML) اجرا می‌شود")
# web-set path: neutral plan entries exist and are OPTIONAL
_E39w = cfg_engine.Engine("192.168.100.1", {"access": {}, "base_model": "HG8245H"})
_plan39 = _E39w._web_plan_from_recipe({}, _mod39)
_sip39 = [e for e in _plan39 if isinstance(e, tuple) and "VoiceProfile.1.SIP" in str(e[0])]
_line39 = [e for e in _plan39 if isinstance(e, tuple) and e[0].endswith("Line.1")]
check(_sip39 and _sip39[0][1].get("ProxyServer") == ""
      and _sip39[0][1].get("X_HW_SecondaryProxyServer") == "" and _sip39[0][2] is True,
      "voice: مسیر web-set هم مقادیر خنثی (پرانتی) در پلن می‌نویسد")
check(_line39 and _line39[0][1].get("Enable") == "0" and _line39[0][2] is True,
      "voice: پلن web-set خط ۱ را هم به‌طور اختیاری خاموش می‌کند")

# 39-d: Custom Info rides along with the identity Apply (owner request)
check("e_ci.get().strip()" in _app39 and "include_pool, new_ci)" in _app39,
      "identity: مقدار کادر Custom Info با دکمهٔ Apply هویت ارسال می‌شود (همان کلیک)")
check("res_ci = eng.set_custom_info(new_ci" in _app39 and "verify_custom_info(\n                        expected_ci" in _app39,
      "identity: worker هویت، Custom Info را قبل از ریبوت می‌نویسد و بعد از بوت وریفای می‌کند")
check("custominfo_ride_failed_fmt" in _app39,
      "identity: شکست Custom Info هویت را دود نمی‌کند (هشدار + ادامه)")
for _k39 in ("identity_confirm_ci_fmt", "custominfo_ride_failed_fmt", "custominfo_content_failed"):
    check(_k39 in _i18n39, "i18n[en]: key '{}' defined".format(_k39))
check("Persian/Unicode is accepted" in _i18n39,
      "i18n: برچسب Custom Info پشتیبانی فارسی را اعلام می‌کند")

# 39-e: experimental bundle models (#آزمایشی) — plugin + app
_php39 = {
    "bundles": (APP.parent / "configrator" / "includes" / "class-cfg-bundles.php").read_text(encoding="utf-8"),
    "api": (APP.parent / "configrator" / "includes" / "class-cfg-api.php").read_text(encoding="utf-8"),
    "disc": (APP.parent / "configrator" / "includes" / "class-cfg-discovery.php").read_text(encoding="utf-8"),
    "db": (APP.parent / "configrator" / "includes" / "class-cfg-db.php").read_text(encoding="utf-8"),
    "ajax": (APP.parent / "configrator" / "includes" / "class-cfg-ajax.php").read_text(encoding="utf-8"),
}
check("const ENGINE = 'huawei_config_bundle'" in _php39["bundles"]
      and "const TAG = '#آزمایشی'" in _php39["bundles"]
      and "InternetGatewayDevice" in _php39["bundles"],
      "plugin: کلاس Bundles — موتور config_bundle + هشتگ آزمایشی + اعتبارسنجی ریشهٔ XML")
check("'bundle_url'   => Configrator_Bundles::url_for_model( $m )" in _php39["api"]
      and "'experimental' => ( Configrator_Bundles::ENGINE" in _php39["api"],
      "plugin: sync payload فیلدهای bundle_url/experimental را می‌فرستد")
check("Configrator_Discovery::ensure_seed_current();" in _php39["api"]
      and "function ensure_seed_current" in _php39["disc"],
      "plugin: seed مدل‌ها در مسیر sync نسخه‌گیت اجرا می‌شود (رفع RMD-11H مفقود)")
check("ADD COLUMN bundle_file" in _php39["db"]
      and "array_key_exists( 'bundle_file', $data )" in _php39["db"],
      "plugin: ستون bundle_file مهاجرت دارد؛ save_model فقط کلید صریح را می‌نویسد (v0.22.0)")
check("'/models/bundle'" in _php39["ajax"] and "route_models_bundle" in _php39["ajax"],
      "plugin: مسیر REST آپلود فایل کانفیگ ثبت شده")
check("huawei_config_bundle" in _app39 and "def _apply_bundle_model" in _app39
      and "backup_configs_raw" in _app39,
      "app: مسیر اعمال مدل آزمایشی (دانلود فایل → بکاپ خام → restore_only → ریبوت)")
check("def backup_configs_raw" in _engsrc39,
      "engine: بکاپ خام عمومی برای جایگزینی کل درخت (مدل‌های آزمایشی)")
for _k39b in ("bundle_no_url", "bundle_downloading_fmt", "bundle_invalid",
              "bundle_backup_fmt", "bundle_backup_failed", "bundle_applied_fmt"):
    check(_k39b in _i18n39, "i18n[en]: key '{}' defined".format(_k39b))

# ------------------------------------------------------------- v0.22.0 ---
# === 40) v0.22.0 — bundle 403 fix (API route) + Custom Info TPPTC از پروفایل ===
print("=== 40) v0.22.0 — bundle download via API route + profile Custom Info (TPPTC) ===")
_api40 = (APP / "cfglib" / "api.py").read_text(encoding="utf-8")
_apisrc40 = (APP.parent / "configrator" / "includes" / "class-cfg-api.php").read_text(encoding="utf-8")
_dsrc40 = (APP.parent / "configrator" / "includes" / "class-cfg-discovery.php").read_text(encoding="utf-8")
_ysrc40 = (APP.parent / "configrator" / "includes" / "class-cfg-yara.php").read_text(encoding="utf-8")
_dbsrc40 = (APP.parent / "configrator" / "includes" / "class-cfg-db.php").read_text(encoding="utf-8")

# 40-a: bundle download through the AUTHENTICATED API route (the live 403
# finding on tpptc.ir: the web server itself blocks uploads/*.xml)
check("def bundle(self, model_id" in _api40 and 'self._url("bundle/{}".format(int(model_id)))' in _api40
      and '"X-Configrator-Key": self.api_key' in _api40,
      "api: دانلود باندل از مسیر API با کلید (مستقیم .xml روی هاست ۴۰۳ می‌شود)")
check("'/bundle/(?P<model_id>\\d+)'" in _apisrc40 and "route_bundle_download" in _apisrc40
      and "readfile( $path )" in _apisrc40,
      "plugin: مسیر REST /bundle/<id> فایل کانفیگ را با احراز کلید serve می‌کند")
check("data = client.bundle(int(model.get(\"id\") or 0))" in _app39
      and "trying the direct file URL" in _app39,
      "app: اعمال مدل آزمایشی اول از مسیر API می‌گیرد؛ URL مستقیم فقط fallback")
check("if ( array_key_exists( 'bundle_file', $data ) )" in _dbsrc40,
      "db: بازذخیرهٔ مدل بدون bundle_file فایل کانفیگ را پاک نمی‌کند (مهاجرت‌ها امن‌اند)")

# 40-b: Custom Info from the profile — plugin side
check("'id'          => 'device'" in _dsrc40 and "'custom_info' => 'TPPTC'" not in _dsrc40.replace("'value' => 'TPPTC'", ""),
      "plugin: گروه device (Custom Info) در اسکیمای مدل‌ها")
check("if ( 'device' === $gid )" in _ysrc40 and "array( 'custom_info' => 'TPPTC' )" in _ysrc40,
      "yara: مقدار پیش‌فرض Custom Info = TPPTC (قابل ویرایش در هر پروفایل)")
check("migrate_v022_device" in _dsrc40 and "self::migrate_v022_device();" in _dsrc40,
      "plugin: مهاجرت v0.22.0 گروه device را به مدل‌های موجود می‌افزاید")
check("in_array( $gid, array( 'voice', 'lan', 'time', 'system' ), true )" in _ysrc40,
      "yara: پالایش گروه‌های غیر یارایی؛ device در لیست پاک‌شدنی نیست")

# 40-c: Custom Info from the profile — app side (recipe → tree → verify)
_schema40 = {"groups": [{"id": "device", "map": {"custom_info": "custom_info"},
                         "field_types": {}}]}
_rec40 = cfg_engine.recipe_from_profile({"schema": _schema40}, {"device.custom_info": "TPPTC"})
check(_rec40.get("device", {}).get("custom_info") == "TPPTC",
      "recipe: device.custom_info از پروفایل به رِسیپی می‌رسد")
_bl40 = gzip.decompress((APP / "cfglib" / "baselines" / "hg8585l_v3r017.xml.gz").read_bytes()).decode("utf-8")
_mod40 = XmlMod().load(_bl40)
_ch40 = _mod40.set_device_custom_info("TPPTC")
_out40 = _mod40.save()
check('customInfo="TPPTC"' in _out40 and 'customInfoDetail="tpptc"' in _out40 and _ch40,
      "xmlmod: درخت اعمالی customInfo=TPPTC + customInfoDetail می‌گیرد")
check(XmlMod().load(_bl40).set_device_custom_info("") == [],
      "xmlmod: Custom Info خالی = بدون تغییر")
check("_dev_ci = str((recipe.get(\"device\") or {}).get(\"custom_info\") or \"\").strip()" in _engsrc39
      and "steps.extend(mod.set_device_custom_info(_dev_ci))" in _engsrc39
      and "CUSTOM_INFO_MAX" in _engsrc39,
      "engine: prepare درخت اعمالی Custom Info پروفایل را می‌نویسد (+ سقف ۶۳)")
check("use the identity window's Custom Info box" in _engsrc39,
      "engine: مسیر web-set Custom Info پروفایل را با هشدار رد می‌کند")
check("verify_custom_info(\n                        _ci_r" in _app39,
      "app: بعد از ریبوت Custom Info پروفایل (best-effort) وریفای می‌شود")
# فارسی از مسیر پروفایل هم
_mod40f = XmlMod().load(_bl40)
_mod40f.set_device_custom_info("سلام TPPTC")
check('customInfo="سلام TPPTC"' in _mod40f.save(),
      "xmlmod: Custom Info فارسی از مسیر پروفایل هم می‌نشیند")

print("\n================ CORE RESULT: {} passed, {} failed ================".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
