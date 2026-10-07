"""Probe the real modem via the live bridge: bootstate + mtd layout (fw research)."""
import json, sys, time
sys.path.insert(0, "scripts"); sys.path.insert(0, "configurator-app")
from cfgctl import BridgeClient

c = BridgeClient("https://tpptc.ir/wp-json/configrator-api/v1#cfgk_de847c72e4758655e47c960afcca60f09e538dec")
out = c.enqueue("telnet.run", {"commands": ["cat /proc/mtd", "display swm bootstate"], "su": True, "enter_shell": True}, timeout=120)
jid = out.get("id")
print("job #", jid)
for _ in range(30):
    time.sleep(4)
    j = c.job(jid)
    if j.get("status") in ("done", "failed"):
        print(json.dumps(j, ensure_ascii=False, indent=1)[:4000])
        break
    print("  ...", j.get("status"))
