# Configrator v0.8.3 — English-only UI for the desktop app + agent

**Date:** 2026-10-07 · **Scope:** desktop app 0.8.3 + agent 0.8.3 + plugin 0.8.3 (version bump only)

## User request

«تمام تغییرات را در برنامه ایجنت و configrator بده و ترجیحا زبان برنامه‌ها را کلا انگلیسی کن که دیگر مشکلی نباشد و نسخه جدید را منتشر کن»
— apply all pending changes to the agent and configurator programs and make the programs **fully English** so there are no more problems, then release a new version.

Why this matters beyond readability: the field incident in chapter 16 of `projecthistory.md` showed a
Windows console with a separate stdout dies with raw `UnicodeEncodeError (cp1252)` when Persian text is
printed. With every program-owned string in English, that whole failure class disappears for the apps
themselves; the agent already reconfigures its stdout to UTF-8 as a second belt.

## What changed

### 1) Desktop app — English-only UI

- `cfglib/i18n.py` reduced to a **single English string table**; `I18n.lang = "en"`.
  The ⚙ menu item «زبان / Language» and the `toggle_lang` restart were removed — there is nothing to
  switch anymore. Window title, dialogs, buttons, apply-flow steps, license window, diagnostics report:
  all English.
- A regression guard was added to the test-suite: no character from the Arabic/Persian Unicode blocks
  (`U+0600–U+06FF`, `U+FB50–U+FEFF`) may appear in any UI string.

### 2) Desktop app — runtime messages now English

- `cfglib/api.py`: SSL-tolerance notes (`TLS_INSECURE_NOTE`, `HTTP_FALLBACK_NOTE`), connection-code
  errors («کد اتصال خالی است» → "Connection code is empty", …), the non-JSON error
  ("Server response was not JSON (HTTP …)"), the anti-bot challenge message, "Could not reach the
  site", the diagnose `http_fallback` detail and the backup-bundle errors.
- `cfglib/engine.py`: every log line / step / error of the provisioning flow — `friendly_tftp_error`
  (Windows firewall hint now in English), `resolve_wp_ip` announcements, `_load_tree_from_raw` format
  errors (native/unknown/gzip), all `prepare()` steps, restore steps.
- `cfglib/xmlmod.py`: WAN change notes ("WAN INTERNET: created (instance 3)").
- `cfglib/tftp.py` + `agentlib/tftp.py`: RFC1350 retransmit comments.

### 3) Desktop app — server-phrase translator (new)

The WordPress plugin itself still answers some REST errors with fixed Persian phrases (it is the
server side; the user's admin panel stays Persian). Since the app must be English end-to-end, `api.py`
now carries `_SERVER_MSG_MAP` — the 9 known plugin phrases (401 auth, backup validation, bridge auth,
job errors) are **translated to English before display** ("Invalid or inactive API key", …). Unknown
text passes through untouched, so nothing breaks when the plugin wording changes.

### 4) Agent — English everywhere

The agent's interactive UI was already English since v0.7.1; this release converts the remaining
Persian bits: the GitHub queue-issue title/body ("[cfg-agent] queue — dev bridge (do not delete)"),
the artifacts release text, and all remaining code comments (`ghqueue.py`, `jobs.py`, `tftp.py`).
The agent is now Persian-free end to end.

## Versions

| Component | Before | After |
|---|---|---|
| configrator (WordPress plugin) | 0.8.2 | 0.8.3 (bump only — admin panel stays bilingual) |
| configurator-app (desktop) | 0.8.2 | 0.8.3 (English-only) |
| configurator-agent | 0.8.2 | 0.8.3 (remaining strings English) |

## Tests

- `test_core.py`: **166/166** — including the new checks "app version is 0.8.3", "no Persian/Arabic
  characters in UI strings", the updated 401-translation regression ("Invalid or inactive API key"),
  the English firewall hint and the English non-JSON message.
- `test_agent.py`: **73/73** — version assertion updated to 0.8.3.
- `cfg_agent.py --selftest`: OK (handlers + antibot AES vector + vendored telnet/tftp).
- `php -l`: green on all plugin files.
- GUI smoke under Xvfb: title `Configurator — fiber modem provisioning · v0.8.3`, labels English.
