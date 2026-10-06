"""Configrator plugin REST transport for cfg-agent.

Talks to the plugin REST API (configrator-api/v1) with the same connection
code format used by the desktop app:  <api_base>#<key>
Endpoints used: /agent/heartbeat, /agent/poll, /agent/results

Hardened for shared/free hostings: browser-like User-Agent, transparent
solving of the openresty `__test` JS cookie challenge (see agentlib/antibot),
retry on transient network failures, readable non-JSON errors.
"""
import http.client
import json
import ssl
import time
import urllib.error
import urllib.request

from . import antibot


class HttpQueueError(Exception):
    pass


def _snippet(text, limit=160):
    import re
    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:limit] + ("…" if len(text) > limit else "")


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
        self.insecure = bool(insecure)
        self.antibot = antibot.AntiBot(logger=logger)
        if not self.api_base or not self.key:
            raise HttpQueueError("http transport needs api_base and key (connection code)")

    def _opener(self):
        if self.insecure:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        return urllib.request.build_opener()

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
            opener = self._opener()
            try:
                resp = opener.open(req, timeout=30)
                raw = resp.read().decode("utf-8", "replace")
                if self.antibot.is_challenge(raw):
                    value = antibot.solve_challenge(raw)
                    if value:
                        self.antibot.remember(url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue  # retry with the fresh __test cookie
                    raise HttpQueueError(challenge_msg)
                return json.loads(raw)
            except urllib.error.HTTPError as e:
                detail = e.read(2000).decode("utf-8", "replace")
                if self.antibot.is_challenge(detail):
                    value = antibot.solve_challenge(detail)
                    if value:
                        self.antibot.remember(url, value)
                        if attempt < self.ATTEMPTS - 1:
                            continue
                    raise HttpQueueError(challenge_msg)
                raise HttpQueueError("HTTP {} {}: {}".format(e.code, path, _snippet(detail)))
            except (urllib.error.URLError, ssl.SSLError, http.client.HTTPException,
                    ConnectionError, OSError) as e:
                last_net_err = e
                if attempt < self.ATTEMPTS - 1:
                    time.sleep(0.7 * (attempt + 1))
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
