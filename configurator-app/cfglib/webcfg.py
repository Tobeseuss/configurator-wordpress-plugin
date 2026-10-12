#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cfglib.webcfg — Huawei V3R016-era web management client (v0.15.0).

WHY: the HG8245H (V3R016C10S138) has a WHITELISTED shell — no cat/tftp/cp —
so the family's gzip+shell write path is impossible. The device's own web UI
writes settings object-by-object via `set.cgi`; that is the safe, native
apply path for this model (a whole-file upload via cfgfileupload was tested
live and DROPS the web dynamic layer — research/HG8245H-RESEARCH.md §8).

Login (V3R016): GET / → cnt = GetRandCnt(); cookie
  tid = md5(cnt) + md5(user+cnt) + md5(md5(pass)+cnt) + ":Language:english:id=-1"
then GET /login.cgi → the server hands out the sid session cookie.

Write: POST set.cgi?x=<object path>&RequestFile=<page>  body (urlencoded)
  x.<attr>=<value>&...&x.X_HW_Token=<onttoken>
The X_HW_Token is the `onttoken` hidden input rendered on every page.
"""
import hashlib
import http.client
import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request


def _tolerant_read(resp):
    """v0.15.1 — this firmware's httpd sometimes truncates chunked bodies
    (the 47-byte redirect stubs); keep whatever arrived instead of raising."""
    try:
        return resp.read()
    except http.client.IncompleteRead as e:
        partial = getattr(e, "partial", b"")
        try:
            return partial or b""
        except Exception:  # noqa: BLE001
            return b""


class WebCfgError(Exception):
    pass


def _tid_cookie(user, password, cnt, language="english"):
    return "tid={}{}{}:Language:{}:id=-1".format(
        hashlib.md5(cnt.encode()).hexdigest(),
        hashlib.md5((user + cnt).encode()).hexdigest(),
        hashlib.md5((hashlib.md5(password.encode()).hexdigest() + cnt).encode()).hexdigest(),
        language)


class HuaweiWebClient(object):
    """Minimal login/session/set.cgi client for V3R016 Huawei ONTs."""

    def __init__(self, host, timeout=20, logger=None):
        self.host = host
        self.base = "http://{}".format(host)
        self.timeout = timeout
        self.log = logger or (lambda s: None)
        self.cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj))
        self.op.addheaders = [("User-Agent", "Mozilla/5.0")]
        self._ont_token = ""

    # ------------------------------------------------------------- http ---
    def _get(self, path, raw=False):
        url = self.base + path
        try:
            r = self.op.open(url, timeout=self.timeout)
            b = _tolerant_read(r)
            return r.getcode(), (b if raw else b.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            try:
                b = e.read()
            except Exception:
                b = b""
            return e.code, (b if raw else b.decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            raise WebCfgError("GET {} failed: {}".format(path, e))

    def _post(self, path, body, ctype):
        url = self.base + path
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", ctype)
        try:
            r = self.op.open(req, timeout=self.timeout)
            return r.getcode(), _tolerant_read(r).decode("utf-8", "replace")[:4000]
        except urllib.error.HTTPError as e:
            try:
                b = e.read(4000).decode("utf-8", "replace")
            except Exception:
                b = ""
            return e.code, b
        except Exception as e:  # noqa: BLE001
            raise WebCfgError("POST {} failed: {}".format(path, e))

    # ------------------------------------------------------------ login ---
    def login(self, user, password):
        """tid-cookie dance + login.cgi; True when a session is granted."""
        st, html = self._get("/")
        m = re.search(r"GetRandCnt\(\)\s*\{\s*return\s+(\d+)", html)
        if not m:
            raise WebCfgError("login page did not provide GetRandCnt (status {})".format(st))
        cnt = m.group(1)
        cookie = _tid_cookie(user, password, cnt)
        self.op.addheaders = [("User-Agent", "Mozilla/5.0"), ("Cookie", cookie)]
        try:
            st2, body = self._get("/login.cgi")
        finally:
            self.op.addheaders = [("User-Agent", "Mozilla/5.0")]
        # v0.15.1 — field fix (post-reset HG8245H): this firmware hands the
        # session as `Set-Cookie: Cookie=sid=...:Language:english:id=1;path=/`
        # — the cookie's NAME is literally "Cookie" and its VALUE starts with
        # "sid=". Accept both shapes (login itself worked all along; only the
        # check rejected the granted session).
        sid = any(c.name == "sid" or (c.value or "").startswith("sid=")
                  for c in self.cj) or "sid=" in body[:800]
        if st2 != 200 or not sid:
            raise WebCfgError("web login failed (status {}, sid={})".format(st2, sid))
        self.log("web login ok (user {})".format(user))
        return True

    # ------------------------------------------------------------- page ---
    def page(self, path):
        st, body = self._get(path)
        if st != 200 or len(body) < 300:
            raise WebCfgError("page {} unavailable (status {}, {} bytes) — the web "
                              "dynamic layer may be down (reboot the modem)".format(path, st, len(body)))
        return body

    def token(self, path="/html/management/cfgfile.asp"):
        """Extract the onttoken (X_HW_Token) rendered on a management page."""
        body = self.page(path)
        m = re.search(r'onttoken"[^>]*value="([0-9a-fA-F]+)"', body)
        if not m:
            m = re.search(r'RequestToken=([0-9a-fA-F]{16,40})', body)
        if not m:
            raise WebCfgError("no X_HW_Token found on {}".format(path))
        self._ont_token = m.group(1)
        return self._ont_token

    # -------------------------------------------------------- aliveness ---
    def aliveness(self):
        """v0.16.2 — NON-mutating probe of the set.cgi write service.

        POSTs an EMPTY form for ManagementServer. Field-proven outcomes:
          * set.cgi alive  -> HTTP 200 with `ErrCode = "0xf7200003"`
            ("empty form" rejection — nothing is written);
          * deep-dead web  -> HTTP 404 (the whole dynamic layer incl. the
            CGIs is gone after a WARM reboot; telnet/config stay fine).

        Returns (state, detail): state is "ok" or "dead"; for "dead" the
        detail carries the HTTP status / transport error."""
        body = urllib.parse.urlencode(
            {"x.X_HW_Token": self._ont_token or "0" * 32}).encode()
        try:
            st, txt = self._post(
                "/set.cgi?x=InternetGatewayDevice.ManagementServer"
                "&RequestFile=html/management/reset.asp", body,
                "application/x-www-form-urlencoded")
        except WebCfgError as e:
            return ("dead", str(e)[:160])
        if st == 200:
            return ("ok", "")
        return ("dead", "HTTP {}".format(st))

    # -------------------------------------------------------------- set ---
    def _ensure_token(self):
        """v0.16.0 field finding (live HG8245H): set.cgi accepts writes with a
        placeholder token when the dynamic render layer is down — the token
        is simply not validated on this firmware."""
        if not self._ont_token:
            try:
                self.token()
            except WebCfgError:
                self._ont_token = "0" * 32
                self.log("web token unavailable (dynamic layer down) — "
                         "using placeholder token (field-proven accepted)")

    def set_objects(self, groups, request_file="html/management/reset.asp"):
        """POST set.cgi with ONE OR MORE object prefixes (v0.16.3).

        groups: [(prefix, object_path, attrs), ...] — e.g. the modem's own WAN
        page posts  y=<WAN object>  together with  z=<WAN object>.X_HW_LANBIND
        (the port-binding child) in a single request, with fields named
        "<prefix>.<attr>" and the token as x.X_HW_Token (live-captured from
        html/common/wan_control.html FillSysForm + wan.asp OnEditApply).
        Returns the HTTP status; V3R016 answers 200 with a small result page
        (errors are reported inside the page text — we surface it)."""
        if not groups:
            raise WebCfgError("set: no object groups given")
        self._ensure_token()
        fields = {}
        for prefix, obj, attrs in groups:
            for k, v in (attrs or {}).items():
                if v is not None:
                    fields["{}.{}".format(prefix, k)] = str(v)
        fields["x.X_HW_Token"] = self._ont_token
        q = "&".join("{}={}".format(prefix, urllib.parse.quote(obj))
                     for prefix, obj, _ in groups)
        body = urllib.parse.urlencode(fields).encode()
        st, txt = self._post("/set.cgi?{}&RequestFile={}".format(q, request_file),
                             body, "application/x-www-form-urlencoded")
        if st != 200:
            raise WebCfgError("set {} failed: HTTP {}".format(
                groups[0][1], st))
        # v0.15.1 — precise rejection detection (field-proven on the reset
        # HG8245H): V3R016 answers failures with the "proerrorcode" page
        # carrying `var ErrCode = "0x..."` (0xf720003a = unknown parameter,
        # 0xf7200003 = empty form). Success is a re-render of the RequestFile
        # page and never contains ErrCode. The old fuzzy 'error|fail'-word
        # check false-positived on normal pages and aborted a valid apply.
        err = re.search(r'ErrCode\s*=\s*"([^"]*)"', txt)
        if err or "proerrorcode" in txt:
            raise WebCfgError("set {} rejected (ErrCode {}): {}".format(
                groups[0][1], err.group(1) if err else "page",
                txt[:140].replace("\n", " ")))
        # a successful set.cgi reply re-renders the request page; refresh token
        m = re.search(r'onttoken"[^>]*value="([0-9a-fA-F]+)"', txt)
        if m:
            self._ont_token = m.group(1)
        return st

    def set_object(self, object_path, attrs, request_file="html/management/reset.asp"):
        """POST set.cgi?x=<object> with x.<attr>=<value> pairs (single-object
        form — kept for the management/WLAN/voice writes that are field-proven
        on this firmware)."""
        return self.set_objects([("x", object_path, attrs)], request_file=request_file)

    # ----------------------------------------------------------- reboot ---
    def reboot(self):
        """Web reboot (ResetBoard) — equivalent to the web UI reboot page."""
        st, txt = self._get("/html/management/reset.asp")
        if st == 200:
            m = re.search(r'RequestToken=([0-9a-fA-F]{16,40})', txt)
            if m:
                self._ont_token = m.group(1)
        return self.set_object(
            "InternetGatewayDevice.X_HW_DEBUG.SMP.DM.ResetBoard",
            {}, request_file="html/management/reset.asp")
