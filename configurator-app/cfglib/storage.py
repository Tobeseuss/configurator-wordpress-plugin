"""Local storage for the Configurator app: credentials, synced DB, backups."""
import json
from pathlib import Path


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

    # --- local backup bundles ---
    def save_backup_bundle(self, host, model, config_xml, config_gz_bytes, boardinfo=None, deviceinfo="",
                           extra_files=None):
        """Minimal zip bundle (config + meta) saved locally. Returns path.

        v0.7.5: extra_files — list of (arcname, path) raw files (e.g. the
        format-agnostic raw pulls of hw_ctree.xml / hw_ctree_bak.xml, which may
        be the device's native encrypted container — still a valid restore
        point because the device re-loads its own native format)."""
        import zipfile
        from datetime import datetime
        stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        bid = "bundle-{}-{}".format(host.replace(".", "-"), stamp)
        path = self.backups / "{}.zip".format(bid)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.json", json.dumps({
                "id": bid, "host": host, "model": model, "created": datetime.utcnow().isoformat(),
            }, ensure_ascii=False, indent=2))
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
