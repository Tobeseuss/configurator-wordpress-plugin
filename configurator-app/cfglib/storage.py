"""Local storage for the Configurator app: credentials, synced DB, backups."""
import hashlib
import json
import time
from pathlib import Path


# ------------------------------------------------- v0.16.7 — session log ----
# Field law (owner report, 2026-10-13: "why do I have to remind you about the
# same failure every version?"): the GUI log box died with the window and every
# failure was invisible afterwards — each diagnosis started from zero. From
# v0.16.7 every run appends to a persistent session log under
# ~/.configurator/logs/ — including a structured EVIDENCE block on failure
# (versions, phase, error) so any future report is answerable from the file.

SESSION_LOG_KEEP = 10


class SessionLog:
    """Append-only per-run log file, thread-safe line writes, kept newest 10."""

    def __init__(self, logs_dir, stamp=None):
        logs_dir = Path(logs_dir)
        logs_dir.mkdir(parents=True, exist_ok=True)
        self.dir = logs_dir
        stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
        self.path = logs_dir / "session-{}.log".format(stamp)
        self._fh = open(self.path, "a", encoding="utf-8", buffering=1)
        self._rotate()

    def write(self, text):
        try:
            self._fh.write("{}\n".format(text))
        except Exception:  # noqa: BLE001 — logging must never crash the app
            pass

    def header(self, lines):
        self.write("=" * 62)
        for ln in lines:
            self.write("# " + str(ln))
        self.write("=" * 62)

    def evidence(self, payload):
        """Structured failure block — grep-able and machine-readable."""
        self.write("--- EVIDENCE BEGIN ---")
        self.write(json.dumps(payload, ensure_ascii=False, default=str, indent=1))
        self.write("--- EVIDENCE END ---")

    def close(self):
        try:
            self._fh.close()
        except Exception:  # noqa: BLE001
            pass

    def _rotate(self, keep=SESSION_LOG_KEEP):
        try:
            logs = sorted(self.dir.glob("session-*.log"))
            for old in logs[:-keep] if len(logs) > keep else []:
                old.unlink()
        except Exception:  # noqa: BLE001
            pass


# ------------------------------------ v0.16.7 — install integrity check ----
# Field law: a partially-deployed app (new cfglib + old GUI, or a file lost to
# an antivirus quarantine) reproduces 'fixed bugs' forever. If a deploy writes
# app_manifest.json (relpath -> md5) next to configurator.py, every startup
# proves the installation is complete and single-versioned.

def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_app_integrity(root):
    """Verify app_manifest.json (if present) against the real files.
    Returns (problems, checked) — problems is a list of human-readable
    strings; empty means the manifest is absent (manual install) or all
    files match. Never raises."""
    root = Path(root)
    manifest = root / "app_manifest.json"
    if not manifest.is_file():
        return [], 0
    try:
        want = json.loads(manifest.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001 — a broken manifest must not crash startup
        return ["app_manifest.json unreadable: {}".format(e)], 0
    if not isinstance(want, dict):
        return ["app_manifest.json has an unexpected shape"], 0
    problems = []
    checked = 0
    for rel, expect_md5 in sorted(want.items()):
        p = root / rel
        if not p.is_file():
            problems.append("{}: MISSING".format(rel))
            continue
        try:
            got = md5_of(p)
        except OSError as e:
            problems.append("{}: unreadable ({})".format(rel, e))
            continue
        checked += 1
        if got != expect_md5:
            problems.append("{}: modified (expected {}, found {})".format(
                rel, str(expect_md5)[:8], got[:8]))
    return problems, checked


class Storage:
    """All local files live under ~/.configurator (cross-platform)."""

    def __init__(self, base=None):
        self.base = Path(base) if base else (Path.home() / ".configurator")
        self.base.mkdir(parents=True, exist_ok=True)
        self.books = self.base / "books"
        self.books.mkdir(exist_ok=True)
        self.backups = self.base / "backups"
        self.backups.mkdir(exist_ok=True)

    # --- credentials (connection code = api_base + api key; asked only on first run) ---
    def creds_path(self):
        return self.base / "credentials.json"

    def save_creds(self, api_base, api_key):
        """Store credentials. api_base is the full REST base (.../wp-json/configrator-api/v1)."""
        self.creds_path().write_text(
            json.dumps({"api_base": api_base, "api_key": api_key}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_creds(self):
        """Load credentials; migrates the legacy {site_url, api_key} format."""
        p = self.creds_path()
        if not p.is_file():
            return None
        try:
            creds = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None
        if not isinstance(creds, dict):
            return None
        if creds.get("api_key") and not creds.get("api_base"):
            # legacy format: site_url + key → build the API base and rewrite
            from cfglib.api import normalize_api_base
            base = normalize_api_base(creds.get("site_url", ""))
            if base:
                creds["api_base"] = base
                creds.pop("site_url", None)
                self.save_creds(creds["api_base"], creds["api_key"])
        return creds

    def clear_creds(self):
        p = self.creds_path()
        if p.is_file():
            p.unlink()

    # --- generic settings (v0.8.2: e.g. the manual LAN IP choice) ---
    def settings_path(self):
        return self.base / "settings.json"

    def _read_settings(self):
        p = self.settings_path()
        if not p.is_file():
            return {}
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def get_setting(self, key, default=None):
        return self._read_settings().get(key, default)

    def set_setting(self, key, value):
        data = self._read_settings()
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
        self.settings_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- v0.16.1 — persistent auto-apply guard -------------------------------
    # Field request: the auto-config must never re-apply settings to a modem
    # that was already configured (e.g. yesterday's unit plugged in again).
    # The watcher's session memory is not enough — the serials must survive
    # app restarts. The store also backfills itself once from the existing
    # serial-keyed backup bundles, so units configured in PAST sessions are
    # protected immediately. Manual Apply/Detect are never blocked.
    #
    # v0.16.3 — PROFILE-AWARE guard. Field report: after profile edits on the
    # panel (voice purge 0.16.1, WAN binding 0.16.2) the operator WANTED the
    # modems re-provisioned, but the plain serial set silently skipped every
    # one of them ("modems no longer configure at all"). The store now keeps
    # {serial: {"fp": <profile fingerprint>, "at": <iso>}} and the watcher
    # skips a serial ONLY when its stored fingerprint equals the fingerprint
    # of the profile the auto-apply would use right now. Legacy entries
    # (plain serial list / empty fingerprint, incl. every backfilled serial)
    # are re-provisioned ONCE, then remembered with the live fingerprint.
    APPLIED_SERIALS_KEY = "applied_serials"
    APPLIED_BACKFILL_KEY = "applied_serials_backfilled"

    def _applied_raw(self):
        raw = self.get_setting(self.APPLIED_SERIALS_KEY, {})
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except ValueError:
                raw = [s.strip() for s in raw.split(",") if s.strip()]
        return raw

    def applied_marks(self):
        """Persistent {serial: {"fp": str, "at": str}} map (v0.16.3).
        Accepts every legacy shape (plain list / comma string / dict)."""
        raw = self._applied_raw()
        out = {}
        if isinstance(raw, list):  # v0.16.1 legacy — plain serials, no fingerprint
            for s in raw:
                s = str(s).strip().upper()
                if s:
                    out[s] = {"fp": "", "at": ""}
        elif isinstance(raw, dict):
            for s, v in raw.items():
                s = str(s).strip().upper()
                if not s:
                    continue
                if isinstance(v, dict):
                    out[s] = {"fp": str(v.get("fp") or ""), "at": str(v.get("at") or "")}
                else:
                    out[s] = {"fp": "", "at": ""}
        return out

    def applied_serials(self):
        """Set of serial numbers already auto-configured (any fingerprint)."""
        return set(self.applied_marks().keys())

    def remember_applied_serial(self, serial, profile_fp=""):
        """Record a serial whose settings were applied successfully —
        together with the fingerprint of the profile that was applied so a
        later profile edit can be told apart from an unchanged re-plug."""
        serial = (serial or "").strip().upper()
        if not serial:
            return
        import datetime
        marks = self.applied_marks()
        marks[serial] = {
            "fp": str(profile_fp or ""),
            "at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        self.set_setting(self.APPLIED_SERIALS_KEY, marks)

    def forget_applied_serials(self):
        """Operator re-arm: clear the persistent auto-apply memory."""
        self.set_setting(self.APPLIED_SERIALS_KEY, {})

    def backfill_applied_serials(self):
        """One-time: seed the store from existing backup bundle filenames
        (bundle-<SERIAL>-<ts>.zip). Backups are keyed by serial since v0.10.0,
        so every modem configured before this feature is covered. v0.16.3 —
        backfilled serials carry an EMPTY fingerprint: the next auto-apply
        re-provisions them once with the current profile and remembers the
        fingerprint from then on (a bare serial can never prove the modem
        still matches the latest profile)."""
        if self.get_setting(self.APPLIED_BACKFILL_KEY):
            return 0
        added = 0
        marks = self.applied_marks()
        import re as _re
        for p in self.backups.glob("bundle-*.zip"):
            m = _re.match(r"bundle-([0-9A-Za-z\-]+?)-\d{8}-\d{6}\.zip$", p.name)
            if m:
                s = m.group(1).upper()
                if s not in marks and _re.match(r"^[0-9A-F]{8,}$", s):
                    marks[s] = {"fp": "", "at": ""}
                    added += 1
        if marks:
            self.set_setting(self.APPLIED_SERIALS_KEY, marks)
        self.set_setting(self.APPLIED_BACKFILL_KEY, 1)
        return added

    # --- synced database (models + profiles from the server) ---
    def db_path(self):
        return self.base / "db.json"

    def save_db(self, sync_payload):
        payload = dict(sync_payload)
        payload["fetched_at"] = payload.get("generated_at", "")
        self.db_path().write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    def load_db(self):
        p = self.db_path()
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None

    def save_book(self, slug, url, api=None):
        """Download a telnet book HTML for offline reading.
        v0.8.1: goes through the client's SSL ladder when available so
        broken-certificate hosts still work."""
        try:
            if api is not None and hasattr(api, "download"):
                data = api.download(url, timeout=30)
            else:
                import urllib.request
                data = urllib.request.urlopen(url, timeout=30).read()
            (self.books / "{}.html".format(slug)).write_bytes(data)
            return True
        except Exception:
            return False

    # --- local backup bundles (v0.10.0 — keyed by the modem's SERIAL) ---
    def save_backup_bundle(self, host, model, config_xml, config_gz_bytes, boardinfo=None, deviceinfo="",
                           extra_files=None, serial="", info=None):
        """Minimal zip bundle (config + meta) saved locally. Returns path.

        v0.7.5: extra_files — list of (arcname, path) raw files (e.g. the
        format-agnostic raw pulls of hw_ctree.xml / hw_ctree_bak.xml, which may
        be the device's native encrypted container — still a valid restore
        point because the device re-loads its own native format).
        v0.10.0: bundles are NAMED and INDEXED by the modem's serial number
        (falls back to the host address when the serial is unknown), so the
        Backups window can group/restore/delete per device."""
        import zipfile
        from datetime import datetime
        stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        key = (serial or "").strip().upper().replace(" ", "-") or host.replace(".", "-")
        bid = "bundle-{}-{}".format(key, stamp)
        path = self.backups / "{}.zip".format(bid)
        meta = {
            "id": bid, "host": host, "model": model, "serial": (serial or "").strip().upper(),
            "created": datetime.utcnow().isoformat(), "info": info or {},
        }
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.json", json.dumps(meta, ensure_ascii=False, indent=2))
            if config_xml:
                z.writestr("hw_ctree.xml", config_xml)
            if config_gz_bytes:
                z.writestr("hw_ctree.xml.gz", config_gz_bytes)
            if boardinfo:
                z.writestr("hw_boardinfo", boardinfo)
            if deviceinfo:
                z.writestr("deviceinfo.txt", deviceinfo)
            for arcname, fpath in (extra_files or []):
                try:
                    z.write(fpath, arcname)
                except OSError:
                    pass
        return path

    def list_backups(self):
        """All local bundles, newest first: [{file, path, meta, serial, model,
        host, created, size, restorable}]. restorable = the bundle carries a
        config payload we can push back to a modem."""
        import zipfile
        out = []
        for p in sorted(self.backups.glob("bundle-*.zip"), reverse=True):
            meta = {}
            restorable = False
            try:
                with zipfile.ZipFile(p) as z:
                    raw = z.read("meta.json").decode("utf-8", "replace")
                    meta = json.loads(raw)
                    names = set(z.namelist())
                    restorable = "hw_ctree.xml.gz" in names or "raw-0" in names or "raw-1" in names
            except (OSError, ValueError, KeyError):
                restorable = False
            out.append({
                "file": p.name, "path": str(p), "meta": meta,
                "serial": (meta.get("serial") or "").strip(),
                "model": meta.get("model") or "",
                "host": meta.get("host") or "",
                "created": (meta.get("created") or "")[:19],
                "size": p.stat().st_size,
                "restorable": restorable,
            })
        return out

    def delete_backup(self, file_name):
        """Delete a local bundle by file name (path-traversal safe)."""
        from pathlib import PurePath
        name = PurePath(file_name).name
        p = self.backups / name
        if p.is_file() and p.parent == self.backups:
            p.unlink()
            return True
        return False

    # --- identity bundles (v0.18.0 — MAC / ONT serial snapshots) ---
    def save_identity_bundle(self, host, model, serial, boardinfo_raw, changes=None, info=None):
        """Zip snapshot of hw_boardinfo BEFORE an identity change (or the
        content to restore). Deliberately NOT in list_backups() (bundle-*
        glob): identity bundles are picked from the Identity window only."""
        import zipfile
        from datetime import datetime
        stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        key = (serial or "").strip().upper().replace(" ", "-") or host.replace(".", "-")
        bid = "identity-{}-{}".format(key, stamp)
        path = self.backups / "{}.zip".format(bid)
        meta = {
            "id": bid, "kind": "identity", "host": host, "model": model,
            "serial": (serial or "").strip().upper(),
            "created": datetime.utcnow().isoformat(),
            "changes": changes or {}, "info": info or {},
        }
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.json", json.dumps(meta, ensure_ascii=False, indent=2))
            if boardinfo_raw:
                z.writestr("hw_boardinfo", boardinfo_raw)
        return path

    def list_identity_bundles(self):
        """Identity bundles, newest first: [{file, path, serial, created, raw}]."""
        import zipfile
        out = []
        for p in sorted(self.backups.glob("identity-*.zip"), reverse=True):
            raw = ""
            serial = ""
            created = ""
            try:
                with zipfile.ZipFile(p) as z:
                    raw = z.read("hw_boardinfo").decode("utf-8", "replace")
                    meta = json.loads(z.read("meta.json").decode("utf-8", "replace"))
                    serial = (meta.get("serial") or "").strip()
                    created = (meta.get("created") or "")[:19]
            except (OSError, ValueError, KeyError):
                continue
            out.append({"file": p.name, "path": str(p), "serial": serial,
                        "created": created, "raw": raw})
        return out

    # --- firmware archives (v0.10.0) ---
    def fw_dir(self):
        d = self.backups / "firmware"
        d.mkdir(exist_ok=True)
        return d

    def save_firmware_archive(self, model, sw, parts, mtd_txt="", serial=""):
        """parts: [(dev, name, gz_path)] → firmware-<model>-<sw>[-serial].zip."""
        import zipfile
        from datetime import datetime
        safe = lambda s: "".join(c for c in str(s or "") if c.isalnum() or c in "-._") or "modem"
        name = "firmware-{}-{}{}.zip".format(
            safe(model), safe(sw), ("-{}".format(safe(serial)) if serial else ""))
        path = self.fw_dir() / name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.json", json.dumps({
                "model": model, "sw": sw, "serial": serial,
                "created": datetime.utcnow().isoformat(), "bank_note": mtd_txt and "see mtd.txt",
            }, ensure_ascii=False, indent=2))
            if mtd_txt:
                z.writestr("mtd.txt", mtd_txt)
            for dev, pname, gz_path in parts:
                try:
                    z.write(gz_path, "{}-{}.gz".format(dev, pname))
                except OSError:
                    pass
        return path

    def list_firmware_archives(self):
        out = []
        for p in sorted(self.fw_dir().glob("firmware-*.zip"), reverse=True):
            meta = {}
            try:
                import zipfile
                with zipfile.ZipFile(p) as z:
                    meta = json.loads(z.read("meta.json").decode("utf-8", "replace"))
            except (OSError, ValueError, KeyError):
                pass
            out.append({"file": p.name, "path": str(p), "meta": meta, "size": p.stat().st_size})
        return out

    # --- installation log (v0.9.0): serial + model + profile + address → Excel ---
    INSTALL_LOG_KEYS = ("date", "time", "serial", "model", "hw", "sw", "profile", "address")
    INSTALL_LOG_HEADERS = ("Date", "Time", "Serial", "Model", "Hardware", "Software",
                           "Profile", "Install address")

    def install_log_json_path(self):
        return self.base / "install-log.json"

    def install_log_xlsx_path(self):
        """The Excel file lives in the user's Documents folder (easy to find);
        falls back to the app dir when Documents does not exist."""
        from cfglib.xlsx import XLSX_NAME
        docs = Path.home() / "Documents"
        folder = docs if docs.is_dir() else self.base
        return folder / XLSX_NAME

    def load_install_records(self):
        p = self.install_log_json_path()
        if not p.is_file():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return []
        return data if isinstance(data, list) else []

    def append_install_record(self, record):
        """Append one installation record (dict with INSTALL_LOG_KEYS) and
        regenerate the Excel log from ALL records. Returns (path, count)."""
        records = self.load_install_records()
        records.append({k: str(record.get(k, "") or "") for k in self.INSTALL_LOG_KEYS})
        self.install_log_json_path().write_text(
            json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
        from cfglib.xlsx import write_xlsx
        rows = [list(self.INSTALL_LOG_HEADERS)]
        rows.extend([r.get(k, "") for k in self.INSTALL_LOG_KEYS] for r in records)
        path = self.install_log_xlsx_path()
        try:
            write_xlsx(path, rows)
        except OSError:
            path = self.base / "Configurator-Install-Log.xlsx"  # Documents unwritable
            write_xlsx(path, rows)
        return path, len(records)
