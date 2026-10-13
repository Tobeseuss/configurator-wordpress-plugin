---
name: modem-onboarding
description: >
  Complete operating skill for AI agents working on the Configrator project:
  how to remotely identify a fiber modem (GPON ONT) through the dev bridge,
  learn its structure/capabilities/access paths, apply configuration profiles
  to it safely, and onboard the model into all three components (WordPress
  plugin, desktop configurator app, agent) with full test and release
  discipline. Read this file BEFORE touching any modem or writing any driver
  code. Written for LLM agents (Super Z / Claude / GPT / …) — every rule in
  here is field-proven on real hardware, most of them the hard way.
version: 0.16.2
applies_to: Tobeseuss/configurator-wordpress-plugin
language: en (+ فارسی docs elsewhere in the repo)
---

# SKILL: Fiber-Modem Identification, Configuration & Onboarding (Configrator)

> **به هوش مصنوعیِ خواننده:** این فایل تمام مهارتی است که برای شناسایی مودم‌ها،
> اعمال تنظیمات و اضافه‌کردن مدل‌های جدید به سیستم Configrator لازم داری.
> بعد از خواندن باید بتوانی **دقیقاً مثل اپراتور قبلی** عمل کنی — از پل به
> سیستم کاربر وصل شوی، مودم را کالبدشکافی کنی، کد بنویسی، تست کنی و منتشر کنی.
> قوانین بخش ۶ (Safety Laws) را هرگز نقض نکن؛ همهٔ آنها با خرابکاری یا تست
> زنده روی سخت‌افزار واقعی به دست آمده‌اند.

---

## 1) What this system is (30 seconds)

Three components, one repo:

| Component | Path | Role |
|---|---|---|
| **WordPress plugin** | `configrator/` | REST API (`wp-json/configrator-api/v1`), model registry, profiles, backups, dev-bridge job queue |
| **Desktop app** | `configurator-app/` | Tkinter GUI (`configurator.py`) + `cfglib/` engine: detect → prepare → apply → verify over telnet/TFTP/web |
| **Agent** | `configurator-agent/` | Runs on the user's Windows PC; polls the plugin's job queue; executes `telnet.run`, `py.exec`, `file.*`, `tftp.*`, … |

The AI operator (you) sits far away. You reach the user's PC and the attached
modem **only through the bridge**: `https://<site>/wp-json/configrator-api/v1#<bridge-key>`.
Bridge mechanics, transports and the full job handler list:
**`docs/AGENT-PLAYBOOK.md`** (read it for the plumbing; this file is the domain skill).

## 2) The bridge — how you act hands-on

> **v0.17.0 — ONE program, ONE key, per-machine identity (major change):**
> the agent is MERGED into the desktop app (`cfglib/bridgesvc.py` runs the
> same `agentlib` job engine as a daemon thread, keyed from the app's own
> `credentials.json` — no second program, no second key). Every system has a
> stable random **machine ID** (`M-XXXXXXXXXX`, `~/.configurator/machine_id.json`,
> shown in the app title bar / ⚙ menu / session-log header). With one key on
> several PCs: read `GET /agent/bridge → machines[]` (or the plugin panel's
> "Connected systems" table) and **target jobs** with
> `POST /agent/jobs {"type": "...", "params": {...}, "target": "M-XXXX…"}`
> — a targeted job is delivered ONLY to that machine (server-side claim
> filter + the client skips jobs addressed to another ID). Untargeted jobs
> go to whichever agent polls first — always target when 2+ systems are online.
> Deploy rule of thumb: verify `bridge_status().agent` is the machine you
> mean, keep writes host-guarded (`py.exec` first line asserting
> `platform.node()`), and prove with the app manifest integrity check.

```python
# scripts/cfgctl.py (repo) has BridgeClient — copy this pattern:
import sys; sys.path.insert(0, "<repo>/scripts")
from cfgctl import BridgeClient
cli = BridgeClient("https://tpptc.ir/wp-json/configrator-api/v1#cfgb_...")
print(cli.bridge_status())                       # agent alive? plugin version?
out = cli.enqueue("py.exec", {"code": code, "cwd": r"C:\Users\Admin\Desktop\configurator-app"}, 240)
# then poll cli.job(out["id"]) until status in ("done","failed")
```

Rules of the loop:

- **One probe = one job.** Write probe scripts as *self-contained* Python that
  prints `PROBE-RESULT {json}` as the LAST line; save them under `scripts/`
  with a version tag (`probe_0162_stage1.py`); keep the runner separate
  (`run_probe_0162_stage1.py`) so failed runs are edited, not rewritten.
- **py.exec is your main door.** It runs with the agent's interpreter; add
  `sys.path.insert(0, APP)` (APP = `C:\Users\Admin\Desktop\configurator-app`)
  and you can drive the real engine: `from cfglib import engine as E;
  eng = E.Engine("192.168.100.1", {"base_model": "", "access": {}})`.
- **telnet.run** for raw CLI probing (params: `commands[]`, `su`, `enter_shell`,
  `user/pass/su_pass`); **http.get/http.request** for the modem web; **tftp.recv/send**
  (port param — this family often needs **69**, admin-required on Windows).
- File push to the PC: `file.write` with `allow_outside_paths: True`; big
  binaries → base64 chunks. Pull: read → base64 back inside the job result.

## 3) The modem family you are working with (field-proven table)

All five supported models are Huawei Dopra/HULK2-platform GPON ONTs
(OUI `00259E`, EchoLife core) sold under different brands. Detect via telnet:
`display deviceInfo` / `display version` / `display sn` at the `WAP>` prompt.

| Model (driver) | FW baseline | WiFi | POTS | Shell | Config write path | Backup | Reboot |
|---|---|---|---|---|---|---|---|
| **HG8120C** (`hg8120c`) | V3R018C10S100 | ✗ | ✗ | full ash via `su`→`shell` | gzip tree over TFTP + shell cp | TFTP pull (may be native AES — use baseline) | `reboot` script; ladder v0.12 |
| **NZT-8120C** (`nzt8120c`) | V3R017C10S120 | ✗ | ✓ | full ash | same gzip family path | TFTP | ladder (reboot is a script that needs `/mnt/jffs2` mounted) |
| **ZG1200-E1** (`zg1200e1`) | V3R017C10S125 | ✗ | ✓ ×2 | full ash | gzip family path; dual-line baseline | TFTP | ladder v0.12 (`reset` at SU_WAP> is the OEM way) |
| **HG8585L** (`hg8585l`) | V3R017C10S120 | ✗ | ✓ | full ash | gzip family path | TFTP | ladder |
| **HG8245H** (`hg8245h`) | V3R016C10S138 | ✓ 2.4GHz only (ath0) | ✓ ×2 | **WHITELIST** (ls/ifconfig/ps/netstat/iwconfig/reboot/dmesg only — no cat/tftp/cp!) | **web `set.cgi` object-by-object ONLY** (`cfglib/webcfg.py`) — file upload is FORBIDDEN | `backup cfg by tftp svrip <ip> remotefile <f>` on **UDP port 69 only** | web-set path does NOT reboot (warm reboot kills the web layer) |

Prompt ladders: `WAP>` → `su` → `SU_WAP>` → `shell` → `WAP(Dopra Linux) #`.
`su` password: **V3R017+** accepts an empty/direct password; **V3R016 (HG8245H)**
uses a challenge-response — `Challenge:XXXXXXXX` → answer via `_huawei_su_response()`
(`cfglib/telnet.py`, algorithm `adiaz_32`; verified live: challenge `15JB51EI`
→ `*n(I;9>e`). The agent's `agentlib/telnet.py` has the same handler.

Web credentials on Yara-provisioned units: `telecomadmin` / `admintelecom`.
Web login (V3R016): GET `/` → `cnt = GetRandCnt()` → cookie
`tid=md5(cnt)+md5(user+cnt)+md5(md5(pass)+cnt)+":Language:english:id=-1"` →
GET `/login.cgi` → session cookie arrives as `Cookie=sid=...` (the cookie NAME
is literally "Cookie" — accept both shapes; `webcfg.login` does).

## 4) Standard onboarding workflow for a NEW model (the exact playbook)

Work strictly through the bridge; never ask the user for screenshots unless the
GUI itself is the subject. Every stage below has a real example in
`research/*-RESEARCH.md` and the probe-script pattern (`probe_0150_stage*.py`).

1. **Bridge health**: `cli.bridge_status()` — plugin + agent versions live.
2. **Identity probe** (telnet): `display deviceInfo`, `display version`,
   `display sn`, banner text, OUI. Note hardware version + firmware — they
   pick the baseline filename (`<model>_<fw-prefix>.xml.gz`).
3. **Access ladder**: login → `su` (handle challenge-response) → `shell`.
   Test whether the shell is full ash or a **whitelist** (try `ls`, then
   `cat` — a whitelisted shell refuses unknown commands outright).
4. **Capability enumeration**:
   - WiFi: `iwconfig` in shell, or web `wlan.asp`; count radios/bands.
   - POTS: `vspa display mg info` → count `Port Number :` lines (= physical
     phone ports; HG8245H has 2, ZG1200-E1 has 2, others 1/0).
   - Config files: try the family pull (`tftp -g` via shell) or
     `backup cfg by tftp` (whitelisted shells). Check magic bytes: gzip
     (`\x1f\x8b`) vs native (`\x01\x00\x00\x00` + AES → DBEncrypt).
   - Web layer: GET `/`, `html/network/wan.asp`, `asp/getMenuArray.asp`;
     if alive, extract the JS param trees (`stWan(...)`, `stCWMP(...)`) —
     they are the authoritative set.cgi field names AND a verify source.
   - Optic: `display optic` (`LinkStatus: ok/nok`) — nok means no OLT/ACS
     reprovisioning is possible; verify must rely on the tree/CLI instead.
5. **Write-path decision tree** (this is the architectural fork):
   - Full shell + gzip-capable config → **family tree path** (baseline +
     XmlMod + TFTP push + reboot ladder). Default for V3R017+.
   - Whitelisted shell (V3R016) → **web set.cgi path** (`_prepare_web_set` /
     `_apply_web_plan` + `cfglib/webcfg.py`). NEVER choose whole-file upload
     here (see §6-L1).
6. **Baseline build**: pull the device's own tree (or the closest family
   baseline), inject the device's real WLAN/voice blocks (sanity:
   `xmlcfgerrorcode=0`), save as `cfglib/baselines/<model>_<fw>.xml.gz`
   (see `scripts/build_*_baseline.py` for three worked examples).
7. **App integration**: register in `Engine.BASELINES` (`cfglib/engine.py`),
   add the model to the web-set detector `_is_web_set_model` if applicable,
   extend `_web_plan_from_recipe` for model-specific objects (e.g. binding),
   bump `cfglib/__init__.py.__version__`.
8. **Plugin integration** (`configrator/`): driver class
   `Configrator_Driver_<Model>` (subclass the family driver), Factory routing
   (both `HG8245` and `HG8245H` style keys), `upsert_<model>_model()` seed +
   idempotent migration for existing installs + Yara profile for the model,
   telnet book `telnet-books/<model>.html`, `require` the driver, bump
   `CONFIGRATOR_VERSION` in `configrator.php`.
9. **Testing matrix** (ALL green before any deploy):
   `python3 tests/test_core.py` (add a numbered section with checks),
   agent tests, PHP e2e for the model (`tests/e2e_*.php` via WP-CLI
   `-d memory_limit=1024M` on the sandbox dev server
   `bash scripts/dev-server.sh start`), GUI smoke under Xvfb, older-model
   regression suites, `php -l`.
10. **Deploy through the bridge**: push changed files to the PC app
    (`file.write`), `py_compile` them remotely, verify version import. Then
    **field proof** on the real modem: detect → prepare → apply → verify →
    (reboot only if the path requires it) → write `e2e-<ver>-result.json`
    with `ok:true`.
11. **Release**: git commit/push, build the three zips, GitHub Release
    (PAT in `/home/z/my-project/.secrets/github_pat.txt`), release notes file,
    README "جدید در …" entry, `project.md`/`projecthistory.md` chapter, and a
    worklog entry (see §7). Tell the user exactly which physical/manual steps
    remain for them (install plugin zip, restart app, etc.).

## 5) Applying profiles — semantics you must preserve

- Recipe groups: `tr069`-ish top keys (`acs_url`, `acs_user`, …), `wans[]`,
  `voice`, `lan`, `time`, `system`, `wifi_apply`. **Empty value = keep the
  modem's current setting.** A group that is entirely empty strings =
  *cleared in the profile* = **touch nothing** (v0.16.1; the Yara default
  profile must never configure the phone line).
- **Idempotency guard**: the app records every successfully-configured modem
  serial (persistent store + backfill from backup names) and the auto-apply
  watcher SKIPS already-configured serials (GUI message + log). Never remove
  this guard; `Re-arm` is the operator's explicit escape hatch.
- **The HG8245H WAN law (v0.16.4, live-calibrated — REPLICATE EXACTLY):**
  1. **Layer3 FIRST.** Until every LAN port is bound to Layer3 the firmware
     silently drops port bindings (the modem's own WAN page DISABLES the
     binding checkbox for L2 ports: `IsL3Mode(i)=="0"` in
     `html/common/wan_control.html`). Write it like the modem's own
     `html/network/layer3.asp` `ChangeLanState()`:
     `set.cgi?LAN1=<InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.1>&…LAN4=…&RequestFile=html/network/layer3.asp`
     with `LAN<i>.X_HW_L3Enable=1`. Verify via `html/common/lanmode_list.asp`
     (all flags must render `"1"`).
  2. **CREATE WANs through `addcfg.cgi`, never set.cgi.** set.cgi answers
     `0xf710e028` for every WANConnectionDevice path (it only EDITS existing
     objects — e028 is NOT an operator lock). The UI's OnAddApply posts:
     `addcfg.cgi?x=InternetGatewayDevice.WANDevice.1.WANConnectionDevice&y=x.WANPPPConnection|WANIPConnection&z=y.X_HW_LANBIND&RequestFile=html/network/confirm_wan_cfg_info.html`
     with `y.<attr>` fields (FillSysForm set) + `z.Lan1..4Enable`/`z.SSID1..4Enable`
     + `x.X_HW_Token`. The server assigns the instance. Reply `ErrCode 0x1`
     = WAN created but the binding half dropped (LANs were L2) — bind after
     the Layer3 write instead; `0xf7301050` = VLAN already taken → EDIT the
     existing WAN, never duplicate.
  3. **EDIT existing WANs with the OnEditApply format**: `set.cgi?y=<WAN
     domain>&z=<WAN domain>.X_HW_LANBIND&RequestFile=…confirm_wan_cfg_info.html`.
     Dedupe rule: match by **VLAN + PPP/IP kind**, never by the service
     string (the Yara profile's combined `TR069_VOIP_IPTV_INTERNET` and the
     modem's rendered `INTERNET` are the same physical connection).
  4. **THE WEB SERVICE-LIST LAW (v0.16.5, owner's field report)**: the web
     form carries ONE field (`X_HW_SERVICELIST`) whose value must be one of
     the modem's own select options — `TR069` / `INTERNET` / `TR069_INTERNET`
     / `VOIP` / `TR069_VOIP` / `VOIP_INTERNET` / `TR069_VOIP_INTERNET` /
     `IPTV` / `OTHER`. The canonical TR-069 spelling
     `TR069_VOIP_IPTV_INTERNET` (the real ACS provision — keep it in the
     profile and in the XML/TFTP path) is NOT a web option: the firmware
     silently DROPS it and registers plain `INTERNET`. Always normalize
     through `Engine.normalize_service_list()` before posting a web WAN —
     the Yara internet WAN must land as **`TR069_VOIP_INTERNET`** (the
     auto-name proves it: `1_TR069_VOIP_INTERNET_R_VID_800`, never
     `1_INTERNET_R_VID_800`). `NATEnabled` comes from the profile's `nat`
     flag (the Yara reference has NAT=1 on BOTH WANs — never post `nat_type`
     into that field). The authoritative verify compares the live WAN
     service list (both sides normalized) and FAILS on mismatch.
  5. **THE PPP CREDENTIALS LAW (v0.16.6, owner's field report)**: the
     canonical profile keys are **`ppp_user` / `ppp_pass`** (the Yara seed,
     the plugin editor, the batch sheets and the XML/TFTP path
     `xmlmod.py` have always carried them). The web WAN attrs MUST map
     them to `y.Username` / `y.Password` — PLAINTEXT, no hashing (the
     modem's own `wan_control.html` `FillUserForm`:
     `Form.addParameter('Username', Wan.UserName)`). Field proof: a WAN
     written without them renders in `wan_list.asp` as
     `arg[14]=""` + `arg[15]=d41d8cd98f00b204e9800998ecf8427e`
     (md5 of empty) + `LastConnectionError=ERROR_ISP_TIME_OUT`; after the
     fixed write `arg[14]="yaraacs@acs"` and
     `arg[15]=2f529fa26d53bd5a66541ff2a5686d91` = md5("yaraacs") — exact.
     WanPPP list layout (31 args, V3R016C10S138): `[4]`=
     LastConnectionError, `[5]`=Name, `[9]`=Mode, `[14]`=UserName,
     `[15]`=md5(Password), `[17]`=VLAN, `[20]`=ServiceList. The
     authoritative verify compares the LIVE arg[14] username against the
     recipe's `ppp_user` and FAILS on empty/mismatch — an uncredentialed
     WAN can never pass as success again.
  6. **The binding truth lives in `html/common/policyroute_list.asp`**
     (`SourcePhyPort` entries, e.g. `"wan1","","LAN1,LAN2,LAN3,LAN4,SSID1"`)
     — read it back to prove the binding landed. Verify everything
     (`wan_list.asp` + policyroute + lanmode + TR-069 page + CLI WiFi) and
     let `ok=false` FAIL the apply (v0.16.4 authoritative verify) — the
     field report 'app says success but nothing was applied' is forbidden
     to ever reproduce.
  7. **`0xf7301050` self-heal (v0.16.5)**: when addcfg answers "VLAN already
     taken" (stale dedupe snapshot, an ISP-provisioned WAN, a previous
     partial run), re-read the live WAN list, match VLAN + kind, and EDIT
     that WAN in place instead of failing the apply.
- set.cgi write semantics (V3R016): POST `set.cgi?x=<TR-069 path>&RequestFile=<page>`
  with urlencoded `x.<attr>=<value>` + `x.X_HW_Token=<onttoken>`. The write is
  validated against the RequestFile page's form: unknown attr →
  `ErrCode 0xf720003a`, empty form → `0xf7200003` (also the aliveness probe
  response), wrong-form object → `0x1`/`0xf710e028`. HTTP status stays 200 for
  all of these — **only a dead service answers 404**.
- Verify after web applies is CLI-based (`get wlan basic …`, `vspa display mg
  info`) plus web-page reads when the layer is alive. `Home DomainName` in
  vspa output is the CONFIGURED voice proxy (not `PriProxy IP`, which shows
  runtime registration and reads `255.255.255.255` with fiber down).
- **THE DEAD-WEB FIELD MODE (v0.16.8, owner's report «باز هم نشد» — 2026-10-13
  field data)**: when the V3R016 aliveness probe finds the write layer dead,
  `_prepare_web_set` raises the TYPED `WebLayerDownError` carrying a telnet
  AUDIT (`uptime_s` from `display deviceInfo`, serial, `get wlan basic
  laninst 1 wlaninst 1` SSID/Standard/Enable, vspa `Home DomainName`,
  `route get default`) — never a bare dead-end. The GUI prints the audit +
  the recovery ladder: rung 1 = power unplug **15 s (full discharge)** +
  auto-completion promise; rung 2 (ONLY when a FRESH boot — uptime < 900 s —
  is still dead on the second attempt of the same serial) = the physical
  RESET button 10 s (factory reset is a documented recovery for this exact
  state) + the same auto-completion promise. The GUI then polls
  `web_write_alive()` (one GET on a .asp page; 404 = the dead signature,
  anything else = alive) every 30 s and fires the normal auto-apply countdown
  the moment it revives — the operator's only action is the physical rung.
  Field law that shaped this: the owner DID reboot (UpTime 130 s at the
  failed apply) and the web was STILL dead — a short unplug leaves the unit
  quasi-warm; and the CLI of this build has NO `set wan`/`set tr069` (live
  `?` enumeration at both prompt levels), so WAN/TR-069 are unwritable while
  the web layer is down — only WiFi SSID/auth via `set wlan basic` (PSK has
  no CLI write path at all; do NOT half-configure WiFi).

## 6) Safety Laws (field-proven — violating any of these broke real hardware or cost days)

1. **V3R016 (HG8245H): file upload is FORBIDDEN.** `cfgfileupload.cgi` of any
   config file drops the whole web dynamic layer (everything 404s). Writes go
   through `set.cgi` object-by-object, period. The telnet book warns about it.
2. **V3R016: a WARM reboot kills the web layer** (every `.asp` + `set.cgi`
   answer HTTP 404) until a **COLD power-cycle** (unplug 10 s). Telnet/config
   survive. The web service is NOT a separate process (the Dopra-shell `ps`
   shows only bbsp/ssmp/amp/omci/vspa_sip/clid/… — nothing restartable), so
   no software revival exists. Therefore: (a) the web-set apply path NEVER
   reboots the modem;
   (b) the engine probes set.cgi aliveness EARLY (`webcfg.aliveness()` —
   empty-form POST, non-mutating) and fails with one actionable message
   (`WEB_LAYER_DOWN_MSG` in `cfglib/engine.py`) instead of a cryptic 404.
3. **TFTP on this family**: the modem's TFTP client only speaks to **UDP 69**
   (custom port → `RetCode=0xf7204042`). Binding 69 on Windows needs admin —
   surface the firewall/admin hint, don't crash.
4. **Native config format** (`\x01\x00\x00\x00` + AES, `DBEncrypt="1"`): not
   readable by us, fine as a raw restore point; when both files are native,
   continue on the bundled baseline. Key material exists at `/etc/wap/aes_string`
   (HG8585L) but the algorithm is unknown — never needed for writes.
5. **Reboot ladders**: shell `reboot` (may be swallowed when jffs2 is
   unmounted) → CLI `reset` at `SU_WAP>` → `busybox reboot -f`; confirm the
   port actually DROPS, escalate after timeout, never trust the command echo.
   On the web-set path: do not reboot at all (Law 2).
6. **Never re-apply to a configured modem** — the serial guard (§5) stays.
7. **Anti-bot / SSL**: hosts with `__test` slowAES challenges and broken TLS
   are handled by the shared ladder (`cfglib/antibot.py`, SSL promote/downgrade
   in every client). Reuse it; never hand-roll a new transport.
8. **Tolerant reads**: this httpd truncates chunked bodies (`IncompleteRead`)
   — `webcfg._tolerant_read` keeps partial data; keep using it.
9. **Test before you deploy, deploy before you announce.** No release without
   the full matrix of §4-step 9 AND a live bridge proof of §4-step 10.
10. **One English error per failure.** Every failure mode surfaces ONE
    actionable message (what happened + what to do), never a raw stack/status.

## 7) Housekeeping every session

- Read `/home/z/my-project/worklog.md` first; append your section at the end
  (Task ID, agent, work log, stage summary). The repo's `worklog.md` mirrors it.
- Version scheme: `0.X.0` = new model/feature, `0.X.1+` = fixes. Three zips
  per release: plugin / app / agent.
- The sandbox resets between sessions: restart the dev server
  (`bash scripts/dev-server.sh start`, port 8080) before WP-CLI/PHP tests.
- Secrets live in `/home/z/my-project/.secrets/` (GitHub PAT). API/bridge keys
  come from the conversation or the plugin panel — never hardcode new ones.

## 8) Quick pointers (where the knowledge lives)

- Per-model research: `research/HG8120C-RESEARCH.md`, `NZT-8120C-…`,
  `ZG1200-E1-…`, `HG8585L-…`, `HG8245H-RESEARCH.md` (§11 = set.cgi calibration).
- Engine: `configurator-app/cfglib/engine.py` (`_prepare_web_set`,
  `_web_plan_from_recipe`, `_apply_web_plan`, reboot ladder, baselines).
- Web client: `configurator-app/cfglib/webcfg.py` (login dance, token,
  aliveness, set_object, reboot).
- Tree editing: `configurator-app/cfglib/xmlmod.py` (WAN/voice/lan/time/system,
  `X_HW_ConnectionControl` binding semantics).
- Drivers/registry: `configrator/includes/class-drivers.php`,
  `class-factory.php`, `class-models.php` (upsert/migrations), `telnet-books/`.
- Tests: `configurator-app/tests/test_core.py` (numbered sections per version),
  `tests/e2e_*.php`, `configurator-agent/tests/`.
- Field-proof runners: `scripts/field_e2e_*_runner.py` (run on the PC via
  `py.exec`; write `e2e-<ver>-result.json` on the PC, fetch it back through
  the bridge as evidence).
