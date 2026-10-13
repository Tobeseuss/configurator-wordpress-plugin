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
        v0.16.4 — also carries the LAN Layer3 write: the modem's own
        html/network/layer3.asp ChangeLanState() posts ALL FOUR ports in ONE
        request as LAN1..4=<LANEthernetInterfaceConfig.N> with fields
        LAN<i>.X_HW_L3Enable — the same multi-prefix mechanism.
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

    # ------------------------------------------------------- add / delete --
    def add_wan(self, is_ppp, y_attrs, z_attrs=None,
                request_file="html/network/confirm_wan_cfg_info.html"):
        """CREATE a new WAN connection — v0.16.4, field-proven live.

        The modem's own UI never creates WANs through set.cgi (every
        WANConnectionDevice path answers 0xf710e028 there — the branch only
        accepts the dedicated ADD endpoint). wan.asp OnAddApply posts:
            addcfg.cgi?x=InternetGatewayDevice.WANDevice.1.WANConnectionDevice
                      &y=x.WANPPPConnection   (or x.WANIPConnection)
                      &z=y.X_HW_LANBIND
                      &RequestFile=html/network/confirm_wan_cfg_info.html
        with  y.<attr>=<value>  form fields, the port binding as
        z.Lan1..4Enable / z.SSID1..4Enable, and the token as x.X_HW_Token.
        The server assigns the new WANConnectionDevice instance itself.

        Field-proven live (2026-10-13, HG8245H V3R016C10S138): created
        1_INTERNET_R_VID_800 (PPPoE) and 2_VOIP_R_VID_700 (IPoE)."""
        self._ensure_token()
        y_type = "WANPPPConnection" if is_ppp else "WANIPConnection"
        fields = {}
        for k, v in (y_attrs or {}).items():
            if v is not None:
                fields["y.{}".format(k)] = str(v)
        for k, v in (z_attrs or {}).items():
            if v is not None:
                fields["z.{}".format(k)] = str(v)
        fields["x.X_HW_Token"] = self._ont_token
        url = ("/addcfg.cgi?x=InternetGatewayDevice.WANDevice.1.WANConnectionDevice"
               "&y=x.{}&z=y.X_HW_LANBIND&RequestFile={}".format(y_type, request_file))
        body = urllib.parse.urlencode(fields).encode()
        st, txt = self._post(url, body, "application/x-www-form-urlencoded")
        if st != 200:
            raise WebCfgError("add WAN failed: HTTP {}".format(st))
        # NOTE (live-calibrated): when the LAN ports are still in Layer2 mode
        # the binding half is rejected with the generic ErrCode 0x1 while the
        # WAN object itself IS created. Callers therefore bind AFTER the
        # Layer3 write (see set_layer3) and verify via the policy-route list.
        # 0xf7301050 = the VLAN is already taken by an existing WAN (live
        # E2E finding) — the caller's dedupe should have edited it instead.
        err = re.search(r'ErrCode\s*=\s*"([^"]*)"', txt)
        if err and err.group(1) == "0xf7301050":
            raise WebCfgError(
                "add WAN rejected: this VLAN already exists on the modem "
                "(ErrCode 0xf7301050) — the existing WAN must be edited, "
                "not duplicated")
        if err and err.group(1) != "0x1":
            raise WebCfgError("add WAN rejected (ErrCode {}): {}".format(
                err.group(1), txt[:140].replace("\n", " ")))
        if "proerrorcode" in txt and not err:
            raise WebCfgError("add WAN rejected: {}".format(txt[:140]))
        m = re.search(r'onttoken"[^>]*value="([0-9a-fA-F]+)"', txt)
        if m:
            self._ont_token = m.group(1)
        return st

    def set_layer3(self, eth_num=4, enable="1",
                   request_file="html/network/layer3.asp"):
        """Bind ALL ethernet ports to Layer3 — v0.16.4, field-proven live.

        The owner's field law for this family: before a WAN can take port
        bindings, the LAN ports must be bound to Layer3 in the LAN section.
        The modem's own html/network/layer3.asp ChangeLanState() posts all
        ports in ONE request: set.cgi?LAN1=<obj>&...&RequestFile=layer3.asp
        with LAN<i>.X_HW_L3Enable=1. Until this lands, the WAN page's
        binding checkboxes are DISABLED for L2 ports (IsL3Mode(i)=="0" in
        html/common/wan_control.html) and the binding write is dropped.
        Field-proven live: lanmode_list.asp flipped 0→1 for all 4 ports."""
        groups = [("LAN{}".format(n),
                   "InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.{}".format(n),
                   {"X_HW_L3Enable": enable})
                  for n in range(1, eth_num + 1)]
        return self.set_objects(groups, request_file=request_file)

    # ------------------------------------------------------------- reads ---
    def read_wan_list(self):
        """v0.16.4 — parse the live WAN list from html/common/wan_list.asp.

        Returns a list of dicts: {domain, name, service, vlan, ppp, mode}.
        The page renders one `new WanIP(...)` / `new WanPPP(...)` entry per
        connection (empty Array when the modem has no WANs at all)."""
        st, body = self._get("/html/common/wan_list.asp")
        if st != 200:
            raise WebCfgError("wan list read failed: HTTP {}".format(st))
        out = []
        for kind, args in (("ppp", re.findall(r"new WanPPP\(([^)]*)\)", body)),
                           ("ip", re.findall(r"new WanIP\(([^)]*)\)", body))):
            for raw in args:
                f = [x.strip() for x in raw.split(",")]
                # WanPPP(domain, ConnectionTrigger, MAC, Status, LastConnErr,
                #        Name, Enable, EnableLanDhcp, ConnectionStatus, Mode,
                #        IPMode/IPAddress, ..., VlanID, MultiVlanID, Pri8021,
                #        VenderClassID/ServiceList, ...)
                def pick(idx):
                    s = f[idx] if idx < len(f) else ""
                    return s.strip('"')
                if kind == "ppp":
                    svc_i, vlan_i = 20, 17
                else:
                    svc_i, vlan_i = 20, 16
                entry = {
                    "domain": pick(0),
                    "name": pick(5),
                    "enable": pick(6),
                    "mode": pick(9),
                    "ppp": kind == "ppp",
                    "service": pick(svc_i).upper(),
                    "vlan": pick(vlan_i),
                }
                if kind == "ppp":
                    # v0.16.6 — live-calibrated on V3R016C10S138 (31-arg
                    # constructor), PROVEN by the field write: [4]=
                    # LastConnectionError ("ERROR_ISP_TIME_OUT" while the
                    # PPPoE session cannot establish), [14]=UserName,
                    # [15]=md5(Password). Before the credential write:
                    # [14]="" and [15]=d41d8cd98f00b204e9800998ecf8427e
                    # (md5 of empty); after the write: [14]="yaraacs@acs"
                    # and [15]=2f529fa26d53bd5a66541ff2a5686d91 = md5(
                    # "yaraacs") — exact match. The verify step asserts
                    # [14] against the recipe's ppp_user so an
                    # uncredentialed WAN can never pass as success again
                    # (the owner's field report).
                    entry["last_err"] = pick(4)
                    entry["username"] = pick(14)
                out.append(entry)
        return out

    def read_lanmode(self, eth_num=4):
        """v0.16.4 — L3Enable flag per LAN port (html/common/lanmode_list.asp).
        Returns {1: "0"|"1", ...}."""
        st, body = self._get("/html/common/lanmode_list.asp")
        if st != 200:
            raise WebCfgError("lanmode read failed: HTTP {}".format(st))
        pairs = re.findall(r'LANEthernetInterfaceConfig\.(\d+)","(\d)"', body)
        return {int(n): v for n, v in pairs[:eth_num]}

    def read_bind_list(self):
        """v0.16.4 — LAN↔WAN binding table (html/common/policyroute_list.asp).

        The modem renders each SourcePhyPort policy-route entry as
        (domain, "SourcePhyPort", vendor, "wan<N>", ether, "LAN1,LAN2,...").
        Returns [{"wan": "wan1", "ports": ["LAN1", ...]}, ...] — only the
        entries that actually carry ports (the same filter the page's own
        GetLanWanBindList applies)."""
        st, body = self._get("/html/common/policyroute_list.asp")
        if st != 200:
            raise WebCfgError("bind list read failed: HTTP {}".format(st))
        out = []
        for m in re.finditer(r'new PolicyRouteItem\("([^"]*)","([^"]*)","([^"]*)",'
                             r'"([^"]*)","([^"]*)","([^"]*)"\)', body):
            typ, wan, ports = m.group(2), m.group(4), m.group(6)
            if typ in ("SourcePhyPort", "SourcePhyPortV6") and ports:
                out.append({"wan": wan, "ports": [p for p in ports.split(",") if p]})
        return out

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
