"""Configrator plugin REST transport for cfg-agent.

Talks to the plugin REST API (configrator-api/v1) with the same connection
code format used by the desktop app:  <api_base>#<key>
Endpoints used: /agent/heartbeat, /agent/poll, /agent/results
"""
import json
import urllib.error
import urllib.request


class HttpQueueError(Exception):
    pass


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
    def __init__(self, api_base, key, agent_id, version, logger, insecure=False):
        self.api_base = (api_base or "").rstrip("/")
        self.key = key or ""
        self.agent_id = agent_id
        self.version = version
        self.log = logger
        self.insecure = bool(insecure)
        if not self.api_base or not self.key:
            raise HttpQueueError("http transport needs api_base and key (connection code)")

    def _post(self, path, body):
        url = self.api_base + path
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST", headers={
            "Content-Type": "application/json",
            "X-Configrator-Key": self.key,
            "User-Agent": "cfg-agent/{}".format(self.version),
        })
        if self.insecure:
            import ssl
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        else:
            opener = urllib.request.build_opener()
        try:
            resp = opener.open(req, timeout=30)
            return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode("utf-8", "replace")
            raise HttpQueueError("HTTP {} {}: {}".format(e.code, path, detail))
        except urllib.error.URLError as e:
            raise HttpQueueError("server unreachable: {}".format(e.reason))
        except ValueError as e:
            raise HttpQueueError("bad JSON from server: {}".format(e))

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
