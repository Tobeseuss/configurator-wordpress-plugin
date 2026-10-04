"""Configrator API client — talks to the WordPress plugin's central API."""
import json
import urllib.request
import urllib.error


class ApiError(Exception):
    pass


class ApiClient:
    """Central-API client. Auth: X-Configrator-Key header."""

    def __init__(self, site_url, api_key, timeout=30):
        self.site_url = (site_url or "").rstrip("/")
        self.api_key = (api_key or "").strip()
        self.timeout = timeout

    def _url(self, path):
        return "{}/wp-json/configrator-api/v1/{}".format(self.site_url, path.lstrip("/"))

    def _get(self, path):
        req = urllib.request.Request(
            self._url(path),
            headers={"X-Configrator-Key": self.api_key, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode("utf-8"))
                raise ApiError(body.get("message", str(e)))
            except (ValueError, ApiError):
                raise ApiError("HTTP {}".format(e.code))
        except urllib.error.URLError as e:
            raise ApiError("اتصال به سایت برقرار نشد: {}".format(e.reason))

    def handshake(self):
        """Validate the key/site. Returns dict {user, site, plugin_version, protocol}."""
        res = self._get("handshake")
        if not res.get("ok"):
            raise ApiError(res.get("message", "handshake failed"))
        return res

    def sync(self):
        """Full sync payload: models + profiles + user assignments (+ sync_hash)."""
        res = self._get("sync")
        if not res.get("ok"):
            raise ApiError(res.get("message", "sync failed"))
        return res["sync"]
