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
from urllib.parse import urlsplit

from . import antibot

API_SUFFIX = "/wp-json/configrator-api/v1"

# v0.8.1 — SSL-tolerant transport -------------------------------
# Many shared hosts run a self-signed / mismatched certificate. Strict TLS
# then fails with CERTIFICATE_VERIFY_FAILED even though the site works fine
# in the browser (browsers just warn). Since 0.8.1 every HTTP call walks a
# tolerance ladder:
#
#   1. verified TLS   (normal case)
#   2. unverified TLS (certificate broken/invalid — like the browser "warn")
#   3. plain HTTP     (HTTPS completely unusable)
#
# The winning mode sticks on the client, later calls skip dead rungs and
# every downgrade is recorded as a warning the GUI can surface.

TLS_INSECURE_NOTE = (
    "The host's SSL certificate is invalid — the connection continues WITHOUT "
    "certificate verification (install a valid certificate like Let's Encrypt "
    "for full security)"
)
HTTP_FALLBACK_NOTE = (
    "The server's HTTPS is not working — the connection was established over plain HTTP"
)

# zero-width / bidi control chars that sneak in when copying from RTL pages
_ZW_RE = re.compile("[\u200b\u200c\u200d\u200e\u200f\ufeff]")
_URL_HINT_RE = re.compile(r"cfgc://|https?://", re.I)
_TRIM = "\"'`«»“”‘’;؛,. \t"


def _clean_edges(text):
    return (text or "").strip().strip(_TRIM).strip()


class ApiError(Exception):
    pass


def _oneline(text, limit=90):
    return re.sub(r"\s+", " ", (text or "").strip())[:limit]


# The WordPress plugin answers some REST errors with fixed Persian phrases.
# Translate the known ones so the English-only UI stays readable (v0.8.3);
# unknown text passes through untouched.
_SERVER_MSG_MAP = {
    "کلید API نامعتبر یا غیرفعال است": "Invalid or inactive API key",
    "بدنه درخواست نامعتبر است (bundle_b64 خالی)": "Invalid request body (empty bundle_b64)",
    "باندل base64 معتبر نیست": "The bundle is not valid base64",
    "باندل بزرگ‌تر از سقف ۸ مگابایت است": "The bundle is larger than the 8 MB limit",
    "فایل باید zip باشد": "The file must be a zip",
    "کلید پل یا کلید API نامعتبر است": "Invalid bridge key or API key",
    "بدنه درخواست نامعتبر است (results خالی)": "Invalid request body (empty results)",
    "نوع کار (type) الزامی است": "Job type is required",
    "کار یافت نشد": "Job not found",
}


def _translate_server_msg(text):
    return _SERVER_MSG_MAP.get((text or "").strip(), text)


def _swap_http(url):
    """https://host:443/x → http://host/x (scheme downgrade rung)."""
    if url.lower().startswith("https://"):
        url = "http://" + url[len("https://"):]
        url = re.sub(r"^(http://[^/:]+):443(/|$)", r"\1\2", url)
    return url


def _is_tls_error(err):
    """True when the failure looks like a TLS/certificate problem."""
    if isinstance(err, (ssl.SSLError, ssl.SSLCertVerificationError)):
        return True
    reason = getattr(err, "reason", None)
    if isinstance(reason, (ssl.SSLError, ssl.SSLCertVerificationError)):
        return True
    text = "{} {}".format(err, reason or "")
    return "CERTIFICATE_VERIFY_FAILED" in text or "SSL" in text.upper() and "WRONG" in text.upper()


def _is_cert_error(err):
    """True when the certificate itself failed verification (host reachable)."""
    if isinstance(err, ssl.SSLCertVerificationError):
        return True
    reason = getattr(err, "reason", None)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    return "CERTIFICATE_VERIFY_FAILED" in "{} {}".format(err, reason or "")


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

    Tolerant of real-world pastes (v0.7.2):
      * stray characters BEFORE the URL (users reported "6https://…" — a
        keystroke slipping in before the pasted code) → everything up to the
        first cfgc:///http(s):// is dropped;
      * zero-width / bidi control chars from RTL pages are removed;
      * line breaks / extra spaces inside the code (multi-line paste) are
        removed when the canonical 'URL#key' form is detected;
      * quotes and sentence punctuation wrapped around the code are trimmed.
    """
    code = _ZW_RE.sub("", code or "").strip()
    code = _clean_edges(code)
    if not code:
        raise ApiError("Connection code is empty")
    # drop any junk typed/pasted before the URL or the cfgc:// prefix
    m = _URL_HINT_RE.search(code)
    if m and m.start() > 0:
        code = code[m.start():]
    if code.lower().startswith("cfgc://"):
        code = code[len("cfgc://"):].strip()

    if "#" in code:
        # URL#key never contains whitespace → kill wrapping/line-break artifacts
        code = re.sub(r"\s+", "", code)
        base, _, key = code.rpartition("#")
        base = _clean_edges(base).strip("/")
        key = _clean_edges(key)
    else:
        parts = [p for p in re.split(r"[\s,;|]+", code) if p]
        base = next((p for p in parts if p.lower().startswith(("http://", "https://"))), "")
        key = next((p for p in parts if p != base and p.startswith("cfgk_")),
                   next((p for p in parts if p != base and len(p) >= 20), ""))
        base = _clean_edges(base).strip("/")
    if not key:
        raise ApiError("API key not found in the connection code")
    return normalize_api_base(base), key


class ApiClient:
    """Central-API client. Auth: X-Configrator-Key header.

    Hardened for shared/free hostings: sends a browser-like User-Agent,
    transparently solves the openresty `__test` JS cookie challenge (some
    hosts put every non-browser client behind it — the raw error used to be
    `Expecting value: line 1 column 1 (char 0)`), retries transient network
    failures, and reports non-JSON answers with a readable message instead
    of a bare JSONDecodeError.

    v0.8.1 — SSL-tolerant: works on hosts whose certificate is broken
    (self-signed / expired / mismatched). Every request walks the ladder
    verified-TLS → unverified-TLS → plain-HTTP; the winning mode sticks and
    is reported by transport_warning() so the GUI can inform the user.
    """

    ATTEMPTS = 3

    def __init__(self, api_base, api_key, timeout=30):
        # Accepts either the full API base or a legacy site URL.
        self.api_base = normalize_api_base(api_base)
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self.antibot = antibot.AntiBot()
        # v0.8.1 — SSL tolerance state (sticky within this client)
        self.tls_insecure = False   # certificate verification disabled
        self._http_only = False     # HTTPS proven dead → plain HTTP
        self.notes = []             # [(kind, human readable), …]

    # ------------------------------------------------------- ssl ladder --
    def _note(self, kind, text):
        if (kind, text) not in self.notes:
            self.notes.append((kind, text))

    def transport_warning(self):
        """Human-readable warning about downgraded transport (or "")."""
        return "; ".join(t for _, t in self.notes)

    @staticmethod
    def _send_once(url, data, method, headers, timeout, tls_mode):
        """One HTTP attempt. Returns (status, raw_bytes, error_or_None).
        HTTPError counts as "reached the server" (status/body returned)."""
        try:
            if tls_mode == "insecure":
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                opener = urllib.request.build_opener(
                    urllib.request.HTTPSHandler(context=ctx))
            else:
                opener = urllib.request.build_opener()
            req = urllib.request.Request(url, data=data, method=method,
                                         headers=headers)
            with opener.open(req, timeout=timeout) as r:
                return getattr(r, "status", 200), r.read(), None
        except urllib.error.HTTPError as e:
            try:
                body = e.read()
            except Exception:  # noqa: BLE001
                body = b""
            return e.code, body, None
        except Exception as e:  # noqa: BLE001 — network layer raises many types
            return 0, b"", e

    def _rungs(self, url):
        """SSL tolerance ladder, sticky: proven-dead rungs are skipped."""
        if self._http_only:
            yield "http", _swap_http(url)
            return
        if url.lower().startswith("https://"):
            if not self.tls_insecure:
                yield "verify", url
            yield "insecure", url
            yield "http", _swap_http(url)
        else:
            yield "verify", url

    def _ladder_send(self, url, data, method, headers, timeout):
        """Walk the ladder until one rung reaches the server.
        Returns (status, raw, error). Records a warning for every downgrade."""
        last_err = None
        for mode, u in self._rungs(url):
            status, raw, err = self._send_once(
                u, data, method, headers, timeout,
                "insecure" if mode == "insecure" else "verify")
            if err is None:
                if mode == "insecure" and not self.tls_insecure:
                    self.tls_insecure = True
                    self._note("tls_insecure", TLS_INSECURE_NOTE)
                elif mode == "http" and not self._http_only:
                    self._http_only = True
                    self.api_base = _swap_http(self.api_base)
                    self._note("http_fallback", HTTP_FALLBACK_NOTE)
                return status, raw, None
            last_err = err
        return 0, b"", last_err

    def download(self, url, timeout=30):
        """Fetch raw bytes from an arbitrary URL on the same host with the
        same SSL ladder (used for telnet books / misc assets)."""
        status, raw, err = self._ladder_send(url, None, "GET", {
            "User-Agent": antibot.BROWSER_UA, "Accept": "*/*",
        }, timeout)
        if err is not None or status >= 400:
            raise ApiError("HTTP {} — {}".format(status, err or "download failed"))
        return raw

    def bundle(self, model_id, timeout=60):
        """v0.22.0 — download an experimental model's config file through the
        AUTHENTICATED API route, returning the raw XML bytes. Field finding
        (tpptc.ir, 2026-11-25): the direct uploads/configrator/bundles/*.xml
        URL answers HTTP 403 from the web server itself on hosts that block
        .xml under uploads (the telnet books work because they are .html) —
        and a config backup should not be publicly readable anyway."""
        headers = {
            "X-Configrator-Key": self.api_key,
            "Accept": "*/*",
            "User-Agent": antibot.BROWSER_UA,
        }
        url = self._url("bundle/{}".format(int(model_id)))
        cookie = self.antibot.cookie_for(url)
        if cookie:
            headers["Cookie"] = cookie
        status, raw, err = self._ladder_send(url, None, "GET", headers, timeout)
        if err is not None or status >= 400:
            detail = ""
            if raw:
                try:
                    j = json.loads(raw.decode("utf-8", "replace"))
                    if isinstance(j, dict) and j.get("message"):
                        detail = " — {}".format(j["message"])
                except ValueError:
                    pass
            raise ApiError("HTTP {}{} — bundle download failed".format(status, detail))
        return raw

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
            "Server response was not JSON (HTTP {}): '{}' — the host is probably "
            "returning an interstitial page (firewall/challenge/warning); open the "
            "site address in a browser and try again.".format(status, _snippet(raw))
        )

    def _parse_json(self, raw, status):
        try:
            return json.loads(raw)
        except ValueError:
            raise self._non_json_error(status, raw)

    def _send(self, method, path, data=None, extra_headers=None, timeout=None):
        """Send with SSL-ladder + challenge-solve + transient-retry.
        Returns parsed JSON."""
        tmo = timeout or self.timeout
        headers = {
            "X-Configrator-Key": self.api_key,
            "Accept": "application/json",
            "User-Agent": antibot.BROWSER_UA,
        }
        if extra_headers:
            headers.update(extra_headers)
        challenge_msg = (
            "The host showed an anti-bot challenge page (__test) that could not be "
            "solved automatically. Open the site once in a browser and try again."
        )
        last_net_err = None
        for attempt in range(self.ATTEMPTS):
            url = self._url(path)
            cookie = self.antibot.cookie_for(url)
            if cookie:
                headers["Cookie"] = cookie
            status, raw, err = self._ladder_send(
                url, data, method, dict(headers), tmo)
            if err is not None:
                # TLS/SSL ladder exhausted or plain network problem — retry
                last_net_err = err
                if attempt < self.ATTEMPTS - 1:
                    time.sleep(0.7 * (attempt + 1))
                continue
            text = raw.decode("utf-8", "replace")
            if self.antibot.is_challenge(text):
                value = antibot.solve_challenge(text)
                if value:
                    self.antibot.remember(url, value)
                    if attempt < self.ATTEMPTS - 1:
                        continue  # challenge page — retry with the fresh cookie
                raise ApiError(challenge_msg)
            if status >= 400:
                try:
                    payload = json.loads(text)
                except ValueError:
                    raise self._non_json_error(status, text)
                if isinstance(payload, dict) and payload.get("message"):
                    raise ApiError(_translate_server_msg(str(payload["message"])))
                raise ApiError("HTTP {}".format(status))
            return self._parse_json(text, status)
        raise ApiError("Could not reach the site: {}".format(last_net_err))

    def _get(self, path):
        return self._send("GET", path)

    def _post(self, path, payload, timeout=None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self._send("POST", path, data=data,
                          extra_headers={"Content-Type": "application/json; charset=utf-8"},
                          timeout=timeout)

    def handshake(self):
        """Validate the key/site. Returns dict {user, site, plugin_version, protocol, license}.
        The `license` block (Principle 8) carries interval_days/grace_days/server_time."""
        res = self._get("handshake")
        if not res.get("ok"):
            raise ApiError(_translate_server_msg(res.get("message", "handshake failed")))
        return res

    def sync(self):
        """Full sync payload: models + profiles + user assignments (+ sync_hash, license)."""
        res = self._get("sync")
        if not res.get("ok"):
            raise ApiError(_translate_server_msg(res.get("message", "sync failed")))
        return res["sync"]

    # ------------------------------------------------------- diagnostics --
    def diagnose_iter(self):
        """Step-by-step connection diagnostics (generator; never raises).

        Yields dicts: {step, ok, warn?, kind?, detail?} — the GUI maps `step`
        and `kind` to localized labels and appends `detail` verbatim. Stages:
        parse → dns → tcp → tls → http (incl. host challenge) → api handshake.
        """
        import socket
        from urllib.parse import urlsplit

        base = self.api_base
        key = self.api_key
        yield {"step": "parse", "ok": bool(base and key),
               "detail": (base or "—") + ("  |  key: {}…{}".format(key[:8], key[-4:]) if key else "")}
        if not base or not key:
            return

        parts = urlsplit(base)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        use_tls = parts.scheme == "https"

        try:
            infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
            ips = sorted({i[4][0] for i in infos})
            yield {"step": "dns", "ok": True, "detail": "{} → {}".format(host, ", ".join(ips[:3]))}
        except OSError as e:
            yield {"step": "dns", "ok": False, "detail": "{} — {}".format(host, e)}
            return

        try:
            sock = socket.create_connection((host, port), timeout=8)
        except OSError as e:
            yield {"step": "tcp", "ok": False, "detail": "{}:{} — {}".format(host, port, e)}
            return

        if use_tls:
            tls_ok = False
            try:
                ctx = ssl.create_default_context()
                tls = ctx.wrap_socket(sock, server_hostname=host)
                version, cn = tls.version(), ""
                try:
                    cn = dict(x[0] for x in (tls.getpeercert() or {}).get("subject", [])).get("commonName", "")
                except Exception:  # noqa: BLE001
                    pass
                tls.close()
                yield {"step": "tls", "ok": True, "detail": "{} ({})".format(version, cn or host)}
                tls_ok = True
            except (ssl.SSLError, OSError) as e:
                try:
                    sock.close()
                except OSError:
                    pass
                reason = _oneline(str(getattr(e, "reason", e)), 70)
                # v0.8.1 — unverified-TLS retry before giving up
                try:
                    raw_sock = socket.create_connection((host, port), timeout=8)
                    ctx2 = ssl.create_default_context()
                    ctx2.check_hostname = False
                    ctx2.verify_mode = ssl.CERT_NONE
                    tls2 = ctx2.wrap_socket(raw_sock, server_hostname=host)
                    version2 = tls2.version() or "?"
                    tls2.close()
                    yield {"step": "tls", "ok": True, "warn": True, "kind": "tls_insecure",
                           "detail": "{} — {} ({})".format(version2, reason, host)}
                    tls_ok = True
                except (ssl.SSLError, OSError) as e2:
                    try:
                        raw_sock.close()
                    except Exception:  # noqa: BLE001
                        pass
                    # HTTPS dead — can we still fall back to plain HTTP?
                    try:
                        hs = socket.create_connection((host, 80), timeout=6)
                        hs.close()
                        self._http_only = True
                        self.api_base = _swap_http(base)
                        yield {"step": "tls", "ok": True, "warn": True, "kind": "http_fallback",
                               "detail": "HTTPS: {} — port 80 is open, the connection continues over HTTP".format(reason)}
                        tls_ok = True
                    except OSError:
                        yield {"step": "tls", "ok": False, "detail": str(e2)}
                        return
            if not tls_ok:
                return
        else:
            sock.close()

        # raw GET on the API base WITHOUT the key — reveals the host edge
        # (v0.8.1: uses the same SSL ladder as the real client)
        probe_base = self.api_base  # may have been downgraded to http above
        status, raw_bytes, probe_err = self._ladder_send(
            probe_base, None, "GET",
            {"User-Agent": antibot.BROWSER_UA, "Accept": "application/json"}, 15)
        if probe_err is not None:
            yield {"step": "http", "ok": False, "detail": str(probe_err)}
            return
        raw = raw_bytes.decode("utf-8", "replace")

        if antibot.is_challenge(raw):
            value = antibot.solve_challenge(raw)
            if value:
                self.antibot.remember(probe_base, value)
                yield {"step": "http", "ok": True, "warn": True, "kind": "challenge_solved",
                       "detail": "HTTP {}".format(status)}
            else:
                yield {"step": "http", "ok": False, "kind": "challenge_unsolved",
                       "detail": "HTTP {}".format(status)}
        elif not raw.strip():
            yield {"step": "http", "ok": False, "kind": "empty_body", "detail": "HTTP {}".format(status)}
        else:
            yield {"step": "http", "ok": True, "detail": "HTTP {} — {}".format(status, _snippet(raw, 90))}

        # the real test: authenticated handshake
        try:
            res = self.handshake()
            user = res.get("user")
            if isinstance(user, dict):
                user = user.get("login")
            yield {"step": "api", "ok": True,
                   "detail": "site: {} | user: {} | plugin: {}".format(
                       res.get("site", "?"), user or "?", res.get("plugin_version", "?"))}
        except Exception as e:  # noqa: BLE001
            yield {"step": "api", "ok": False, "detail": str(e)}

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

    def upload_backup(self, bundle_path, host="", model="", created="", note="", timeout=120, serial=""):
        """Upload a local backup bundle (zip) to the site — OPTIONAL online extra.
        Failure is never fatal for the caller: offline work stays unaffected.
        v0.10.0: carries the modem serial so the server filing is serial-based."""
        try:
            with open(bundle_path, "rb") as f:
                raw = f.read()
        except OSError as e:
            raise ApiError("Failed to read the backup bundle: {}".format(e))
        try:
            b64 = base64.b64encode(raw).decode("ascii")
        except (binascii.Error, UnicodeEncodeError) as e:
            raise ApiError("base64 encoding failed: {}".format(e))
        res = self._post("backup", {
            "host": host, "model": model, "created": created, "note": note,
            "serial": serial, "bundle_b64": b64,
        }, timeout=timeout)
        if not res.get("ok"):
            raise ApiError(res.get("message", "backup upload failed"))
        return res

    # ---------- user profiles (v0.10.0): defined in the app, synced to the panel ----------
    def save_user_profile(self, model_id, name, data, is_default=0, profile_id=0, timeout=30):
        """Create/update ONE user-scope profile from the app. The profile is
        stored against THIS API key's user on the panel and comes back through
        the next sync as an assignment."""
        res = self._post("user-profile", {
            "id": int(profile_id or 0), "model_id": int(model_id or 0),
            "name": name, "is_default": 1 if is_default else 0, "data": data or {},
        }, timeout=timeout)
        if not res.get("ok"):
            raise ApiError(res.get("message", "saving the profile failed"))
        return res

    def delete_user_profile(self, profile_id, timeout=30):
        res = self._send("DELETE", "user-profile/{}".format(int(profile_id)), timeout=timeout)
        if not res.get("ok"):
            raise ApiError(res.get("message", "deleting the profile failed"))
        return res

    def list_user_profiles(self, model_id=0, timeout=30):
        res = self._get("user-profiles" + ("?model_id={}".format(int(model_id)) if model_id else ""))
        if not res.get("ok"):
            raise ApiError(res.get("message", "loading profiles failed"))
        return res.get("profiles") or []
