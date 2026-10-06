"""Configrator plugin REST transport for cfg-agent.

Talks to the plugin REST API (configrator-api/v1) with the same connection
code format used by the desktop app:  <api_base>#<key>
Endpoints used: /agent/heartbeat, /agent/poll, /agent/results

Hardened for shared/free hostings: browser-like User-Agent, transparent
solving of the openresty `__test` JS cookie challenge (see agentlib/antibot),
retry on transient network failures, readable non-JSON errors.

v0.8.1 — SSL-tolerant transport:
Many shared hosts run a self-signed / broken certificate. Strict TLS then
fails with CERTIFICATE_VERIFY_FAILED even though the site works fine in a
browser (browsers just warn). Every request now walks a tolerance ladder:

    1. verified TLS   (normal case)
    2. unverified TLS (certificate invalid — the forced "insecure" mode from
       config is honoured immediately; an auto-promotion also happens here)
    3. plain HTTP     (HTTPS completely unusable)

The winning mode is sticky, later calls skip proven-dead rungs, and every
downgrade is logged through the agent logger + kept in self.notes.
"""
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.request

from . import antibot


TLS_INSECURE_NOTE = ("TLS certificate of the host is invalid — continuing "
                     "WITHOUT certificate verification")
HTTP_FALLBACK_NOTE = ("HTTPS of the host is not working — switching to "
                      "plain HTTP (unencrypted)")


class HttpQueueError(Exception):
    pass


def _snippet(text, limit=160):
    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:limit] + ("…" if len(text) > limit else "")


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
    return "CERTIFICATE_VERIFY_FAILED" in "{} {}".format(err, reason or "")


def _is_cert_error(err):
    """True when the certificate itself failed verification."""
    if isinstance(err, ssl.SSLCertVerificationError):
        return True
    reason = getattr(err, "reason", None)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    return "CERTIFICATE_VERIFY_FAILED" in "{} {}".format(err, reason or "")


def parse_connection_code(code):
    """Accept `<api_base>#<key>` (canonical), a bare key, or a bare URL.

    Returns (api_base, key) — either may be "".
    """
    code = (code or "").strip()
    if not code:
        return "", ""
    if "#" in code:
        base, _, key = code.partition("#")
        return base.strip().rstrip("/"), key.strip()
    if code.startswith(("http://", "https://")):
        return code.rstrip("/"), ""
    return "", code  # bare key


class HttpQueue(object):
    ATTEMPTS = 3

    def __init__(self, api_base, key, agent_id, version, logger, insecure=False):
        self.api_base = (api_base or "").rstrip("/")
        self.key = key or ""
        self.agent_id = agent_id
        self.version = version
        self.log = logger
        # `insecure` from config forces rung 2 up-front; auto-promotion can
        # still happen at runtime when the certificate proves broken.
        self.insecure = bool(insecure)
        self._http_only = False
        self.notes = []
        self.antibot = antibot.AntiBot(logger=logger)
        if not self.api_base or not self.key:
            raise HttpQueueError("http transport needs api_base and key (connection code)")

    # ------------------------------------------------------------ ladder --
    def _note(self, text):
        if text not in self.notes:
            self.notes.append(text)
        try:
            if self.log:
                self.log("⚠ " + text)
        except Exception:  # noqa: BLE001
            pass

    def _opener(self):
        if self.insecure:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        return urllib.request.build_opener()

    def _send_once(self, url, req, timeout):
        """One attempt. Returns (status, raw_text, error_or_None)."""
        try:
            opener = self._opener()
            resp = opener.open(req, timeout=timeout)
            return getattr(resp, "status", 200), resp.read().decode("utf-8", "replace"), None
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode("utf-8", "replace")
            return e.code, detail, None
        except Exception as e:  # noqa: BLE001 — network layer raises many types
            return 0, "", e

    def _promote(self, err, url, rung_used):
        """Sticky promotion after a failed rung. Returns True if the mode
        changed and the request should be retried on the better rung."""
        if rung_used == "verify" and _is_cert_error(err) and not self.insecure:
            self.insecure = True
            self._note(TLS_INSECURE_NOTE)
            return True
        if rung_used != "http" and url.lower().startswith("https://") \
                and self.insecure and not self._http_only and _is_tls_error(err):
            # verified AND unverified TLS both broken → plain HTTP
            self._http_only = True
            self.api_base = _swap_http(self.api_base)
            self._note(HTTP_FALLBACK_NOTE)
            return True
        return False

    # ----------------------------------------------------------- request --
    def _request(self, method, path, body=None):
        url = self.api_base + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        challenge_msg = ("hosting anti-bot challenge (__test) could not be passed — "
                         "open the site once in a browser, then retry")
        last_net_err = None
        raw = ""
        for attempt in range(self.ATTEMPTS):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Content-Type": "application/json",
                "X-Configrator-Key": self.key,
                "Accept": "application/json",
                "User-Agent": antibot.BROWSER_UA,
            })
            cookie = self.antibot.cookie_for(url)
            if cookie:
                req.add_header("Cookie", cookie)
            # ---- inner SSL-ladder loop (does not consume outer attempts) ----
            ladder_tried = 0
            rung = "verify" if not self.insecure else "insecure"
            while True:
                ladder_tried += 1
                status, raw, err = self._send_once(url, req, 30)
                if err is None:
                    break
                if ladder_tried <= 3 and self._promote(err, url, rung):
                    # api_base may have been rewritten (http rung)
                    url = self.api_base + path
                    rung = "http" if self._http_only else "insecure"
                    req = urllib.request.Request(url, data=data, method=method, headers={
                        "Content-Type": "application/json",
                        "X-Configrator-Key": self.key,
                        "Accept": "application/json",
                        "User-Agent": antibot.BROWSER_UA,
                    })
                    cookie = self.antibot.cookie_for(url)
                    if cookie:
                        req.add_header("Cookie", cookie)
                    continue
                break
            if err is not None:
                last_net_err = err
                if attempt < self.ATTEMPTS - 1:
                    time.sleep(0.7 * (attempt + 1))
                continue
            if self.antibot.is_challenge(raw):
                value = antibot.solve_challenge(raw)
                if value:
                    self.antibot.remember(url, value)
                    if attempt < self.ATTEMPTS - 1:
                        continue  # retry with the fresh __test cookie
                raise HttpQueueError(challenge_msg)
            if status >= 400:
                raise HttpQueueError("HTTP {} {}: {}".format(status, path, _snippet(raw)))
            try:
                return json.loads(raw)
            except ValueError:
                raise HttpQueueError("bad JSON from server {}: {}".format(path, _snippet(raw, 200)))
        raise HttpQueueError("server unreachable: {}".format(last_net_err))

    def _post(self, path, body):
        return self._request("POST", path, body)

    def get(self, path):
        """GET helper (e.g. /agent/bridge status probe)."""
        return self._request("GET", path)

    def heartbeat(self, meta=None):
        return self._post("/agent/heartbeat", {
            "agent_id": self.agent_id, "version": self.version, "meta": meta or {},
        })

    def poll(self, limit=5, meta=None):
        data = self._post("/agent/poll", {
            "agent_id": self.agent_id, "version": self.version, "limit": limit, "meta": meta or {},
        })
        return data.get("jobs") or []

    def submit(self, results):
        return self._post("/agent/results", {
            "agent_id": self.agent_id, "version": self.version, "results": results,
        })
