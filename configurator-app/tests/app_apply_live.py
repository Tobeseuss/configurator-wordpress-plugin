#!/usr/bin/env python3
"""FINAL live test: apply a profile to the REAL modem via the Python app's own engine (cfglib).

Usage:  python tests/app_apply_live.py [host] [wait_seconds]
The script optionally waits for the modem's telnet to come up (after a power cycle),
then runs: detect -> prepare -> (local backup bundle) -> flash/reboot -> poll -> verify.
"""
import socket
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from cfglib.engine import Engine, recipe_from_profile  # noqa: E402
from cfglib.storage import Storage  # noqa: E402

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.100.1"
WAIT = int(sys.argv[2]) if len(sys.argv) > 2 else 0

MODEL = {
    "id": 1, "slug": "hg8120c", "brand": "Zoltrix", "base_model": "HG8120C",
    "display_name": "Zoltrix HG8120C", "wifi": 0, "engine": "huawei_igd_xml",
    "sw_hint": "V3R018C10S100",
    "config": {"main": "/mnt/jffs2/hw_ctree.xml", "backup": "/mnt/jffs2/hw_ctree_bak.xml"},
    "access": {"telnet_user": "root", "telnet_pass": "admin", "su_pass": "", "tftp_port": 1069},
    # same schema the plugin seeds for this model (subset needed for the recipe)
    "schema": {"groups": [
        {"id": "tr069",
         "map": {"enable": "acs_enable", "url": "acs_url", "user": "acs_user", "pass": "acs_pass",
                 "cr_user": "cr_user", "cr_pass": "cr_pass", "interval": "inform_interval"},
         "field_types": {"enable": "bool"},
         "fields": [{"id": "enable", "type": "bool"}, {"id": "url"}, {"id": "user"}, {"id": "pass"},
                    {"id": "cr_user"}, {"id": "cr_pass"}, {"id": "interval"}]},
        {"id": "wan_internet", "service": "INTERNET",
         "fields": [{"id": "enable", "type": "bool"}, {"id": "type"}, {"id": "vlan"}, {"id": "pri"},
                    {"id": "bind"}, {"id": "ppp_user"}, {"id": "ppp_pass"}, {"id": "nat", "type": "bool"}]},
        {"id": "wan_voip", "service": "VOIP",
         "fields": [{"id": "enable", "type": "bool"}, {"id": "type"}, {"id": "vlan"}, {"id": "pri"},
                    {"id": "bind"}, {"id": "addressing"}, {"id": "nat", "type": "bool"}]},
        {"id": "wifi", "map": {"apply": "wifi_apply", "ssid_prefix": "wifi_ssid_prefix",
                               "pass_len": "wifi_pass_len"},
         "field_types": {"apply": "bool", "pass_len": "number"},
         "fields": [{"id": "apply", "type": "bool"}, {"id": "ssid_prefix"}, {"id": "pass_len"}]},
    ]},
}

# «پروفایل یارا پیش‌فرض» — CWMP خاموش (درس حادثه ACS) تا بازپیکربندی از راه دور رخ ندهد
PROFILE_DATA = {
    "tr069.enable": "0", "tr069.url": "http://yaraacs.tci.ir:7547", "tr069.user": "yaraacs",
    "tr069.interval": "30",
    "wan_internet.enable": "1", "wan_internet.type": "ppp", "wan_internet.vlan": "800",
    "wan_internet.pri": "0", "wan_internet.bind": "LAN1,LAN2", "wan_internet.nat": "1",
    "wan_voip.enable": "1", "wan_voip.type": "ip", "wan_voip.vlan": "700", "wan_voip.pri": "5",
    "wan_voip.addressing": "DHCP", "wan_voip.nat": "0",
    "wifi.apply": "0",
}

PASSED = 0
FAILED = 0


def check(cond, label):
    global PASSED, FAILED
    print("  [{}] {}".format("PASS" if cond else "FAIL", label), flush=True)
    if cond:
        PASSED += 1
    else:
        FAILED += 1


def telnet_alive():
    try:
        s = socket.create_connection((HOST, 23), timeout=4)
        s.settimeout(4)
        data = b""
        try:
            for _ in range(3):
                d = s.recv(4096)
                if not d:
                    break
                data += d
        except socket.timeout:
            pass
        s.close()
        return b"Login" in data or b"WAP" in data
    except OSError:
        return False


def log(msg):
    print("  {}".format(msg), flush=True)


def main():
    if WAIT:
        print("[i] waiting up to {}s for modem telnet...".format(WAIT), flush=True)
        deadline = time.time() + WAIT
        while time.time() < deadline:
            if telnet_alive():
                break
            time.sleep(5)
    if not telnet_alive():
        print("[!] modem telnet is not responding (still wedged?) — power-cycle the modem first")
        return 2

    storage = Storage()  # real local storage (~/.configurator) — same as the GUI app
    recipe = recipe_from_profile(MODEL, PROFILE_DATA)
    recipe["fw_backup_enable"] = False

    engine = Engine(HOST, MODEL, log_cb=log)

    print("=== 1) detect ===", flush=True)
    info = engine.detect()
    check(info["model"] == "HG8120C", "مدل: {} | hw: {} | sw: {}".format(info["model"], info["hw"], info["sw"]))

    print("=== 2) prepare (pull + backup + edit + stage) ===", flush=True)
    t0 = time.time()
    result = engine.prepare(recipe, _local_ip(), str(storage.base / "tmp"))
    print("  prepare duration: {:.1f}s".format(time.time() - t0), flush=True)
    for s in result["steps"]:
        print("  step: {}".format(s), flush=True)
    check(len(result["pre_wans"]) >= 2, "WANها قبل از فلش: {}".format(
        [(w["service"], w["vlan"]) for w in result["pre_wans"]]))

    bundle = storage.save_backup_bundle(
        HOST, info["model"], result["config_xml"],
        open(result["config_gz_path"], "rb").read(),
        boardinfo=open(result["boardinfo_path"], "rb").read() if result.get("boardinfo_path") else None,
        deviceinfo=result.get("deviceinfo", ""),
    )
    check(bundle.is_file() and bundle.stat().st_size > 1000, "باندل بکاپ محلی: {}".format(bundle.name))

    print("=== 3) flash (reboot) ===", flush=True)
    check(engine.flash(), "فرمان ریبوت ارسال شد")

    print("=== 4) wait for modem ===", flush=True)
    back = False
    for i in range(10, 250, 8):
        time.sleep(8)
        if telnet_alive():
            back = True
            print("  modem up after ~{}s".format(i), flush=True)
            break
        print("  ...waiting ({}s)".format(i), flush=True)
    check(back, "مودم بالا آمد")
    time.sleep(15)

    print("=== 5) verify ===", flush=True)
    ver = engine.verify(_local_ip(), str(storage.base / "tmp"), recipe)
    tr = ver.get("tr069", {})
    print("  TR-069: {}".format(tr), flush=True)
    for w in ver.get("wans", []):
        print("  WAN inst={} type={} svc={} vlan={}".format(w["instance"], w["type"], w["service"], w["vlan"]), flush=True)
    check(ver.get("ok") is True, "verify ok")
    check(tr.get("URL") == "http://yaraacs.tci.ir:7547", "ACS URL تأیید شد")
    check(tr.get("EnableCWMP") == "0", "CWMP خاموش ماند (طبق پروفایل)")
    svc = [(w["service"], w["vlan"]) for w in ver.get("wans", [])]
    check(("INTERNET", "800") in svc and ("VOIP", "700") in svc, "هر دو WAN درست")

    print("\n================ FINAL LIVE RESULT: {} passed, {} failed ================".format(PASSED, FAILED))
    return 1 if FAILED else 0


def _local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    sys.exit(main())
