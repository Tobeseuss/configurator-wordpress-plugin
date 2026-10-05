#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Remote self-update of the user's cfg-agent 0.7.3 → 0.7.4 (pagination fix)."""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cfgctl  # noqa: E402
from field_ops_074 import post_job  # noqa: E402

OLD = r"C:\Users\Admin\Desktop\configurator-agent-v0.7.3"
NEW = r"C:\Users\Admin\Desktop\configurator-agent-v0.7.4"
WORK = OLD + r"\work"
ASSET_ID = "613706504"  # configurator-agent-v0.7.4.zip (with pagination fix)

PS_PREP = r"""
$ErrorActionPreference = 'Stop'
$old = '__OLD__'
$new = '__NEW__'
$tok = (Get-Content (Join-Path $old 'agent.json') -Raw | ConvertFrom-Json).github.token
$hdr = @{ Authorization = 'Bearer ' + $tok; Accept = 'application/octet-stream'; 'User-Agent' = 'cfg-agent-update' }
Invoke-WebRequest -Uri 'https://api.github.com/repos/Tobeseuss/configurator-wordpress-plugin/releases/assets/__ASSET__' -Headers $hdr -OutFile (Join-Path $env:TEMP 'agent-074.zip')
if (Test-Path $new) { Remove-Item $new -Recurse -Force }
Expand-Archive -Path (Join-Path $env:TEMP 'agent-074.zip') -DestinationPath $new -Force
foreach ($f in @('agent.json','agent_state.json','agent_runtime.json')) {{
  $src = Join-Path $old $f
  if (Test-Path $src) { Copy-Item $src (Join-Path $new $f) -Force }
}}
$kb = [int]((Get-Item (Join-Path $env:TEMP 'agent-074.zip')).Length / 1KB)
Write-Output ('UPDATE-PREPARED zip_kb=' + $kb)
""".replace("__OLD__", OLD).replace("__NEW__", NEW).replace("__ASSET__", ASSET_ID)

PS_RESTART = r"""
$ErrorActionPreference = 'Stop'
$new = '__NEW__'
$rt = Get-Content (Join-Path $new 'agent_runtime.json') -Raw | ConvertFrom-Json
$pid0 = $rt.pid
$code = 'Start-Sleep 12; Stop-Process -Id $pid0 -Force -ErrorAction SilentlyContinue; Start-Sleep 2; Start-Process python -ArgumentList "cfg_agent.py" -WorkingDirectory $new -WindowStyle Minimized; Add-Content -Path (Join-Path $new "update074.log") -Value ("restarted at " + (Get-Date) + " old_pid=" + $pid0)'
Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-Command', $code -WindowStyle Hidden
Write-Output ('RESTART-SCHEDULED old_pid=' + $pid0)
""".replace("__NEW__", NEW)


def main():
    iss = cfgctl.issue_number()
    res = post_job(iss, "file.write", {"path": WORK + r"\upd074_prep.ps1", "text": PS_PREP}, "upd074-prep-write")
    if not res or not res.get("ok"):
        sys.exit("write prep failed: {}".format(res and res.get("error")))
    res = post_job(iss, "shell.run",
                   {"cmd": "powershell -NoProfile -ExecutionPolicy Bypass -File {}\\upd074_prep.ps1".format(WORK),
                    "timeout": 180}, "upd074-prep-run", timeout=200)
    print("prep:", json.dumps((res or {}).get("data"), ensure_ascii=False)[:400])
    if not res or not res.get("ok"):
        sys.exit("prep failed: {}".format(res and res.get("error")))
    res = post_job(iss, "file.write", {"path": WORK + r"\upd074_restart.ps1", "text": PS_RESTART}, "upd074-restart-write")
    if not res or not res.get("ok"):
        sys.exit("write restart failed: {}".format(res and res.get("error")))
    # schedules a detached 12s-delayed kill+start; result posts before the kill lands
    res = post_job(iss, "shell.run",
                   {"cmd": "powershell -NoProfile -ExecutionPolicy Bypass -File {}\\upd074_restart.ps1".format(WORK),
                    "timeout": 60}, "upd074-restart-run", timeout=90)
    print("restart:", json.dumps((res or {}).get("data"), ensure_ascii=False)[:400])
    if not res or not res.get("ok"):
        sys.exit("restart scheduling failed")


if __name__ == "__main__":
    main()
