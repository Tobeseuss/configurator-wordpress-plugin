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
import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request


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
            b = r.read()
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
            return r.getcode(), r.read(4000).decode("utf-8", "replace")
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
        sid = any(c.name == "sid" for c in self.cj) or "sid=" in body[:800]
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

    # -------------------------------------------------------------- set ---
    def set_object(self, object_path, attrs, request_file="html/management/reset.asp"):
        """POST set.cgi?x=<object> with x.<attr>=<value> pairs.

        Returns the HTTP status; V3R016 answers 200 with a small result page
        (errors are reported inside the page text — we surface it)."""
        if not self._ont_token:
            self.token()
        fields = {("x." + k): v for k, v in (attrs or {}).items() if v is not None}
        fields["x.X_HW_Token"] = self._ont_token
        body = urllib.parse.urlencode(fields).encode()
        st, txt = self._post("/set.cgi?x={}&RequestFile={}".format(
            urllib.parse.quote(object_path), request_file), body,
            "application/x-www-form-urlencoded")
        if st != 200:
            raise WebCfgError("set {} failed: HTTP {}".format(object_path, st))
        if re.search(r"error|fail", txt, re.I) and re.search(r"id=\"errinfo\"|ErrCode", txt):
            raise WebCfgError("set {} rejected: {}".format(object_path, txt[:160]))
        # a successful set.cgi reply re-renders the request page; refresh token
        m = re.search(r'onttoken"[^>]*value="([0-9a-fA-F]+)"', txt)
        if m:
            self._ont_token = m.group(1)
        return st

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
