"""Configrator API client — talks to the WordPress plugin's central API.

Connection code (combined, like a QR payload but textual):
    <api_base>#<api_key>
e.g.  https://site.com/wp-json/configrator-api/v1#cfgk_ab12...
The app accepts this single string; the address and the key are split on '#'.
Legacy "site_url + key" credentials are migrated automatically.

Principle 8: the client is used ONLY for online chores (sync / license
check-in / optional backup upload). Everything else runs offline.
"""
import base64
import binascii
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.request

from . import antibot

API_SUFFIX = "/wp-json/configrator-api/v1"


class ApiError(Exception):
    pass


def _snippet(text, limit=180):
    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:limit] + ("…" if len(text) > limit else "")


def normalize_api_base(base):
    """Ensure the base points at .../wp-json/configrator-api/v1."""
    base = (base or "").strip().rstrip("/")
    if not base:
        return ""
    if not base.lower().startswith(("http://", "https://")):
        base = "http://" + base
    if API_SUFFIX not in base:
        # tolerate trailing slashes / partial paths
        if base.endswith("/wp-json"):
            base += API_SUFFIX[len("/wp-json"):]
        else:
            base += API_SUFFIX
    return base


def parse_connection_code(code):
    """Parse a combined connection code into (api_base, api_key).

    Accepted forms:
      1. https://site.com/wp-json/configrator-api/v1#cfgk_xxx   (canonical)
      2. cfgc://https://site.com/wp-json/configrator-api/v1#cfgk_xxx
      3. https://site.com cfgk_xxx   (space / comma / pipe / semicolon separated)
      4. cfgk_xxx                    (key only — needs a previously saved address)
    """
    code = (code or "").strip()
    if not code:
        raise ApiError("کد اتصال خالی است")
    if code.lower().startswith("cfgc://"):
        code = code[len("cfgc://"):].strip()

    if "#" in code:
        base, _, key = code.rpartition("#")
        base = base.strip().strip("/")
        key = key.strip()
    else:
        parts = [p for p in re.split(r"[\s,;|]+", code) if p]
        base = next((p for p in parts if p.lower().startswith(("http://", "https://"))), "")
        key = next((p for p in parts if p != base and p.startswith("cfgk_")),
                   next((p for p in parts if p != base and len(p) >= 20), ""))
        base = base.strip("/")
    if not key:
        raise ApiError("کلید API در کد اتصال پیدا نشد")
    return normalize_api_base(base), key


class ApiClient:
    """Central-API client. Auth: X-Configrator-Key header.

    Hardened for shared/free hostings: sends a browser-like User-Agent,
    transparently solves the openresty `__test` JS cookie challenge (some
    hosts put every non-browser client behind it — the raw error used to be
    `Expecting value: line 1 column 1 (char 0)`), retries transient network
    failures, and reports non-JSON answers with a readable message instead
    of a bare JSONDecodeError.
    """

    ATTEMPTS = 3

    def __init__(self, api_base, api_key, timeout=30):
        # Accepts either the full API base or a legacy site URL.
        self.api_base = normalize_api_base(api_base)
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self.antibot = antibot.AntiBot()

    @classmethod
    def from_connection_code(cls, code, timeout=30):
        base, key = parse_connection_code(code)
        return cls(base, key, timeout=timeout)

    def _url(self, path):
        return "{}/{}".format(self.api_base, path.lstrip("/"))

    # ------------------------------------------------------------ engine --
    @staticmethod
    def _non_json_error(status, raw):
        return ApiError(
            "پاسخ سرور JSON نبود (HTTP {}): «{}» — احتمالاً هاست یک صفحه "
            "واسط (فایروال/چالش/اخطار) برمی‌گرداند؛ آدرس سایت را در مرورگر "
            "باز کنید و دوباره تلاش کنید.".format(status, _snippet(raw))
        )

    def _parse_json(self, raw, status):
        try:
            return json.loads(raw)
        except ValueError:
            raise self._non_json_error(status, raw)

    def _open(self, req, timeout=None):
        """Send `req` with challenge-solve + transient-retry. Returns parsed JSON."""
        tmo = timeout or self.timeout
        last_net_err = None
        challenge_msg = (
            "هاست سایت صفحه چالش آنتی‌بات (__test) نشان داد و عبور خودکار از آن "
            "ممکن نشد. سایت را یک‌بار در مرورگر باز کنید و دوباره تلاش کنید."
        )
        for attempt in range(self.ATTEMPTS):
            cookie = self.antibot.cookie_for(req.full_url)
            if cookie:
                req.add_header("Cookie", cookie)
            try:
                with urllib.request.urlopen(req, timeout=tmo) as r:
                    raw = r.read().decode("utf-8", "replace")
                if self.antibot.is_challenge(raw):
                    value = antibot.solve_challenge(raw)
                    if value:
                        self.antibot.remember(req.full_url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue  # challenge page — retry with the fresh cookie
                    raise ApiError(challenge_msg)
                return self._parse_json(raw, 200)
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")
                if self.antibot.is_challenge(body):
                    value = antibot.solve_challenge(body)
                    if value:
                        self.antibot.remember(req.full_url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue
                    raise ApiError(challenge_msg)
                try:
                    payload = json.loads(body)
                except ValueError:
                    raise self._non_json_error(e.code, body)
                if isinstance(payload, dict) and payload.get("message"):
                    raise ApiError(str(payload["message"]))
                raise ApiError("HTTP {}".format(e.code))
            except (urllib.error.URLError, ssl.SSLError, http.client.HTTPException,
                    ConnectionError, OSError) as e:
                # transient network problem — retry with a small backoff
                last_net_err = e
                if attempt < self.ATTEMPTS - 1:
                    time.sleep(0.7 * (attempt + 1))
        raise ApiError("اتصال به سایت برقرار نشد: {}".format(last_net_err))

    def _get(self, path):
        req = urllib.request.Request(
            self._url(path),
            headers={
                "X-Configrator-Key": self.api_key,
                "Accept": "application/json",
                "User-Agent": antibot.BROWSER_UA,
            },
        )
        return self._open(req)

    def _post(self, path, payload, timeout=None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self._url(path),
            data=data,
            method="POST",
            headers={
                "X-Configrator-Key": self.api_key,
                "Accept": "application/json",
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": antibot.BROWSER_UA,
            },
        )
        return self._open(req, timeout=timeout)

    def handshake(self):
        """Validate the key/site. Returns dict {user, site, plugin_version, protocol, license}.
        The `license` block (Principle 8) carries interval_days/grace_days/server_time."""
        res = self._get("handshake")
        if not res.get("ok"):
            raise ApiError(res.get("message", "handshake failed"))
        return res

    def sync(self):
        """Full sync payload: models + profiles + user assignments (+ sync_hash, license)."""
        res = self._get("sync")
        if not res.get("ok"):
            raise ApiError(res.get("message", "sync failed"))
        return res["sync"]

    # ---------- Principle 8: licensing + optional online backup ----------
    def check_license(self):
        """Lightweight license check-in (renewal without a full sync).
        Returns {ok, license{interval_days,grace_days,server_time}, last_used_at}.
        NOTE: the server stamps last_used_at on ANY authenticated call, so this
        route is the cheapest way to renew the monthly license."""
        res = self._get("license")
        if not res.get("ok"):
            raise ApiError(res.get("message", "license check failed"))
        return res

    def upload_backup(self, bundle_path, host="", model="", created="", note="", timeout=120):
        """Upload a local backup bundle (zip) to the site — OPTIONAL online extra.
        Failure is never fatal for the caller: offline work stays unaffected."""
        try:
            with open(bundle_path, "rb") as f:
                raw = f.read()
        except OSError as e:
            raise ApiError("خواندن باندل بکاپ ناموفق بود: {}".format(e))
        try:
            b64 = base64.b64encode(raw).decode("ascii")
        except (binascii.Error, UnicodeEncodeError) as e:
            raise ApiError("کدگذاری base64 ناموفق بود: {}".format(e))
        res = self._post("backup", {
            "host": host, "model": model, "created": created, "note": note,
            "bundle_b64": b64,
        }, timeout=timeout)
        if not res.get("ok"):
            raise ApiError(res.get("message", "backup upload failed"))
        return res
