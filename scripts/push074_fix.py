#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recover push074: append the REST of configurator.py (after the 11113 bytes
already written) in spam-safe ~6.5KB chunks, then verify integrity."""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cfgctl  # noqa: E402
from field_ops_074 import chunks_of, post_job  # noqa: E402

APP = r"C:\Users\Admin\Desktop\configurator-app"
LOCAL = "/home/z/my-project/configurator-wordpress-plugin/configurator-app/configurator.py"
WRITTEN = 11113  # push074-04c0 succeeded with this exact size (no append)
SAFE = 6500


def main():
    text = open(LOCAL, encoding="utf-8").read()
    written_text = text.encode("utf-8")[:WRITTEN].decode("utf-8", "ignore")
    rest = text[len(written_text):]
    print("rest to append: {} chars".format(len(rest)))
    iss = cfgctl.issue_number()
    parts = chunks_of(rest, SAFE)
    for ci, chunk in enumerate(parts):
        jid = "push074-04d{}".format(ci)
        res = post_job(iss, "file.write", {"path": APP + r"\configurator.py", "text": chunk, "append": True}, jid)
        if res is None:
            sys.exit("no result for {} — spam filter again? retry smaller".format(jid))
        if not res.get("ok"):
            sys.exit("FAILED {}: {}".format(jid, res.get("error")))
        print("ok {} total_size={}".format(jid, (res.get("data") or {}).get("size")))
        time.sleep(1)
    verify_code = (
        "import sys, py_compile\n"
        "APP = r'%s'\n"
        "sys.path.insert(0, APP)\n"
        "import cfglib, cfglib.engine, cfglib.i18n\n"
        "print('version', cfglib.__version__)\n"
        "print('wait_for_reboot', hasattr(cfglib.engine.Engine, 'wait_for_reboot'))\n"
        "print('firewall', hasattr(cfglib.engine.Engine, 'ensure_firewall_rule'))\n"
        "from cfglib.i18n import _STRINGS\n"
        "print('i18n', 'preparing' in _STRINGS['fa'], 'waiting_reboot_fmt' in _STRINGS['en'])\n"
        "for f in ('configurator.py', r'cfglib\\engine.py', r'cfglib\\i18n.py'):\n"
        "    py_compile.compile(APP + '\\\\' + f, doraise=True)\n"
        "print('PUSH-VERIFY OK')\n" % APP
    )
    res = post_job(iss, "py.exec", {"code": verify_code, "cwd": APP}, "push074-verify2", timeout=90)
    if res is None:
        sys.exit("no result for verify")
    print(json.dumps((res.get("data") or {}), ensure_ascii=False, indent=2)[:3000])
    out = ((res.get("data") or {}).get("stdout") or "")
    if not res.get("ok") or "PUSH-VERIFY OK" not in out:
        sys.exit("verify FAILED: " + str(res.get("error")) + out)
    print("=== PUSH v0.7.4 VERIFIED ON USER PC ===")


if __name__ == "__main__":
    main()
