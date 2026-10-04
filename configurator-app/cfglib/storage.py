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

    # --- credentials (site + api key; asked only on first run) ---
    def creds_path(self):
        return self.base / "credentials.json"

    def save_creds(self, site_url, api_key):
        self.creds_path().write_text(
            json.dumps({"site_url": site_url, "api_key": api_key}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_creds(self):
        p = self.creds_path()
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None

    def clear_creds(self):
        p = self.creds_path()
        if p.is_file():
            p.unlink()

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

    def save_book(self, slug, url, api):
        """Download a telnet book HTML for offline reading."""
        try:
            import urllib.request
            data = urllib.request.urlopen(url, timeout=30).read()
            (self.books / "{}.html".format(slug)).write_bytes(data)
            return True
        except Exception:
            return False

    # --- local backup bundles ---
    def save_backup_bundle(self, host, model, config_xml, config_gz_bytes, boardinfo=None, deviceinfo=""):
        """Minimal zip bundle (config + meta) saved locally. Returns path."""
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
        return path
