"""Local provisioning engine: detect / prepare / flash / verify / restore —
Python port of the plugin's HG8120C driver pipeline (telnet + TFTP + XML edit).

v0.7.4 hardening (fixes 'apply stops midway' field reports):
  * every TFTP round gets one automatic retry (UDP is lossy; a single dropped
    packet used to kill the whole operation);
  * 'no request from modem' errors now carry an actionable Windows-firewall
    hint (inbound UDP <tftp_port> is the usual silent blocker);
  * wait_for_reboot() polls a cheap TCP probe with live progress feedback and
    a 420s budget (GPON re-sync after reboot can take longer than the old
    fixed 240s);
  * ensure_firewall_rule() best-effort opens the firewall once before apply.

v0.7.5 — native encrypted config format (REAL field finding on the user's
HG8120C / V3R018C10S100, see research/HG8120C-RESEARCH.md §3):
  * after a boot in which the device loaded its own native-format config, BOTH
    hw_ctree.xml AND hw_ctree_bak.xml are in the device's private binary format
    (header 01 00 00 00 + AES, root attr DBEncrypt="1") — neither is gzip, so
    the old unguarded gzip.decompress() crashed the whole apply midway;
  * backups are now saved RAW (format-agnostic) — the device happily re-loads
    its own native file, so a raw copy is a valid on-flash restore point;
  * when no readable tree can be pulled, the apply continues on the bundled
    baseline tree (hg8120c_v3r018.xml.gz — full snapshot of this exact device)
    instead of dying; the push path (plain gzip accepted at boot) is unchanged
    and field-proven, and after a successful apply the device re-writes
    hw_ctree_bak.xml as gzip again — the read path self-heals.

v0.8.2 — LAN IP for the TFTP path is now resolved against the MODEM (v0.8.0
field bug: a UDP probe to 8.8.8.8 returned the WiFi/default-route IP on
dual-adapter PCs, so the modem was told to fetch from an unreachable
subnet). wp_ip is optional everywhere: None → resolve_lan_ip(self.host),
which picks the interface that routes to the modem (see lanip.py)."""
import gzip
import os
import re
import socket
import time

# device's own encrypted binary config container (v0.7.5)
NATIVE_MAGIC = b"\x01\x00\x00\x00"

# v0.16.2 — field-proven V3R016 law (live HG8245H 485754435E05255F, 2026-10-12):
# a WARM reboot drops the web's whole dynamic layer — every .asp page AND the
# set.cgi write service itself answer HTTP 404 — while telnet, the saved
# settings and the config DB stay perfectly fine. Only a COLD power-cycle
# brings the web layer back. Surfaced as ONE actionable message everywhere.
WEB_LAYER_DOWN_MSG = (
    "this modem's web write service is DOWN — a known V3R016 behaviour: any "
    "warm reboot drops the web's dynamic layer until a COLD power-cycle "
    "(telnet and the saved settings stay perfectly fine; nothing is broken). "
    "Recovery: unplug the modem's power adapter, wait 15 seconds (full "
    "discharge), plug it back in, wait about 60 seconds for the boot to "
    "finish — keep this app open, it applies everything by itself the moment "
    "the web service answers.")

# v0.16.8 — evidence-driven recovery ladder (field report 2026-10-13: the owner
# DID power-cycle — UpTime 130s at the failed apply — and the web layer was
# STILL dead, so a short unplug or this unit's deeper state needs rung 2).
# Rung 1 = full-discharge power cycle (15s, not the old 10s); Rung 2 (only
# when a FRESH boot still has the web dead — the audit carries the uptime) =
# the physical reset button, which the modem's own telnet book lists as a
# valid recovery for exactly this state. The app auto-completes the apply
# the moment the web layer answers, so the operator never re-runs anything.
WEB_DOWN_ESCALATE_MSG = (
    "the web write layer is still down after a fresh boot — a short unplug "
    "did not fully discharge the unit (or this unit needs a deeper reset). "
    "Recovery rung 2: hold the modem's physical RESET pin/button for 10 "
    "seconds (factory reset — the modem boots clean and the web layer comes "
    "back), wait ~60s, keep this app open — it applies the profile by itself "
    "the moment the web service answers.")

WEB_DOWN_ESCALATE_FA = (
    "\u25b6 \u0645\u0631\u062d\u0644\u0647\u0654 \u06f2 \u0628\u0627\u0632\u06cc\u0627\u0628\u06cc: \u062f\u06a9\u0645\u0647\u0654 \u0631\u06cc\u0633\u062a \u0641\u06cc\u0632\u06cc\u06a9\u06cc \u0645\u0648\u062f\u0645 (\u0633\u0648\u0631\u0627\u062e \u0631\u06cc\u0633\u062a) \u0631\u0627 \u06f1\u06f0 "
    "\u062b\u0627\u0646\u06cc\u0647 \u0646\u06af\u0647 \u062f\u0627\u0631\u06cc\u062f (\u0641\u0648\u0631\u06cc \u06a9\u0627\u0631\u062e\u0627\u0646\u0647\u0650 \u0645\u06cc\u200c\u0634\u0648\u062f\u061b \u0648\u0628 \u0645\u0648\u062f\u0645 \u0628\u0631\u0645\u06cc\u200c\u06af\u0631\u062f\u062f)\u061b "
    "\u062d\u062f\u0648\u062f \u06f6\u06f0 \u062b\u0627\u0646\u06cc\u0647 \u0635\u0628\u0631 \u06a9\u0646\u06cc\u062f \u2014 \u0628\u0631\u0646\u0627\u0645\u0647 \u0628\u0627\u0632 \u0628\u0645\u0627\u0646\u062f\u061b \u0628\u0647\u200c\u0645\u062d\u0636 \u0632\u0646\u062f\u0647 \u0634\u062f\u0646 \u0648\u0628\u060c "
    "\u062e\u0648\u062f\u0634 \u0647\u0645\u0647\u0654 \u062a\u0646\u0638\u06cc\u0645\u0627\u062a \u0631\u0627 \u0627\u0639\u0645\u0627\u0644 \u0645\u06cc\u200c\u06a9\u0646\u062f \u0648 \u0646\u062a\u06cc\u062c\u0647 \u0631\u0627 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f.")

# v0.16.7 — the SAME recovery instruction in Persian, mirrored into the GUI log
# whenever the English message appears (owner field report: the recovery step
# was invisible to a Persian-speaking operator, so the apply 'failed again').
# Kept as \u escapes so this source file stays ASCII (v0.8.3 policy).
WEB_LAYER_DOWN_FA = (
    "\u25b6 \u0631\u0627\u0647\u200c\u062d\u0644: \u0622\u062f\u0627\u067e\u062a\u0648\u0631 \u0628\u0631\u0642 \u0645\u0648\u062f\u0645 \u0631\u0627 \u0628\u06a9\u0634\u06cc\u062f\u060c "
    "\u06f1\u06f5 \u062b\u0627\u0646\u06cc\u0647 \u0635\u0628\u0631 \u06a9\u0646\u06cc\u062f\u060c \u062f\u0648\u0628\u0627\u0631\u0647 \u0648\u0635\u0644 \u06a9\u0646\u06cc\u062f\u061b \u062d\u062f\u0648\u062f \u06f6\u06f0 "
    "\u062b\u0627\u0646\u06cc\u0647 \u0628\u0631\u0627\u06cc \u0628\u0627\u0644\u0627 \u0622\u0645\u062f\u0646 \u0645\u0648\u062f\u0645 \u0635\u0628\u0631 \u06a9\u0646\u06cc\u062f \u2014 \u0628\u0631\u0646\u0627\u0645\u0647 \u0631\u0627 \u0628\u0627\u0632 \u0646\u06af\u0647 \u062f\u0627\u0631\u06cc\u062f\u061b "
    "\u0628\u0647\u200c\u0645\u062d\u0636 \u0632\u0646\u062f\u0647 \u0634\u062f\u0646 \u0648\u0628\u060c \u062e\u0648\u062f\u0634 \u0647\u0645\u0647\u0654 \u062a\u0646\u0638\u06cc\u0645\u0627\u062a \u0631\u0627 \u0627\u0639\u0645\u0627\u0644 \u0645\u06cc\u200c\u06a9\u0646\u062f. "
    "(\u0631\u06cc\u0628\u0648\u062a \u0646\u0631\u0645 \u06a9\u0627\u0641\u06cc \u0646\u06cc\u0633\u062a\u061b \u0628\u0627\u06cc\u062f \u0628\u0631\u0642 \u0628\u0631\u0648\u062f)")

from .lanip import is_ipv4, list_local_ips, resolve_lan_ip
from .telnet import TelnetClient, TelnetError
from .tftp import TftpServer
from .xmlmod import XmlMod


class EngineError(Exception):
    pass


class WebLayerDownError(EngineError):
    """v0.16.8 — the web write layer is unreachable (V3R016 warm-reboot law).
    Carries a telnet-side AUDIT of the modem's live state so the GUI can show
    the operator what is already fine vs what waits for the web revival —
    the dead-end 'fail with a message' becomes an evidence-backed field mode."""

    def __init__(self, message, audit=None):
        super().__init__(message)
        self.audit = dict(audit or {})


def web_write_alive(host, timeout=3.0):
    """v0.16.8 — CHEAP web-write-layer probe (no login, no telnet): the dead
    signature is HTTP 404 on every .asp page while `/` and login.cgi still
    answer 200. So: one GET on a known .asp path — 404 (or any connection
    error) means the write layer is down; anything else means it is back and
    the authoritative in-apply probe will confirm. Used by the GUI recovery
    loop, which polls it every 30s after a WebLayerDownError."""
    import urllib.error
    import urllib.request
    try:
        req = urllib.request.Request(
            "http://{}/html/network/wan.asp".format(host),
            headers={"Connection": "close"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status != 404
    except urllib.error.HTTPError as e:
        return e.code != 404
    except Exception:  # noqa: BLE001 — unreachable/dead all mean 'not alive'
        return False


def _audit_uptime(text):
    """Extract UpTime seconds from `display deviceInfo` output."""
    m = re.search(r"UpTime\s*=\s*(\d+)", text or "")
    return int(m.group(1)) if m else None


def _audit_field(text, name):
    """Extract 'Name : value' (CLI get output) — value stripped.
    v0.16.8 field fix: only spaces/tabs around the colon — `\\s*` would cross
    the newline of an EMPTY field (e.g. `Home DomainName :` with no value) and
    capture the NEXT line's content (live-proofed: 'voice=Local Port :5060')."""
    m = re.search(r"^[ \t]*{}[ \t]*:[ \t]*(.*)$".format(re.escape(name)),
                  text or "", re.MULTILINE)
    return m.group(1).strip() if m else ""


def _audit_sn(text):
    m = re.search(r"sn\s*=\s*([0-9A-Za-z]+)", text or "")
    return m.group(1).upper() if m else ""


class NativeConfigError(EngineError):
    """The pulled hw_ctree file is in the device's private native format
    (header 01 00 00 00 + AES). Not readable by us — but a valid restore point
    and harmless to keep as a raw backup."""
    pass


def friendly_tftp_error(err_text, port):
    """Turn a raw TFTP failure into an actionable message (v0.7.4)."""
    txt = str(err_text or "")
    if "no request from modem" in txt or not txt:
        return ("TFTP: the modem sent no request to the PC (UDP port {p}) — usually the "
                "Windows firewall is blocking it; run the app once as administrator or add "
                "this rule manually: "
                "netsh advfirewall firewall add rule name=\"Configurator TFTP\" dir=in action=allow "
                "protocol=UDP localport={p}").format(p=port)
    if "stalled" in txt:
        return txt + " — the UDP transfer was unstable; try again"
    return txt


class Engine:
    def __init__(self, host, model=None, log_cb=None):
        self.host = host
        self.model = model or {}
        self.creds = self.model.get("access", {}) if isinstance(self.model, dict) else {}
        self.log_cb = log_cb
        self.tftp_port = int(self.creds.get("tftp_port", 1069) or 1069)
        self.tftp_timeout = float(self.creds.get("tftp_timeout", 60) or 60)
        self.telnet_port = int(self.creds.get("telnet_port", 23) or 23)
        # v0.16.7 — last successful detect() result (failure-evidence block)
        self.last_detect = {}
        # v0.12.0 — reboot-ladder timings (injectable for tests)
        self.reboot_confirm_s = 35
        self.reboot_poll_s = 3

    def log(self, msg):
        if self.log_cb:
            self.log_cb(msg)

    # ---------- LAN IP (v0.8.2) ----------
    def resolve_wp_ip(self, wp_ip=None, announce=True):
        """Pick the PC IP the modem must reach for TFTP.

        Priority: an explicit valid override (GUI combobox / caller) wins;
        otherwise the interface that routes to self.host — NOT the default
        route (which is the WiFi adapter on dual-NIC machines).

        v0.20.2 — a manual override that is not one of this PC's current
        addresses is announced as a DEAD pick (field-proven 2026-11-25: a
        stale saved 192.168.100.56 vs the real NIC 192.168.100.53 made every
        transfer time out while the error blamed the firewall). The pick is
        still honored — the operator typed it — but the log now says the
        modem cannot reach it BEFORE the 60 s timeout burns."""
        if wp_ip and is_ipv4(wp_ip):
            try:
                mine = [ip for ip in list_local_ips(self.host) if ip != "127.0.0.1"]
            except Exception:  # noqa: BLE001 — probing must never kill the pick
                mine = []
            if mine and wp_ip not in mine:
                self.log("⚠⚠ manual TFTP IP {} is NOT one of this PC's addresses ({}); "
                         "the modem cannot reach it — choose 'auto' (resolves {}) "
                         "or fix the LAN IP box".format(wp_ip, ", ".join(mine[:4]),
                                                        resolve_lan_ip(self.host)))
            elif announce:
                self.log("⚠ manual IP for TFTP: {}".format(wp_ip))
            return wp_ip
        ip = resolve_lan_ip(self.host)
        if announce:
            self.log("PC IP used for TFTP: {} (resolved via the route to the modem {})".format(ip, self.host))
        return ip

    # ---------- sessions ----------
    def _open(self, shell=False, attempts=6):
        """v0.7.4: 6 attempts / 5s gap — the modem's telnet daemon is flaky for
        ~a minute right after a reboot; 4 attempts x 8s was not enough."""
        last = ""
        for i in range(attempts):
            t = None
            try:
                t = TelnetClient(self.host, log_cb=self.log_cb)
                t.connect()
                t.login(self.creds.get("telnet_user", "root"), self.creds.get("telnet_pass", "admin"))
                if shell and not t.enter_shell(self.creds.get("su_pass", "")):
                    raise EngineError("enter shell failed")
                return t
            except (TelnetError, EngineError) as e:
                last = str(e)
                if t:
                    t.close()
                if i < attempts - 1:
                    time.sleep(5)
        raise EngineError("telnet connect failed after {} attempts: {}".format(attempts, last))

    # ---------- detect ----------
    @staticmethod
    def parse_serial(text):
        """Extract the GPON serial (e.g. 48575443A38D364D, shown in the modem
        web UI under Device Information) from raw CLI output. Tolerant of the
        wording differences between firmware builds. Empty string if absent."""
        txt = text or ""
        m = re.search(r"SN\s*[:=]\s*([0-9A-Fa-f]{16})\b", txt)
        if m:
            return m.group(1).upper()
        m = re.search(r"SerialNumber\s*=\s*(\S+)", txt)
        if m:
            return m.group(1).strip()
        # Huawei HWTC prefix (48575443 = 'HWTC') — the GPON SN is 16 hex chars
        m = re.search(r"\b(485754[0-9A-Fa-f]{10})\b", txt)
        if m:
            return m.group(1).upper()
        m = re.search(r"\b([0-9A-F]{16})\b", txt)  # any bare 16-hex token
        return m.group(1) if m else ""

    def detect(self):
        t = self._open(shell=False)
        info = t.run("display deviceInfo") + "\n" + t.run("display version")
        # v0.9.0 — serial number (some builds lack 'display sn'; non-fatal)
        try:
            info += "\n" + t.run("display sn")
        except Exception:
            pass
        t.close()
        model = ""
        m = re.search(r"ModelName\s*=\s*(\S+)", info)
        if m:
            model = m.group(1)
        hw = re.search(r"hardware version\s*=\s*(\S+)", info, re.I)
        sw = re.search(r"main software version\s*=\s*(\S+)", info, re.I)
        # v0.16.7 — remember the last detection for the failure-evidence block
        self.last_detect = {"model": model, "hw": hw.group(1) if hw else "", "sw": sw.group(1) if sw else "",
                            "serial": self.parse_serial(info), "raw": info}
        return dict(self.last_detect)

    # ---------- config transfer ----------
    def _tftp_round(self, telnet, mode, local_path, wp_ip, what, cmd_builder, attempts=2):
        """One TFTP transfer with ONE automatic retry (v0.7.4).

        UDP is unreliable and the modem's tftp client sometimes just does not
        start; retrying with a fresh remote name recovers both cases. Every
        failure surfaces as a friendly EngineError (firewall hint included)."""
        last_err = ""
        for i in range(attempts):
            suffix = "" if i == 0 else "r{}".format(i)  # fresh name so the modem re-issues the client
            remote = "{w}_{ms}{s}.bin".format(w=what, ms=int(time.time() * 1000 % 10000000), s=suffix)
            srv = TftpServer(self.tftp_port)
            try:
                srv.bind()
            except OSError as e:
                raise EngineError("TFTP bind on port {} failed: {} (another transfer/instance running?)".format(
                    self.tftp_port, e))
            try:
                telnet.send_line(cmd_builder(remote))
                ok = srv.transfer(self.tftp_timeout, mode, local_path, remote)
                telnet.read(2.0, 0.5)
                if ok:
                    return
                last_err = "transfer returned false"
            except Exception as e:  # TftpError or socket-level — retry once
                last_err = str(e)
                try:
                    telnet.read(1.0, 0.4)
                except Exception:
                    pass
            finally:
                srv.stop()
        raise EngineError(friendly_tftp_error("TFTP {} failed: {}".format(what, last_err), self.tftp_port))

    def _pull_flash_file(self, telnet, flash_file, dest_path, wp_ip):  # noqa: kept for scripts
        self._tftp_round(telnet, "recv", dest_path, wp_ip, "pull",
                         lambda r: "tftp -p -l {} -r {} {} {}".format(flash_file, r, wp_ip, self.tftp_port))

    # ---------- config format handling (v0.7.5) ----------
    @staticmethod
    def _load_tree_from_raw(raw, what):
        """Decode a pulled flash file into the TR-069 XML tree string.

        Handles: gzip (normal state), plain XML, and raises NativeConfigError
        for the device's private binary container (header 01 00 00 00 + AES).
        NEVER lets raw OS errors escape — everything becomes EngineError."""
        try:
            raw = raw or b""
            if raw[:2] == b"\x1f\x8b":
                xml = gzip.decompress(raw).decode("utf-8", "replace")
                if "<InternetGatewayDevice" in xml:
                    return xml
                raise EngineError("{}: gzip was read but it did not contain a TR-069 tree".format(what))
            if raw[:4] == NATIVE_MAGIC:
                raise NativeConfigError(
                    "{}: the config is in the device's native encrypted format ({} bytes, header 01 00 00 00 + AES)".format(what, len(raw)))
            head = raw[:4000]
            if raw.lstrip()[:5] == b"<?xml" or b"<InternetGatewayDevice" in head:
                return raw.decode("utf-8", "replace")
            raise EngineError("{}: unknown format ({} bytes, head={})".format(what, len(raw), raw[:8].hex()))
        except NativeConfigError:
            raise
        except EngineError:
            raise
        except Exception as e:  # gzip CRC errors, decode explosions, …
            raise EngineError("{}: failed to read the config ({})".format(what, e))

    def _baseline_dir(self):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "baselines")

    # v0.11.0 — ZG1200-E1 (Huawei Dopra family, V3R017C10S125, no WiFi) added:
    # same /mnt/jffs2/hw_ctree.xml architecture, same write path — verified live
    # through the field bridge (research/ZG1200-E1-RESEARCH.md).
    # v0.13.0 — NZT-8120C (NZT rebrand of the HG8120C hardware, V3R017C10S120,
    # no WiFi, GPON CLASS B+) added: both config files native-AES like the
    # ZG1200-E1, same access ladder, same gzip write path — verified live
    # through the field bridge (research/NZT-8120C-RESEARCH.md).
    # v0.14.0 — HG8585L (genuine Huawei GPON/EPON terminal, V3R017C10S120,
    # hw 1746.A, no WiFi, POTS voice) added: all three config files native-AES,
    # same ladder + write path, /sbin/reboot shell script (ladder applies) —
    # verified live through the field bridge (research/HG8585L-RESEARCH.md).
    # v0.15.0 — HG8245H (EchoLife HG8245H GPON CLASS B+, V3R016C10S138) added:
    # FIRST WiFi-capable model of the family (ath0 Atheros 11ng, 2.4GHz only).
    # The shell is WHITELISTED on this firmware (no cat/tftp/cp) — the config
    # write path is the web `set.cgi` object API (cfglib/webcfg.py) instead of
    # the family's gzip+shell push. Verified live through the field bridge
    # (research/HG8245H-RESEARCH.md).
    # v0.19.0 — RMD-11H (EchoLife rebrand of the HG8585L hardware) added:
    # hw 1746.A / V3R017C10S120 (same build as HG8585L), NO WiFi (live probe
    # 2026-11-18: no ath0, no wifi daemon, no wlan CLI) with POTS voice daemon,
    # identity write path live-proven end-to-end on the field unit.
    BASELINES = {"HG8120C": "hg8120c_v3r018.xml.gz",
                 "ZG1200-E1": "zg1200e1_v3r017.xml.gz",
                 "NZT-8120C": "nzt8120c_v3r017.xml.gz",
                 "HG8585L": "hg8585l_v3r017.xml.gz",
                 "RMD-11H": "hg8585l_v3r017.xml.gz",
                 "HG8245H": "hg8245h_v3r016.xml.gz"}
    # unknown-but-same-family models keep working off the family default
    # (all currently supported models share the Dopra/HULK2 IGD XML schema)
    BASELINE_FAMILY_DEFAULT = "hg8120c_v3r018.xml.gz"

    def _load_baseline(self, model_name=""):
        """Bundled last-known-good tree for this exact device/firmware.
        Returns the XML string or None (never raises)."""
        try:
            fname = None
            for key, fn in self.BASELINES.items():
                if key.lower() in (model_name or "").lower():
                    fname = fn
                    break
            if not fname:
                fname = self.BASELINE_FAMILY_DEFAULT
            path = os.path.join(self._baseline_dir(), fname)
            if not os.path.exists(path):
                return None
            with open(path, "rb") as f:
                xml = gzip.decompress(f.read()).decode("utf-8", "replace")
            return xml if "<InternetGatewayDevice" in xml else None
        except Exception:
            return None

    def _pull_both_configs(self, telnet, wp_ip, work_dir):
        """v0.7.5 — pull hw_ctree.xml AND hw_ctree_bak.xml as RAW files first
        (format-agnostic backup: even native files are valid on-flash restore
        points because the device reloads its own format). Returns a list of
        (flash_file, raw_path, raw_bytes) for every file that transferred."""
        out = []
        for n, flash_file in enumerate(("/mnt/jffs2/hw_ctree.xml", "/mnt/jffs2/hw_ctree_bak.xml")):
            raw_path = "{}/raw-{}-{}.bin".format(work_dir, n, int(time.time() * 1000) % 10000000)
            try:
                self._pull_via(telnet, flash_file, raw_path, wp_ip)
                with open(raw_path, "rb") as f:
                    out.append((flash_file, raw_path, f.read()))
            except EngineError as e:
                self.log("pull {} failed (non-critical): {}".format(flash_file, e))
        return out

    def _read_config_xml(self, wp_ip, work_dir, attempts=3, gap=12):
        """Read the CURRENT config for verification — tries both flash files,
        retries a few times (right after boot the device re-writes
        hw_ctree_bak.xml as gzip; giving it a moment makes verify robust).
        Verifies the REAL device state — never falls back to the baseline."""
        last = ""
        last_native = False
        for i in range(attempts):
            t = self._open(shell=True)
            try:
                self.ensure_config_partition(t)
                for flash_file in ("/mnt/jffs2/hw_ctree.xml", "/mnt/jffs2/hw_ctree_bak.xml"):
                    dest = "{}/cfg-read-{}-{}.bin".format(work_dir, int(time.time() * 1000 % 10000000), i)
                    try:
                        self._pull_via(t, flash_file, dest, wp_ip)
                        with open(dest, "rb") as f:
                            raw = f.read()
                        xml = self._load_tree_from_raw(raw, flash_file)
                        return xml, raw, dest
                    except EngineError as e:
                        last = str(e)
                        # v0.17.0 — preserve WHY the read failed: when the file
                        # is the device's native encrypted container the caller
                        # (verify) must be able to degrade to service-level
                        # verification instead of failing the whole flow. The
                        # old code collapsed NativeConfigError into a plain
                        # EngineError here, so a native-format modem (NZT-8120C
                        # field unit, 2026-10) aborted apply/verify even though
                        # prepare() had already handled the same format.
                        last_native = isinstance(e, NativeConfigError)
                        self.log("read {} failed: {}".format(flash_file, e))
            finally:
                t.close()
            if i < attempts - 1:
                time.sleep(gap)
        if last_native:
            raise NativeConfigError(
                "config pull failed from both hw_ctree.xml and hw_ctree_bak.xml — {}".format(last))
        raise EngineError("config pull failed from both hw_ctree.xml and hw_ctree_bak.xml — {}".format(last))

    def _pull_via(self, telnet, flash_file, dest_path, wp_ip):
        self._tftp_round(telnet, "recv", dest_path, wp_ip, "pull",
                         lambda r: "tftp -p -l {} -r {} {} {}".format(flash_file, r, wp_ip, self.tftp_port))

    # ---------- config partition guard (v0.11.0 — ZG1200-E1 field finding) ----------
    def ensure_config_partition(self, telnet):
        """The ZG1200-E1 provision daemon UNMOUNTS /mnt/jffs2 after loading the
        config at boot (dmesg: UBI error -16 → deliberate unmount). When that
        happens the config files are invisible and every read/write fails with
        'can't open'. Try one manual remount — idempotent, read-safe."""
        try:
            probe = telnet.run("ls /mnt/jffs2/hw_ctree.xml 2>/dev/null")
            if "hw_ctree.xml" in probe:
                return True
            self.log("config partition not mounted — trying manual remount of ubi0_13")
            telnet.run("mount -t ubifs ubi0_13 /mnt/jffs2 2>/dev/null || "
                       "mount -t ubifs ubi0:file_system /mnt/jffs2 2>/dev/null")
            probe = telnet.run("ls /mnt/jffs2/hw_ctree.xml 2>/dev/null")
            if "hw_ctree.xml" in probe:
                self.log("config partition remounted OK")
                return True
            self.log("⚠ config partition still unavailable — the modem may need one more reboot")
            return False
        except Exception:
            return True  # never make things worse because of the guard itself

    # ---------- prepare ----------
    # ---------- web-set models (v0.15.0 — HG8245H family) ----------
    WEB_SET_MODELS = ("HG8245H", "HG8245")
    """Firmware builds whose shell is whitelisted (no file tools): settings
    are applied through the modem's own web `set.cgi` object API instead of
    pushing a config file. Detected by model name, tolerating rebrands."""

    def _is_web_set_model(self, model_name=""):
        n = (model_name or "").upper()
        return any(k in n for k in self.WEB_SET_MODELS)

    def _web_creds(self, recipe):
        acc = self.creds if isinstance(self.creds, dict) else {}
        return (recipe.get("web_user") or acc.get("web_user") or "telecomadmin",
                recipe.get("web_pass") or acc.get("web_pass") or "admintelecom")

    def _cli_backup_tftp69(self, wp_ip, work_dir):
        """HG8245H backup: `backup cfg by tftp ...` at the SU_WAP> prompt.

        This firmware's TFTP client only talks to the WELL-KNOWN port 69
        (a custom port answers RetCode=0xf7204042 — field-verified), so the
        receive socket must bind UDP 69 (admin on Windows)."""
        dest = "{}/native-backup-{}.bin".format(work_dir, int(time.time()))
        srv = TftpServer(69)
        srv.bind()  # OSError surfaces as-is (bind failure = firewall/admin hint)
        t = self._open(shell=False)
        try:
            if not t.enter_su(self.creds.get("su_pass", "")):
                raise EngineError("su ladder failed (challenge-response?)")
            remote = "cfg{}.bin".format(int(time.time() * 1000) % 10000000)
            t.send_line("backup cfg by tftp svrip {} remotefile {}".format(wp_ip, remote))
            ok = srv.transfer(self.tftp_timeout, "recv", dest, remote)
            t.read(2.0, 0.5)
            if not ok:
                raise EngineError("backup cfg transfer did not complete (no data from modem)")
        finally:
            t.close()
            srv.stop()
        return dest

    def _dead_web_audit(self):
        """v0.16.8 — telnet-side state audit for the dead-web field mode.
        ONE connection, every read individually guarded — the audit itself
        must never fail (the caller raises WebLayerDownError regardless)."""
        audit = {"web_write": "dead", "uptime_s": None, "serial": "",
                 "wifi_ssid": "", "wifi_standard": "", "wifi_enabled": None,
                 "voice_domain": "", "route_wan": ""}
        t = None
        try:
            t = self._open(shell=False)

            def run(cmd, wait=1.8):
                t.send_line(cmd)
                time.sleep(wait)
                try:
                    return t.read(2.5, 0.4)
                except Exception:  # noqa: BLE001 — one bad read must not kill the audit
                    return ""

            audit["uptime_s"] = _audit_uptime(run("display deviceInfo"))
            audit["serial"] = _audit_sn(run("display sn"))
            wlan = run("get wlan basic laninst 1 wlaninst 1")
            audit["wifi_ssid"] = _audit_field(wlan, "SSID")
            audit["wifi_standard"] = _audit_field(wlan, "Standard")
            en = _audit_field(wlan, "Enable")
            audit["wifi_enabled"] = (en == "1") if en != "" else None
            voice = run("vspa display mg info")
            audit["voice_domain"] = _audit_field(voice, "Home DomainName")
            route = run("route get default")
            audit["route_wan"] = _audit_field(route.replace("=", " : ", 1), "DefaultWanName") \
                if "=" in route else ""
        except Exception:  # noqa: BLE001 — audit is best-effort by design
            pass
        finally:
            try:
                if t is not None:
                    t.close()
            except Exception:  # noqa: BLE001
                pass
        return audit

    def _prepare_web_set(self, recipe, info, wp_ip, work_dir):
        """prepare() for the whitelisted-shell models (HG8245H family).

        Backup = native snapshot via `backup cfg` (TFTP/69). The settings
        plan is applied object-by-object through the web set.cgi API at
        flash() time (engine.web_plan) — nothing is pushed as a file."""
        steps = []
        steps.append("Model detected: {} / {}".format(info["model"], info["sw"]))
        base = self._load_baseline("HG8245H")
        if not base:
            raise EngineError("bundled baseline for HG8245H missing")
        steps.append("Config tree base: bundled baseline (hg8245h_v3r016) — "
                     "this firmware keeps the config in its native encrypted "
                     "format and the shell is whitelisted, so the baseline "
                     "tree is the working copy")

        # native backup (proven live path)
        backup_path = ""
        try:
            backup_path = self._cli_backup_tftp69(wp_ip, work_dir)
            steps.append("Native config backup via `backup cfg` (TFTP/69): OK")
        except OSError as e:
            steps.append("⚠ Native backup skipped: cannot bind UDP/69 ({}) — "
                         "run the app as administrator once for the firewall prompt".format(e))
        except EngineError as e:
            steps.append("⚠ Native backup failed (non-critical): {}".format(e))

        # v0.16.2 — EARLY web-write aliveness probe: fail here, with the
        # recovery step, instead of a cryptic "HTTP 404" at the flash stage
        # (field report: 'apply failed at ...ManagementServer... HTTP 404'
        # — the modem had been warm-rebooted and its web layer was down).
        # The probe is non-mutating: an empty ManagementServer form is
        # rejected with ErrCode 0xf7200003 when the service is alive.
        from .webcfg import HuaweiWebClient, WebCfgError
        probe = HuaweiWebClient(self.host, logger=self.log)
        try:
            probe.login(*self._web_creds(recipe))
            state, detail = probe.aliveness()
            # v0.16.4 — snapshot the modem's live WAN/LAN-mode state so the
            # plan can dedupe (edit an existing WAN instead of duplicating it)
            try:
                self.web_existing_wans = probe.read_wan_list()
                self.web_lanmode = probe.read_lanmode()
            except Exception:  # noqa: BLE001 — plan-time snapshot is best-effort
                self.web_existing_wans = None
                self.web_lanmode = None
        except WebCfgError as e:
            state, detail = "dead", str(e)[:160]
        if state == "dead":
            # v0.16.8 — the dead-web FIELD MODE: never a bare dead-end. The
            # telnet audit rides along on the typed error so the GUI can show
            # the operator the modem's real state + the recovery ladder, and
            # arm the auto-completion loop that finishes the apply the moment
            # the web layer is back.
            audit = self._dead_web_audit()
            raise WebLayerDownError(
                "Web write service unreachable ({}): {}".format(
                    detail, WEB_LAYER_DOWN_MSG), audit=audit)
        steps.append("Web write service (set.cgi): alive — object-write apply path ready")
        if getattr(self, "web_existing_wans", None) is not None:
            steps.append("Live WAN list: {} connection(s) on the modem{}".format(
                len(self.web_existing_wans),
                " ({})".format(", ".join(w.get("name") or "?" for w in self.web_existing_wans))
                if self.web_existing_wans else " — none yet"))

        mod = XmlMod().load(base)
        self._verify_mod = mod  # v0.16.4 — kept for the WiFi verify read-back
        changes = mod.set_management_server(recipe)
        steps.extend(changes)
        wans = recipe.get("wans") or []
        if wans:
            steps.extend(mod.apply_wan_recipe(wans))
            # v0.16.4 — new field law (live-calibrated on the real unit):
            # WANs are CREATED through the modem's own addcfg.cgi endpoint
            # (set.cgi only EDITS existing objects) and the port binding only
            # lands after the LAN ports are bound to Layer3 (layer3.asp).
            # Both steps are executed verbatim like the modem's own web UI.
            steps.append("WAN plan: LAN ports bound to Layer3 first, then each "
                         "WAN created via addcfg.cgi with the all-port binding "
                         "(existing WANs are edited in place, never duplicated)")
        for grp in ("voice", "lan", "time", "system"):
            if isinstance(recipe.get(grp), dict) and recipe[grp]:
                ch = getattr(mod, "set_" + grp)(recipe[grp])
                steps.extend(ch or ["{}: nothing to change".format(grp.title())])

        # v0.22.0 — Custom Info از پروفایل: در مسیر web-set درخت push نمی‌شود؛
        # نوشتن آن به پنجرهٔ هویت (Custom Info مستقل) واگذار می‌شود.
        _dev_ci_w = str((recipe.get("device") or {}).get("custom_info") or "").strip()
        if _dev_ci_w:
            steps.append("⚠ Device: Custom Info '{}' NOT applied on this web-set firmware — "
                         "use the identity window's Custom Info box (it works on any model)".format(_dev_ci_w))

        wifi_info = None
        if recipe.get("wifi_apply"):
            import random
            alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            plen = int(recipe.get("wifi_pass_len", 8) or 8)
            ssid = "{}-{}".format(recipe.get("wifi_ssid_prefix", "WiFi"),
                                  "".join(random.choice(alphabet) for _ in range(4)))
            pwd = str(random.randint(1, 9)) + "".join(str(random.randint(0, 9)) for _ in range(plen - 1))
            n, applied = mod.apply_wifi([{"ssid": ssid, "pass": pwd}])
            if n:
                wifi_info = applied
                steps.append("WiFi: band ath0 planned (SSID {} — WPA2/11i)".format(ssid))
            else:
                steps.append("⚠ WiFi: the baseline tree has no WLAN block — skipped")

        plan = self._web_plan_from_recipe(recipe, mod)
        self.web_plan = plan
        self.last_recipe = recipe
        steps.append("Apply plan: {} web set.cgi object-write(s) (executed at the "
                     "flash step), then reboot via the telnet ladder".format(len(plan)))

        return {
            "steps": steps, "info": info, "config_xml": mod.save(),
            "config_gz_path": "", "boardinfo_path": "", "wifi": wifi_info,
            "base_source": "bundled-baseline", "apply_mode": "web-set",
            "raw_backups": [(backup_path, backup_path)] if backup_path else [],
            "pre_wans": mod.list_wans(), "pre_tr069": mod.get_management_server(),
        }

    def _web_plan_from_recipe(self, recipe, mod):
        """Translate the canonical recipe into set.cgi object writes.

        Object paths follow the live device (wlan.asp/voipinterface.asp/
        e8c_tr069.asp render exactly these domains). Empty values keep the
        modem's current setting — same rule as everywhere else."""
        plan = []

        def num(v):
            return v if v not in (None, "") else None

        # TR-069
        tr = {}
        for key, attr in (("acs_enable", "EnableCWMP"), ("acs_url", "URL"),
                          ("acs_user", "Username"), ("acs_pass", "Password"),
                          ("cr_user", "ConnectionRequestUsername"),
                          ("cr_pass", "ConnectionRequestPassword"),
                          ("inform_interval", "PeriodicInformInterval")):
            v = recipe.get(key)
            if v not in (None, ""):
                tr[attr] = str(v)
        if tr:
            # v0.15.1 — field-proven: this firmware's set.cgi REJECTS the raw
            # data-model attr `EnableCWMP` (ErrCode 0xf720003a, unknown
            # parameter); the modem's own web form only sends
            # PeriodicInformEnable. Translate once and DROP EnableCWMP
            # from the wire plan.
            if "EnableCWMP" in tr:
                tr["PeriodicInformEnable"] = "1" if tr["EnableCWMP"] == "1" else "0"
                del tr["EnableCWMP"]
            plan.append(("InternetGatewayDevice.ManagementServer", tr))

        # Voice (SIP profile 1)
        # v0.15.1 field-proven attr set (live HG8245H): RegistrarServerPort,
        # UserAgentDomain and SIP-level DSCPMark are NOT accepted by this
        # firmware's set.cgi (ErrCode 0xf720003a — unknown parameter), so they
        # are NOT wired on the web path (the XML path keeps them for the
        # tree-apply models). Proxy/secondary-proxy/registrar/period verified.
        voice = recipe.get("voice") or {}
        sip = {}
        for key, attr in (("proxy", "ProxyServer"), ("proxy_port", "ProxyServerPort"),
                          ("registrar", "RegistrarServer"),
                          ("proxy2", "X_HW_SecondaryProxyServer"),
                          ("proxy2_port", "X_HW_SecondaryProxyServerPort"),
                          ("outbound_proxy", "OutboundProxy"),
                          ("outbound_proxy_port", "OutboundProxyPort"),
                          ("reg_period", "RegistrationPeriod")):
            v = voice.get(key)
            if v not in (None, ""):
                sip[attr] = str(v)
        # v0.21.0 — Yara-captured voice defaults (field report 2026-11-25):
        # keys the profile does NOT set are written NEUTRAL (proxy addresses
        # empty, user line 1 disabled) so the modem's leftover Yara voice
        # values cannot survive an apply whose profile never configured them.
        # The neutral writes are OPTIONAL (best-effort): a firmware that
        # rejects empty-value writes must not abort the whole apply.
        neutral_only = not sip
        if str(voice.get("proxy") or "") == "":
            sip["ProxyServer"] = ""
        if str(voice.get("proxy2") or "") == "":
            sip["X_HW_SecondaryProxyServer"] = ""
        if sip:
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.VoiceProfile.1.SIP",
                         sip, neutral_only))
        if str(voice.get("enable") or "") == "":
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.Line.1",
                         {"Enable": "0"}, True))
        line_sip = {}
        for key, attr in (("auth_user", "AuthUserName"), ("auth_pass", "AuthPassword"),
                          ("uri", "URI")):
            v = voice.get(key)
            if v not in (None, ""):
                line_sip[attr] = str(v)
        if line_sip:
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.Line.1.SIP", line_sip))
        if voice.get("phone_number"):
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.Line.1",
                         {"DirectoryNumber": str(voice["phone_number"])}))

        # v0.16.0 — second POTS port (TEL2) on two-port models (HG8245H…).
        # The shared SIP server block above covers both ports; TEL2 only needs
        # its own enable state, directory number and line credentials. The
        # Line.2 writes are OPTIONAL: single-port units / firmware builds that
        # reject the object are skipped with a warning instead of failing the
        # whole apply (the attr set itself is field-probed on the live unit).
        l2en = voice.get("line2_enable")
        l2num = voice.get("phone_number2")
        line2 = {}
        if l2en not in (None, ""):
            line2["Enable"] = "1" if str(l2en) in ("1", "true", "True") else "0"
        if l2num not in (None, ""):
            line2["DirectoryNumber"] = str(l2num)
        if line2:
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.Line.2", line2, True))
        l2sip = {}
        for key, attr in (("auth_user2", "AuthUserName"), ("auth_pass2", "AuthPassword"),
                          ("uri2", "URI")):
            v = voice.get(key)
            if v not in (None, ""):
                l2sip[attr] = str(v)
        if l2sip:
            plan.append(("InternetGatewayDevice.Services.VoiceService.1.Line.2.SIP",
                         l2sip, True))

        # WiFi (single radio ath0)
        if recipe.get("wifi_apply") and self._is_wifi_planned(mod):
            basic = {"Enable": "1"}
            # SSID/pass were generated inside prepare and written into the
            # baseline tree copy (mod) — read them back so the plan matches.
            ssid = self._wifi_attr(mod, "SSID")
            psk = self._wifi_psk(mod)
            if ssid:
                basic["SSID"] = ssid
                basic["BeaconType"] = "11i"
                basic["WPAEncryptionModes"] = "AESEncryption"
                basic["WPAAuthenticationMode"] = "PSKAuthentication"
                basic["IEEE11iEncryptionModes"] = "AESEncryption"
                basic["IEEE11iAuthenticationMode"] = "PSKAuthentication"
                plan.append(("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1", basic))
                if psk:
                    plan.append(("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.PreSharedKey.1",
                                 {"PreSharedKey": psk}))

        # WANs — v0.16.4 field-proven procedure (live HG8245H, 2026-10-13):
        #   1. FIRST bind every LAN port to Layer3 (the modem's own
        #      html/network/layer3.asp write). Until this lands the firmware
        #      silently drops port bindings (IsL3Mode()=="0" disables the
        #      binding checkboxes in the modem's own WAN page too — the
        #      owner's field law for this family).
        #   2. CREATE each new WAN through addcfg.cgi (the modem's own
        #      OnAddApply endpoint — set.cgi answers 0xf710e028 for WAN
        #      creation), with the binding child z=y.X_HW_LANBIND in the
        #      SAME request when the service takes bindings.
        #   3. EXISTING WANs (same service+VLAN+type) are EDITED in place
        #      (set.cgi y/z — the OnEditApply format) instead of duplicated.
        existing = getattr(self, "web_existing_wans", None) or []
        wan_plans = []
        for i, w in enumerate(recipe.get("wans") or [], start=1):
            svc = str(w.get("service") or "").upper()
            if svc not in ("INTERNET", "VOIP", "TR069", "OTHER"):
                continue
            is_ppp = str(w.get("type", "")).lower() in ("ppp", "pppoe")
            vlan_on = str(w.get("vlan_enable", "1")) in ("1", "true", "True")
            vlan = str(w.get("vlan") or "0") if vlan_on else "0"
            # v0.16.5 — the web form only accepts the firmware's own select
            # values; the canonical combined spelling collapses to the
            # owner's law (TR069_VOIP_INTERNET) instead of being dropped.
            svc_list = self.normalize_service_list(
                w.get("ex_service") or svc, svc)
            attrs = self._wan_web_attrs(w, svc)
            bind = {}
            if any(s in svc_list for s in ("INTERNET", "IPTV", "OTHER")):
                bind = self._wan_bind_attrs(w)
            # dedupe — v0.16.4 field fix (live E2E): match on VLAN + PPP/IP
            # kind, NOT the service string. The Yara profile ships WAN1 with
            # the COMBINED service list (TR069_VOIP_IPTV_INTERNET) while the
            # modem's existing WAN renders "INTERNET" — same physical
            # connection, and the edit carries the new service list anyway.
            # Matching by service re-created the WAN and the firmware answered
            # 0xf7301050 (VLAN already in use).
            match = None
            for e in existing:
                if ((e.get("vlan") or "0") == vlan
                        and bool(e.get("ppp")) == is_ppp):
                    match = e
                    break
            if match:
                groups = [("y", match["domain"], attrs)]
                if bind:
                    groups.append(("z", match["domain"] + ".X_HW_LANBIND", bind))
                wan_plans.append((match["domain"], groups, False,
                                  "html/network/confirm_wan_cfg_info.html"))
                self.log("WAN plan: edit existing {} ({} VLAN{})".format(
                    match.get("name") or match["domain"], svc_list, vlan))
            else:
                wan_plans.append({
                    "op": "add-wan",
                    "label": "{} VLAN{}".format(svc_list, vlan),
                    "ppp": is_ppp,
                    "vlan": vlan,
                    "y_attrs": attrs,
                    "z_attrs": bind or None,
                    "request_file": "html/network/confirm_wan_cfg_info.html",
                })
                self.log("WAN plan: create {} via addcfg{} ({})".format(
                    "PPPoE" if is_ppp else "IPoE", "" if is_ppp else "",
                    "with all-port binding" if bind else "no binding"))
        if wan_plans:
            layer3_groups = [
                ("LAN{}".format(n),
                 "InternetGatewayDevice.LANDevice.1.LANEthernetInterfaceConfig.{}".format(n),
                 {"X_HW_L3Enable": "1"})
                for n in range(1, self.WAN_BIND_ETH_NUM + 1)]
            plan.append(("InternetGatewayDevice.LANDevice.1"
                         ".LANEthernetInterfaceConfig (Layer3)",
                         layer3_groups, False, "html/network/layer3.asp"))
            plan.extend(wan_plans)
        return plan

    # the live unit's topology (html/common/topo_info.asp): 4 ethernet ports
    # and 4 WLAN instances — the binding child exposes one Enable bit each.
    WAN_BIND_ETH_NUM = 4
    WAN_BIND_SSID_NUM = 4

    # ------------------------------------------------- service-list law ---
    # v0.16.5 — FIELD REPORT (owner, 2026-10-13): the HG8245H internet WAN
    # registered as plain "INTERNET" ("service type اشتباها internet خالی
    # ثبت شده") while the web-UI law for this family is TR069_VOIP_INTERNET.
    # Live-calibrated root cause: the web addcfg/edit path posts ONE field
    # (X_HW_SERVICELIST) whose value must be one of the modem's own
    # wan_control.html select options — TR069 / INTERNET / TR069_INTERNET /
    # VOIP / TR069_VOIP / VOIP_INTERNET / TR069_VOIP_INTERNET / IPTV / OTHER.
    # The Yara profile's canonical TR069_VOIP_IPTV_INTERNET (the REAL TR-069
    # tree pair — SERVICELIST=INTERNET + ExServiceList=TR069_VOIP_IPTV_
    # INTERNET, ground truth from the Yara-provisioned HG8120C reference
    # config) is NOT a web-UI option on this firmware: the addcfg silently
    # DROPPED it and registered the base INTERNET. The XML/TFTP path (other
    # models) keeps the proven pair — this normalization applies ONLY where
    # the constraint exists: the web form.
    _WEB_SERVICE_TOKENS = ("TR069", "VOIP", "INTERNET", "IPTV", "OTHER")
    _WEB_SERVICE_ORDER = {"TR069": 0, "VOIP": 1, "INTERNET": 2,
                          "IPTV": 3, "OTHER": 4}

    @classmethod
    def normalize_service_list(cls, raw, base=""):
        """Firmware-valid web-UI service list from any profile spelling.

        - unknown tokens are dropped; OTHER stands alone
        - IPTV never combines on the consumer web UI (the select offers it
          standalone only) — combined TR069_VOIP_IPTV_INTERNET collapses to
          the owner's field law: TR069_VOIP_INTERNET
        - remaining tokens are ordered the way the modem's own select
          spells the combos (TR069_VOIP_INTERNET, VOIP_INTERNET, …)
        - nothing usable → fall back to the base service (and INTERNET as
          the last resort so a routed data WAN never loses its service)"""
        base_toks = [t for t in str(base or "").upper().split("_")
                     if t in cls._WEB_SERVICE_TOKENS]
        toks = [t for t in str(raw or "").upper().split("_")
                if t in cls._WEB_SERVICE_TOKENS]
        if "OTHER" in toks:
            return "OTHER"
        if "IPTV" in toks and len(toks) > 1:
            toks = [t for t in toks if t != "IPTV"]
        if not toks:
            toks = base_toks
        if not toks:
            toks = ["INTERNET"]
        return "_".join(sorted(set(toks),
                               key=lambda t: cls._WEB_SERVICE_ORDER.get(t, 9)))

    @classmethod
    def _wan_bind_attrs(cls, w):
        """X_HW_LANBIND child attributes for one WAN (v0.16.3).

        bind_all → every port + every SSID checked (the owner's Yara rule:
        all 4 LAN ports + the WiFi SSIDs). A specific list ("LAN1,SSID1")
        is passed through; unlisted ports become 0."""
        out = {}
        if w.get("bind_all"):
            for n in range(1, cls.WAN_BIND_ETH_NUM + 1):
                out["Lan{}Enable".format(n)] = "1"
            for n in range(1, cls.WAN_BIND_SSID_NUM + 1):
                out["SSID{}Enable".format(n)] = "1"
            return out
        chosen = set()
        for part in str(w.get("bind", "") or "").replace(" ", "").split(","):
            if part:
                chosen.add(part.upper())
        if not chosen:
            return out
        for n in range(1, cls.WAN_BIND_ETH_NUM + 1):
            out["Lan{}Enable".format(n)] = "1" if "LAN{}".format(n) in chosen else "0"
        for n in range(1, cls.WAN_BIND_SSID_NUM + 1):
            out["SSID{}Enable".format(n)] = "1" if "SSID{}".format(n) in chosen else "0"
        return out

    @classmethod
    def _wan_web_attrs(cls, w, svc):
        """The y-prefix WAN attributes — the modem's own WAN page field set
        (FillSysForm, live-captured), filled from the canonical recipe.

        v0.16.5 — X_HW_SERVICELIST is normalized to a firmware-valid web-UI
        value (the profile's canonical TR069_VOIP_IPTV_INTERNET collapses to
        TR069_VOIP_INTERNET — the owner's field law; the firmware otherwise
        silently registers plain INTERNET). NATEnabled now follows the
        recipe's nat flag (the reference Yara-provisioned modem carries
        NATEnabled=1 on BOTH WANs; the old code wrongly posted nat_type
        here, disabling NAT on the internet WAN)."""
        svc_list = cls.normalize_service_list(
            w.get("ex_service") or svc or "", svc or "")
        protocol = str(w.get("protocol") or "ipv4").lower()
        is_ppp = str(w.get("type", "")).lower() in ("ppp", "pppoe")
        vlan_on = str(w.get("vlan_enable", "1")) in ("1", "true", "True")
        if "nat" in w:
            nat = "0" if str(w.get("nat")).strip() in (
                "0", "", "false", "False", "None") else "1"
        else:
            # legacy recipes without the nat flag: routed data/voice WANs
            # are NAT'd (the UI's IPv4NatSwitch defaults to checked; live
            # reference: NATEnabled=1 on both Yara WANs); management-only
            # service lists stay off.
            nat = "0" if svc_list in ("TR069", "OTHER", "IPTV") else "1"
        attrs = {
            "Enable": "1" if str(w.get("enable", "1")) in ("1", "true", "True") else "0",
            "X_HW_IPv4Enable": "0" if protocol == "ipv6" else "1",
            "X_HW_IPv6Enable": "1" if protocol in ("ipv6", "both") else "0",
            "X_HW_IPv6MultiCastVLAN": "4294967295",
            "X_HW_SERVICELIST": svc_list,
            "X_HW_VLAN": str(w.get("vlan") or "0") if vlan_on else "0",
            "X_HW_PRI": str(w.get("pri") or "0"),
            "X_HW_PriPolicy": "Specified",
            "X_HW_DefaultPri": "0",
            "ConnectionType": "IP_Routed",
            "NATEnabled": nat,
            "X_HW_MultiCastVLAN": "4294967295",
            # NOTE: the UI source also posts X_HW_LanDhcpEnable for
            # INTERNET WANs, but the live V3R016 unit REJECTS it
            # (ErrCode 0xf720003a — live-calibrated 2026-10-13), masking
            # the branch-lock answer. Never send it.
        }
        if is_ppp:
            # v0.16.6 — FIELD REPORT (owner): the internet WAN registered with
            # EMPTY username/password. Live proof (HG8245H V3R016C10S138,
            # wan_list.asp): WanPPP arg[14]="" (username), arg[15]=
            # d41d8cd98f00b204e9800998ecf8427e = md5("") — after the fixed
            # write: arg[14]="yaraacs@acs", arg[15]=md5("yaraacs"). Root
            # cause: this method read the legacy user/pass aliases while the
            # canonical recipe keys — the ones the Yara profile, the plugin
            # editor, the batch sheets and the XML/TFTP path (xmlmod.py)
            # have ALWAYS carried — are ppp_user/ppp_pass. The firmware-true
            # format is plaintext (the modem's own wan_control.html:
            # Form.addParameter('Username', Wan.UserName) / ('Password',
            # Wan.Password) — no hashing on the wire; the modem renders
            # md5(Password) in its own list read-back).
            user = w.get("ppp_user") or w.get("user")
            pwd = w.get("ppp_pass") or w.get("pass")
            if user:
                attrs["Username"] = str(user)
            if pwd:
                attrs["Password"] = str(pwd)
            attrs["ConnectionTrigger"] = "AlwaysOn"
            attrs["DNSEnabled"] = "1"
            attrs["DNSOverrideAllowed"] = "1"
            attrs["MaxMRUSize"] = str(w.get("mru") or "1492")
        else:
            attrs["AddressingType"] = str(w.get("addressing") or "DHCP").upper()
            attrs["DNSEnabled"] = "1"
            attrs["DNSOverrideAllowed"] = "1"
            attrs["MaxMTUSize"] = str(w.get("mtu") or "1500")
            if str(w.get("vendor_id", "") or ""):
                attrs["X_HW_VenderClassID"] = str(w["vendor_id"])
        return attrs

    @staticmethod
    def _is_wifi_planned(mod):
        try:
            return mod.has_wifi()
        except Exception:
            return False

    @staticmethod
    def _wifi_attr(mod, attr):
        try:
            for inst in mod.root.iter("WLANConfigurationInstance"):
                if attr in inst.attrib:
                    return inst.get(attr)
        except Exception:
            pass
        return None

    @staticmethod
    def _wifi_psk(mod):
        try:
            for psk in mod.root.iter("PreSharedKeyInstance"):
                if "PreSharedKey" in psk.attrib:
                    return psk.get("PreSharedKey")
        except Exception:
            pass
        return None

    def prepare(self, recipe, wp_ip=None, work_dir=None):
        if work_dir is None:
            import tempfile
            work_dir = tempfile.mkdtemp(prefix="cfg-")
        wp_ip = self.resolve_wp_ip(wp_ip)
        steps = []
        info = self.detect()
        steps.append("Model detected: {} / {}".format(info["model"], info["sw"]))

        if self._is_web_set_model(info.get("model", "")) or self._is_web_set_model(
                (self.model or {}).get("base_model", "")):
            return self._prepare_web_set(recipe, info, wp_ip, work_dir)

        t = self._open(shell=True)
        self.ensure_config_partition(t)
        # v0.7.5 — RAW backup of both config files FIRST (format-agnostic;
        # even native/encrypted files are kept — the device re-loads its own
        # native format, so a raw copy is a valid restore point).
        pulls = self._pull_both_configs(t, wp_ip, work_dir)

        xml = None
        base_source = ""
        # the FIRST successful raw pull is the original as-on-flash backup
        # (byte-for-byte restore point, whatever format it is)
        gz_path = pulls[0][1] if pulls else ""
        for flash_file, raw_path, raw in pulls:
            try:
                xml = self._load_tree_from_raw(raw, flash_file)
                base_source = flash_file
                break
            except NativeConfigError as e:
                steps.append("⚠ " + str(e))
            except EngineError as e:
                steps.append("⚠ {}".format(e))

        if xml is None:
            bl = self._load_baseline((self.model or {}).get("base_model", "") or info.get("model", ""))
            if not bl:
                raise EngineError(
                    "Both config files are in the device's native encrypted format and no bundled "
                    "baseline was found — raw backups are saved; get the latest app from Releases to fix this")
            xml = bl
            base_source = "bundled-baseline"
            steps.append(
                "ℹ Both config files are in the device's own native encrypted format (auto-rewritten "
                "after boot) — continuing with the bundled baseline tree of this exact device; raw backups "
                "were saved and after this apply the config-read path self-heals (the bak file becomes gzip again)")
        else:
            steps.append("Config tree loaded from {} ({} bytes)".format(base_source, len(xml)))
        steps.append("Raw backup of the config files saved ({})".format(
            ", ".join(os.path.basename(p) for _, p, _ in pulls) or "—"))

        # boardinfo backup
        board_path = "{}/boardinfo-{}.bin".format(work_dir, int(time.time()))
        try:
            self._pull_via(t, "/mnt/jffs2/hw_boardinfo", board_path, wp_ip)
            steps.append("hw_boardinfo backup pulled")
        except EngineError as e:
            board_path = ""
            steps.append("boardinfo failed (non-critical): {}".format(e))

        mod = XmlMod().load(xml)
        changes = mod.set_management_server(recipe)
        steps.extend(changes)

        wans = recipe.get("wans") or []
        if wans:
            steps.extend(mod.apply_wan_recipe(wans))

        # v0.12.0 — full admin-panel groups (voice/lan/time/system): applied only
        # when the profile defines them; empty fields keep the modem's current value.
        # v0.16.1 — a group whose values are ALL empty strings is treated as
        # "cleared in the profile" = do not touch this group at all ("0" is an
        # explicit value and is still written). Field report (owner): the Yara
        # default profile must never configure the phone line — a cleared voice
        # section must leave the modem's voice settings exactly as they are.
        for grp in ("voice", "lan", "time", "system"):
            grp_data = recipe.get(grp)
            if not isinstance(grp_data, dict) or not grp_data:
                continue
            if group_is_cleared(grp_data):
                steps.append("{}: cleared in the profile — left untouched".format(grp.title()))
                continue
            changes = getattr(mod, "set_" + grp)(grp_data)
            if changes:
                steps.extend(changes)
            else:
                steps.append("{}: nothing to change (empty/unsupported fields)".format(grp.title()))

        # v0.22.0 — Custom Info از پروفایل (گروه device؛ پیشفرض TPPTC): روی
        # درختِ اعمالی نوشته می‌شود و بعد از ریبوت در Device Information دیده
        # می‌شود. خالی = دست‌نخورد (same rule as everywhere).
        _dev_ci = str((recipe.get("device") or {}).get("custom_info") or "").strip()
        if _dev_ci:
            if len(_dev_ci) > self.CUSTOM_INFO_MAX:
                raise EngineError(
                    "custom info from the profile is too long ({} > {} characters)".format(
                        len(_dev_ci), self.CUSTOM_INFO_MAX))
            steps.extend(mod.set_device_custom_info(_dev_ci))

        # v0.21.0 — Yara-captured voice defaults (field report 2026-11-25):
        # voice keys the profile does not set land FACTORY-NEUTRAL on the
        # pushed tree — proxy addresses empty and the SIP user line disabled —
        # not the baseline's captured 10.123.101.84/79 + enabled line.
        steps.extend(mod.neutralize_captured_voice(recipe.get("voice") or {}))

        wifi_info = None
        if recipe.get("wifi_apply"):
            if mod.has_wifi():
                import random
                alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
                plen = int(recipe.get("wifi_pass_len", 8))
                bands = []
                for _ in range(2):
                    ssid = "{}-{}".format(recipe.get("wifi_ssid_prefix", "WiFi"),
                                          "".join(random.choice(alphabet) for _ in range(4)))
                    pwd = str(random.randint(1, 9)) + "".join(str(random.randint(0, 9)) for _ in range(plen - 1))
                    bands.append({"ssid": ssid, "pass": pwd})
                n, applied = mod.apply_wifi(bands)
                if n:
                    wifi_info = applied
                    steps.append("WiFi: {} bands configured".format(n))
            else:
                steps.append("This modem has no WiFi — WiFi step skipped")

        new_xml = mod.save()
        new_gz = "{}/new-{}.xml.gz".format(work_dir, int(time.time()))
        with open(new_gz, "wb") as f:
            f.write(gzip.compress(new_xml.encode("utf-8")))
        steps.extend(["Modem-internal backup: hw_ctree.xml → hw_ctree_cfg_bak.gz"])

        # stage: push new config to modem + replace + sync + validate
        self._tftp_round(t, "send", new_gz, wp_ip, "push",
                         lambda r: "tftp -g -l /var/cfg_new.xml.gz -r {} {} {}".format(r, wp_ip, self.tftp_port))
        t.run("cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz")
        t.run("cp /var/cfg_new.xml.gz /mnt/jffs2/hw_ctree.xml")
        t.run("sync")
        validate = t.run("zcat /mnt/jffs2/hw_ctree.xml > /var/vchk.xml && wc -c /var/vchk.xml")
        steps.append("On-flash validation: OK" if re.search(r"\d{5,7}\s+/var", validate) else "Validation unclear: " + validate)
        t.close()

        return {
            "steps": steps, "info": info, "config_xml": xml, "config_gz_path": gz_path,
            "boardinfo_path": board_path, "wifi": wifi_info, "base_source": base_source,
            "raw_backups": [(ff, rp) for ff, rp, _ in pulls],
            "pre_wans": mod.list_wans(), "pre_tr069": mod.get_management_server(),
        }

    # ---------- web-set apply (v0.15.0) ----------
    def _apply_web_plan(self, plan):
        """Execute the set.cgi object writes prepared in prepare().

        v0.16.0 field semantics (live HG8245H, ErrCode-calibrated): set.cgi
        validates each write against the FORM of its RequestFile page. While
        the V3R016 dynamic render layer is down (warm-reboot side effect),
        only the reset.asp-backed objects (ManagementServer, VoiceProfile
        SIP) are accepted; WAN/Line/WLAN pages answer 0x1 / 0xf710e028 and
        come back after a COLD power-cycle (or the ACS re-provisions the
        WANs on first Inform anyway). So:
          * ManagementServer writes are MANDATORY — a rejection aborts.
          * every other object is best-effort: a rejection is logged as a
            clear warning, counted, and the plan continues. The verify step
            (CLI + web reads) shows the operator what actually landed.

        v0.16.4 — plan entries may be dicts {"op": "add-wan", ...}: WAN
        creation goes through the modem's OWN addcfg.cgi endpoint (field-
        proven live; set.cgi cannot create WANs) and is MANDATORY — a failed
        creation fails the apply, because the verify step now checks the
        live WAN list against the recipe."""
        from .webcfg import HuaweiWebClient, WebCfgError
        web = HuaweiWebClient(self.host, logger=self.log)
        web_user, web_pass = self._web_creds(getattr(self, "last_recipe", {}) or {})
        try:
            web.login(web_user, web_pass)
        except WebCfgError as e:
            raise EngineError("web login failed — the write path for this model "
                              "needs the modem's web UI: {}".format(e))
        done = 0
        skipped = 0
        for entry in plan:
            # ---- v0.16.4 — WAN creation via addcfg.cgi (mandatory) ----
            if isinstance(entry, dict) and entry.get("op") == "add-wan":
                label = entry.get("label") or "WAN"
                try:
                    web.add_wan(bool(entry.get("ppp")), entry.get("y_attrs") or {},
                                entry.get("z_attrs"),
                                request_file=entry.get("request_file")
                                or "html/network/confirm_wan_cfg_info.html")
                    done += 1
                    self.log("created WAN {} via addcfg{}".format(
                        label, " with all-port binding"
                        if entry.get("z_attrs") else ""))
                    continue
                except WebCfgError as e:
                    if "HTTP 404" in str(e):
                        raise EngineError("apply failed creating WAN {} after {} "
                                          "object(s): set.cgi family is gone — "
                                          "{}".format(label, done, WEB_LAYER_DOWN_MSG))
                    # v0.16.5 — self-heal (field report: "the program errors
                    # and does not apply"): 0xf7301050 = the VLAN is already
                    # taken by an existing WAN (stale dedupe snapshot, an
                    # ISP-provisioned WAN, or a previous partial run). Edit
                    # that WAN in place instead of failing the whole apply.
                    if "0xf7301050" in str(e) and entry.get("vlan") is not None:
                        self.log("WAN {}: VLAN{} already taken — locating the "
                                 "existing WAN to edit it in place".format(
                                     label, entry.get("vlan")))
                        try:
                            live = web.read_wan_list()
                        except WebCfgError as e2:
                            raise EngineError(
                                "apply failed creating WAN {}: {} (and the "
                                "live WAN list is unreadable: {})".format(
                                    label, e, e2))
                        is_ppp = bool(entry.get("ppp"))
                        vlan = str(entry.get("vlan") or "0")
                        match = next(
                            (x for x in live
                             if (x.get("vlan") or "0") == vlan
                             and bool(x.get("ppp")) == is_ppp), None)
                        if match:
                            groups = [("y", match["domain"],
                                       entry.get("y_attrs") or {})]
                            if entry.get("z_attrs"):
                                groups.append(
                                    ("z", match["domain"] + ".X_HW_LANBIND",
                                     entry["z_attrs"]))
                            web.set_objects(
                                groups,
                                request_file=entry.get("request_file")
                                or "html/network/confirm_wan_cfg_info.html")
                            done += 1
                            self.log("edited existing {} instead (VLAN{} {} — "
                                     "the verify step confirms the service "
                                     "list)".format(
                                         match.get("name") or match["domain"],
                                         vlan, "PPPoE" if is_ppp else "IPoE"))
                            continue
                        raise EngineError(
                            "apply failed creating WAN {}: the modem reports "
                            "VLAN{} as taken but no matching {} WAN answers "
                            "on the list — re-arm and retry".format(
                                label, vlan,
                                "PPPoE" if is_ppp else "IPoE"))
                    raise EngineError("apply failed creating WAN {}: {}".format(
                        label, e))
                continue
            optional = False
            request_file = "html/management/reset.asp"
            if len(entry) >= 4 and isinstance(entry[1], (list, tuple)):
                # v0.16.3 — group entry: (label, [(prefix, obj, attrs)…],
                # optional, request_file) — the modem web UI's multi-object
                # WAN flow (y=WAN + z=WAN.X_HW_LANBIND binding child) and the
                # v0.16.4 Layer3 write (LAN1..4 = the four port objects).
                obj, groups, optional, request_file = entry[0], entry[1], bool(entry[2]), entry[3]
            else:
                obj, attrs = entry[0], entry[1]
                optional = bool(entry[2]) if len(entry) > 2 else False
                groups = [("x", obj, attrs)]
            try:
                web.set_objects(groups, request_file=request_file)
                done += 1
                bound = sum(1 for p, _, _ in groups if p == "z")
                l3 = sum(1 for p, _, _ in groups if p.startswith("LAN"))
                self.log("set {} ({} object(s){}{})".format(
                    obj, len(groups),
                    " + all-port binding (4 LAN + SSIDs)" if bound else "",
                    " + Layer3 for {} port(s)".format(l3) if l3 else ""))
            except WebCfgError as e:
                # v0.16.2 — HTTP 404 = the whole write service is gone (warm
                # reboot dropped the dynamic layer). One actionable message
                # instead of a raw status code (field report 2026-10-12).
                if "HTTP 404" in str(e):
                    raise EngineError("apply failed at {} after {} object(s): "
                                      "set.cgi is gone — {}".format(
                                          obj, done, WEB_LAYER_DOWN_MSG))
                if optional or "ManagementServer" not in str(obj):
                    skipped += 1
                    # v0.16.4 — the WANConnectionDevice "locked" wording is
                    # retired: live calibration proved the branch accepts
                    # writes through the right endpoints (addcfg for create,
                    # set.cgi y/z for edit AFTER the Layer3 write). A residual
                    # rejection here is a real per-unit quirk — say it plain.
                    self.log("⚠ {} not accepted by this unit — skipped (best-effort "
                             "write; {}the verify step / the Yara ACS covers it)".format(
                                 obj, "optional, " if optional else ""))
                    continue
                raise EngineError("apply failed at {} after {} object(s): {}".format(
                    obj, done, e))
        self.log("web apply complete: {}/{} object(s){}".format(
            done, len(plan), ", {} optional skipped".format(skipped) if skipped else ""))

    # ---------- flash ----------
    def _port_open(self, port=23, timeout=2.0):
        try:
            s = socket.create_connection((self.host, port), timeout=timeout)
            s.close()
            return True
        except OSError:
            return False

    def flash(self):
        """Send the reboot command and CONFIRM the modem actually goes down.

        v0.12.0 — field findings on the ZG1200-E1 (reproduced live through the
        bridge): /sbin/reboot is a shell script (umount jffs2 → killall -12
        ctrg_m → busybox reboot -f) that is SWALLOWED when /mnt/jffs2 is not
        mounted (the provision daemon unmounts it after boot) — the modem
        stayed up through `reboot`, `reboot` again AND `reboot -f`.
        The reliable OEM path is the CLI command `reset` ("reset -- reset
        board") at the SU_WAP> prompt — port drops in ~6s, boot ~57s.
        Ladder: shell `reboot` → CLI `reset` → `busybox reboot -f`.
        Raises a clear error only after the modem refused to go down thrice."""
        # v0.15.0 — whitelisted-shell models: apply the planned settings
        # object-by-object through the web set.cgi API, THEN reboot.
        if getattr(self, "web_plan", None):
            self._apply_web_plan(self.web_plan)
            # v0.15.1 — field-proven on the live HG8245H: set.cgi writes take
            # effect IMMEDIATELY and persist through boot (WiFi SSID/PSK were
            # verified live after a reboot). A WARM REBOOT on this firmware
            # DROPS the web dynamic layer — every .asp but login 404s until a
            # COLD power-cycle (the same warm-reboot behaviour, not the old
            # cfgfileupload test, explains the original web outage). So the
            # web-set path is apply-only: no reboot, nothing to wait for.
            self.log("web apply complete — settings are LIVE and persisted; "
                     "no reboot performed (a warm reboot would drop this "
                     "firmware's web UI until a cold power-cycle)")
            return

        ladder = (
            ("reboot (shell script)", self._reboot_shell),
            ("reset (SU_WAP CLI — OEM board restart)", self._reboot_cli),
            ("busybox reboot -f", self._reboot_force),
        )
        for i, (label, fn) in enumerate(ladder):
            try:
                fn()
                self.log("reboot command sent — modem will restart (usually 1–4 minutes)")
            except (TelnetError, EngineError) as e:
                self.log("⚠ telnet for the reboot attempt {} ({}) failed: {}".format(i + 1, label, e))
                if i == len(ladder) - 1:
                    raise
                time.sleep(8)
                continue
            deadline = time.time() + self.reboot_confirm_s
            while time.time() < deadline:
                time.sleep(self.reboot_poll_s)
                if not self._port_open(self.telnet_port, 2.0):
                    return True  # modem is going down — wait_for_reboot takes over
            if i < len(ladder) - 1:
                self.log("⚠ modem stayed up after {} — escalating ({})".format(label, ladder[i + 1][0]))
        raise EngineError("the modem did not restart after three reboot attempts — power-cycle it manually")

    def _reboot_shell(self):
        t = self._open(shell=True)
        try:
            t.send_line("reboot")
            try:
                t.read(3.0, 1.0)
            except (TelnetError, OSError):
                pass  # the connection dropping = the modem going down
        finally:
            t.close()

    def _reboot_cli(self):
        """OEM board restart: `reset` at the SU_WAP> prompt (BEFORE `shell`)."""
        t = self._open(shell=False)
        try:
            t.send_line("su")
            time.sleep(2.0)
            try:
                t.read(2.0, 1.0)
            except (TelnetError, OSError):
                pass
            t.send_line("reset")
            try:
                t.read(3.0, 1.0)
            except (TelnetError, OSError):
                pass
        finally:
            t.close()

    def _reboot_force(self):
        t = self._open(shell=True)
        try:
            t.send_line("/bin/busybox reboot -f")
            try:
                t.read(3.0, 1.0)
            except (TelnetError, OSError):
                pass
        finally:
            t.close()

    def wait_for_reboot(self, deadline_s=420, poll_s=10, log_cb=None, progress_cb=None):
        """Wait for the modem to come back after 'reboot'.

        Cheap TCP probe first (2s) so we don't burn the budget on full telnet
        logins while the daemon is still booting. Returns elapsed seconds on
        success, None on timeout. Progress: 62→88 while waiting."""
        log = log_cb or self.log
        t0 = time.time()
        deadline = t0 + deadline_s
        while time.time() < deadline:
            elapsed = int(time.time() - t0)
            log(str(elapsed))
            if progress_cb:
                progress_cb(min(88, 62 + int(26 * elapsed / float(deadline_s))))
            time.sleep(poll_s)
            if not self._port_open(self.telnet_port, 2.0):
                continue
            try:
                self.detect()
                return int(time.time() - t0)
            except Exception:
                continue
        return None

    # ---------- firewall (v0.7.4, Windows best-effort) ----------
    def ensure_firewall_rule(self):
        """Open inbound UDP for the TFTP port via netsh — needs admin, so this is
        best-effort: 'ok' | 'skip' (non-Windows) | 'denied' (no permission)."""
        if os.name != "nt":
            return "skip"
        try:
            import subprocess
            rule = ("advfirewall firewall add rule name=\"Configurator-TFTP-{}\" "
                    "dir=in action=allow protocol=UDP localport={}").format(self.tftp_port, self.tftp_port)
            r = subprocess.run(["netsh"] + rule.split(), capture_output=True, text=True, timeout=20)
            return "ok" if r.returncode == 0 else "denied"
        except Exception:
            return "denied"

    # ---------- verify ----------
    def _verify_web_set(self, recipe=None):
        """v0.16.4 — AUTHORITATIVE verification (the false-success fix).

        The owner's field report: 'the app announces success but NOTHING was
        applied'. The old verify always returned ok=True and the GUI never
        checked it. Now every critical recipe expectation is proven against
        the LIVE modem and ok=False carries the concrete failures:

          * TR-069 URL       — web page read (as before)
          * WAN list         — html/common/wan_list.asp: every recipe WAN
                               (service+VLAN+type) must exist on the modem
          * port binding     — html/common/policyroute_list.asp: a bind_all
                               WAN must carry LAN1..4 (+SSID) in its ports
          * LAN Layer3       — html/common/lanmode_list.asp: all ports = 1
                               when a WAN was planned
          * WiFi SSID/PSK    — CLI reads (independent of the web layer)"""
        recipe = recipe or getattr(self, "last_recipe", {}) or {}
        report = {"ok": True, "mode": "web-set", "tr069": {}, "wans": [],
                  "wifi": None, "voice": {}, "native_read": True,
                  "checks": {}, "problems": []}
        problems = report["problems"]

        def fail(msg):
            problems.append(msg)

        # ---- CLI reads (WiFi + voice) — independent of the web layer ----
        try:
            t = self._open(shell=False)
            try:
                wlan = t.run("get wlan basic laninst 1 wlaninst 1")
                m = re.search(r"SSID\s*:\s*(\S+)", wlan)
                ch = re.search(r"Channel\s*:\s*(\S+)", wlan)
                std = re.search(r"Standard\s*:\s*(\S+)", wlan)
                en = re.search(r"Enable\s*:\s*(\S+)", wlan)
                if m:
                    report["wifi"] = {"ssid": m.group(1), "channel": ch.group(1) if ch else "",
                                      "standard": std.group(1) if std else "",
                                      "enable": en.group(1) if en else ""}
                # v0.15.1 — `get wlan psk` answers "Command is not existed" at the
                # WAP> prompt; it lives at SU_WAP> (field-proven). Climb the su
                # ladder (challenge-response) just for the masked PSK read.
                try:
                    if t.enter_su(self.creds.get("su_pass", "")):
                        psk = t.run("get wlan psk laninst 1 wlaninst 1 pskinst 1")
                        pm = re.search(r"PSK\s*:\s*(\S+)", psk) or \
                            re.search(r"PreSharedKey\s*[:=]\s*(\S+)", psk)
                        if pm and report.get("wifi"):
                            report["wifi"]["psk_masked"] = pm.group(1)
                except Exception:  # noqa: BLE001 — masked PSK is cosmetic
                    pass
                try:
                    mg = t.run("vspa display mg info")
                    # v0.16.0 — the V3R016 vspa render keeps the CONFIGURED proxy in
                    # `Home DomainName : <ip>` (PriProxy IP shows the runtime
                    # registration state — 255.255.255.255 when the fiber is down).
                    pm2 = re.search(r"Home DomainName\s*:\s*([0-9]{1,3}(?:\.[0-9]{1,3}){3})", mg) or \
                        re.search(r"MediaGatewayAddress|MGCAddress[^\n]*?([0-9]{1,3}(?:\.[0-9]{1,3}){3})", mg)
                    if pm2:
                        report["voice"]["proxy"] = pm2.group(1)
                    # v0.16.0 — physical POTS ports (HG8245H = 2: TEL1+TEL2)
                    report["voice"]["pots_ports"] = len(re.findall(r"Port Number\s*:", mg))
                    report["voice"]["ports"] = re.findall(
                        r"Port Number\s*:\s*(\d+)", mg)
                except Exception:  # noqa: BLE001
                    pass
            finally:
                t.close()
        except Exception as e:  # noqa: BLE001 — CLI dead: only fatal when WiFi was planned
            report["cli_error"] = str(e)[:120]
            if recipe.get("wifi_apply"):
                fail("WiFi cannot be verified (telnet read failed: {})".format(
                    str(e)[:80]))

        # ---- web reads: TR-069 page + WAN list + binding + Layer3 ----
        from .webcfg import HuaweiWebClient, WebCfgError
        live_wans = None
        binds = None
        lanmode = None
        try:
            web = HuaweiWebClient(self.host, logger=self.log)
            web_user, web_pass = self._web_creds(recipe)
            web.login(web_user, web_pass)
            tr = web.page("/html/network/e8c_tr069.asp")
            mu, mi = None, None
            # v0.15.1 — the REAL V3R016 page keeps the CWMP state in a JS array:
            #   new stCWMP("InternetGatewayDevice.ManagementServer","1","43200","",
            #              "http://acs","cpe",...) — fields are [domain, Enable,
            #   Interval, Time, URL, Username, Password, CntReqName, ...].
            # The old input-based regexes never matched this markup (field bug).
            mst = re.search(r'"InternetGatewayDevice\.ManagementServer"[^\n]{0,500}', tr)
            if mst:
                f = re.findall(r'"([^"]*)"', mst.group(0))
                if len(f) >= 5 and re.match(r"[a-z]+://", f[4] or ""):
                    mu = f[4]
                if len(f) >= 3 and (f[2] or "").isdigit():
                    mi = f[2]
            if not mu:
                mu = re.search(r"URL\s*[^\w]*([a-z]+://[^\s\"'<>]+)", tr)
                mu = mu.group(1) if mu else None
            if not mi:
                mi = re.search(r"PeriodicInformInterval[^,;\n]{0,60}?(\d{2,5})", tr)
                mi = mi.group(1) if mi else None
            if mu:
                report["tr069"]["URL"] = mu
            if mi:
                report["tr069"]["PeriodicInformInterval"] = mi
            # v0.16.4 — the decisive reads
            live_wans = web.read_wan_list()
            binds = web.read_bind_list()
            lanmode = web.read_lanmode()
        except Exception as e:  # noqa: BLE001 — web dead: fatal for WAN checks
            report["tr069"]["note"] = "web read unavailable: {}".format(str(e)[:100])
            if recipe.get("wans"):
                fail("WAN verification impossible — the modem's web layer did "
                     "not answer ({})".format(str(e)[:80]))

        # ---- TR-069 check ----
        url = report["tr069"].get("URL") or ""
        if recipe.get("acs_url"):
            report["url_ok"] = (url == recipe.get("acs_url"))
            if not report["url_ok"]:
                fail("TR-069 URL mismatch — expected {}, modem has {}".format(
                    recipe.get("acs_url"), url or "(empty)"))
        else:
            report["url_ok"] = None

        # ---- WAN checks ----
        recipe_wans = [w for w in (recipe.get("wans") or [])
                       if str(w.get("service") or "").upper() in
                       ("INTERNET", "VOIP", "TR069", "OTHER")]
        report["checks"]["wans_expected"] = len(recipe_wans)
        if live_wans is not None:
            # v0.16.6 — the report carries the live PPP username/last_err
            # too (the operator's log then shows the credential state
            # without a second read; the verify itself fails above on a
            # mismatch).
            report["wans"] = [{"name": w.get("name"), "service": w.get("service"),
                               "vlan": w.get("vlan"),
                               "username": w.get("username"),
                               "last_err": w.get("last_err")}
                              for w in live_wans]
            for w in recipe_wans:
                svc = str(w.get("ex_service") or w.get("service") or "").upper()
                want_svc = self.normalize_service_list(
                    w.get("ex_service") or w.get("service"), w.get("service"))
                vlan_on = str(w.get("vlan_enable", "1")) in ("1", "true", "True")
                vlan = str(w.get("vlan") or "0") if vlan_on else "0"
                is_ppp = str(w.get("type", "")).lower() in ("ppp", "pppoe")
                # v0.16.4 — match on VLAN + kind (same rule as the plan
                # dedupe): the Yara profile's COMBINED service list
                # (TR069_VOIP_IPTV_INTERNET) renders as "INTERNET"/"VOIP" on
                # the modem; the physical connection is the same.
                hit = next((e for e in live_wans
                            if (e.get("vlan") or "0") == vlan
                            and bool(e.get("ppp")) == is_ppp), None)
                if not hit:
                    fail("WAN missing on the modem: {} VLAN{} ({})".format(
                        svc, vlan, "PPPoE" if is_ppp else "IPoE"))
                    continue
                # v0.16.5 — the SERVICE LIST itself must match the owner's
                # law (field report: the firmware silently registered plain
                # INTERNET when the combined spelling was not a web-UI
                # option — the WAN existed, the binding was fine, yet the
                # connection was wrong). Normalize both sides and compare.
                got_svc = self.normalize_service_list(
                    hit.get("service"), hit.get("service"))
                if got_svc != want_svc:
                    fail("WAN {} (VLAN{}) has service list '{}' — expected "
                         "'{}' (the service type must be corrected on the "
                         "modem)".format(hit.get("name") or hit.get("domain") or "?",
                                         vlan, got_svc, want_svc))
                # v0.16.6 — PPP credentials must be LIVE on the modem (field
                # report: the internet WAN registered with EMPTY username/
                # password because the web path dropped them). The live
                # WanPPP render exposes the username (arg[14], field-proven
                # by the write: md5(password) at arg[15] flipped from
                # md5("") to md5("yaraacs")); an empty or mismatched one is
                # a hard failure — no fake success.
                want_user = str(w.get("ppp_user") or w.get("user") or "").strip()
                if is_ppp and want_user:
                    got_user = str(hit.get("username") or "").strip()
                    if got_user != want_user:
                        fail("WAN {} (VLAN{}) PPP username is '{}' — expected "
                             "'{}' (the PPPoE credentials must be written "
                             "onto the modem; without them the session stays "
                             "down)".format(
                                 hit.get("name") or hit.get("domain") or "?",
                                 vlan, got_user or "(empty)", want_user))
                    if hit.get("last_err") and got_user == want_user:
                        report["checks"].setdefault("ppp_last_err", {})[vlan] = \
                            hit["last_err"]
                # binding check — the owner's field law (all LAN + SSID ticked)
                if w.get("bind_all"):
                    name = hit.get("name") or ""
                    # the policy-route render keys the bind table by wan<N>
                    # (N = the WANConnectionDevice instance in the domain)
                    m = re.search(r"WANConnectionDevice\.(\d+)", hit.get("domain") or "")
                    key = "wan{}".format(m.group(1)) if m else ""
                    bind_entry = next((b for b in (binds or [])
                                       if b.get("wan") == key), None)
                    ports = set(bind_entry.get("ports") or []) if bind_entry else set()
                    need = {"LAN{}".format(n) for n in range(1, self.WAN_BIND_ETH_NUM + 1)}
                    missing = sorted(need - ports)
                    if missing:
                        fail("WAN {} is not bound to port(s): {} — the Layer3 "
                             "bind must land first".format(name or key,
                                                           ", ".join(missing)))
                    else:
                        report["checks"]["binding"] = {"wan": key,
                                                       "ports": sorted(ports)}
        elif recipe_wans:
            pass  # already failed above (web read unavailable)

        # ---- Layer3 check ----
        if recipe_wans and lanmode is not None:
            report["checks"]["lanmode"] = lanmode
            bad = [n for n, v in lanmode.items() if v != "1"]
            if bad:
                fail("LAN port(s) {} are still in Layer2 mode — the WAN binding "
                     "cannot take".format(", ".join(str(b) for b in bad)))

        # ---- WiFi check ----
        if recipe.get("wifi_apply"):
            planned = None
            try:
                for inst in self._last_mod().root.iter("WLANConfigurationInstance"):
                    if "SSID" in inst.attrib:
                        planned = inst.get("SSID")
                        break
            except Exception:  # noqa: BLE001
                planned = None
            live_ssid = (report.get("wifi") or {}).get("ssid")
            if planned and live_ssid and planned != live_ssid:
                fail("WiFi SSID mismatch — expected {}, modem has {}".format(
                    planned, live_ssid))
            elif not live_ssid:
                fail("WiFi state could not be read back")

        report["ok"] = not problems
        return report

    def _last_mod(self):
        """The baseline tree copy prepared by the last prepare() call."""
        return getattr(self, "_verify_mod", None) or XmlMod()

    def verify(self, wp_ip=None, work_dir=None, recipe=None):
        wp_ip = self.resolve_wp_ip(wp_ip, announce=False)
        # v0.15.0 — whitelisted-shell models have no readable config file:
        # verify via CLI + web reads instead of the tree comparison.
        if self._is_web_set_model((self.model or {}).get("base_model", "")):
            return self._verify_web_set(recipe)
        try:
            xml, raw, path = self._read_config_xml(wp_ip, work_dir)
        except NativeConfigError:
            # v0.11.0 — on the ZG1200-E1 (and any similar build) the device
            # re-encodes BOTH config files to its private native format at
            # boot, so the post-reboot tree can never be read back. The
            # apply-time on-flash validation already proved the config;
            # degrade to a clear 'accepted, not readable' report instead of
            # failing the whole flow.
            self.log("⚠ config tree is device-native after boot (accepted at "
                     "apply time) — service-level verification only")
            return {"ok": True, "tr069": {}, "url_ok": None, "wans": [],
                    "wifi": None, "native_read": True}
        mod = XmlMod().load(xml)
        tr069 = mod.get_management_server()
        report = {
            "ok": True,
            "tr069": tr069,
            "url_ok": bool(recipe.get("acs_url")) and tr069.get("URL") == recipe.get("acs_url"),
            "wans": mod.list_wans(),
            "wifi": mod.has_wifi(),
        }
        # v0.12.0 — voice/lan summary so the operator sees the new groups applied
        try:
            vpi = mod._real_instance(mod.root, "VoiceProfileInstance")
            if vpi is not None:
                sip = vpi.find("SIP")
                line = mod._real_instance(mod.root, "LineInstance")
                report["voice"] = {
                    "proxy": sip.get("ProxyServer", "") if sip is not None else "",
                    "phone": (line.get("DirectoryNumber", "") if line is not None else ""),
                    "enabled": (line.get("Enable", "") if line is not None else ""),
                }
        except Exception:  # noqa: BLE001 — reporting only
            pass
        try:
            lhcm = mod._real_instance(mod.root, "LANHostConfigManagement")
            if lhcm is not None:
                report["lan"] = {"dhcp": lhcm.get("DHCPServerEnable", "")}
        except Exception:  # noqa: BLE001
            pass
        return report

    # ---------- restore ----------
    def restore(self, gz_path, wp_ip=None, work_dir=None):
        steps = ["Backing up the current state before restore..."]
        self.prepare({
            "acs_enable": False, "wan_internet_enable": False, "wan_voip_enable": False,
            "wan_tr069_enable": False, "wifi_apply": False,
        }, wp_ip, work_dir)
        steps.append("Loading the bundle config and rebooting...")
        self.restore_only(gz_path, wp_ip)
        self.flash()
        return steps

    def restore_only(self, gz_path, wp_ip=None):
        wp_ip = self.resolve_wp_ip(wp_ip, announce=False)
        t = self._open(shell=True)
        self.ensure_config_partition(t)
        self._tftp_round(t, "send", gz_path, wp_ip, "restore",
                         lambda r: "tftp -g -l /var/cfg_restore.xml.gz -r {} {} {}".format(r, wp_ip, self.tftp_port))
        t.run("cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz")
        t.run("cp /var/cfg_restore.xml.gz /mnt/jffs2/hw_ctree.xml")
        t.run("sync")
        t.close()

    def backup_configs_raw(self, wp_ip=None, work_dir=None):
        """v0.21.0 — raw backup of BOTH config files (format-agnostic restore
        point) for callers that replace the whole tree (bundle-model apply:
        the uploaded file becomes the entire config). Returns
        [(flash_file, local_path), …] — whatever transferred."""
        wp_ip = self.resolve_wp_ip(wp_ip)
        if work_dir is None:
            import tempfile
            work_dir = tempfile.mkdtemp(prefix="cfg-")
        t = self._open(shell=True)
        try:
            self.ensure_config_partition(t)
            pulls = self._pull_both_configs(t, wp_ip, work_dir)
        finally:
            t.close()
        return [(ff, rp) for ff, rp, _ in pulls]

    # ---------- firmware backup / restore (v0.10.0) ----------
    # Real HG8120C / V3R018C10S100 layout, captured through the field bridge
    # (2026-10): 17 mtd blocks — startcode, ubifs, reserved, ubootA/B,
    # flash_configA/B, slave_paramA/B, kernelA/B, rootfsA/B, wifi_paramA/B,
    # system_param, file_system. The ACTIVE rootfs is NEVER read/written
    # (the modem hard-hangs mid-dd) — same rule the plugin driver proved.
    FW_SKIP_NAMES = ("ubifs", "file_system", "reserved")

    @staticmethod
    def parse_mtd(text):
        """`cat /proc/mtd` output → [{'dev','name','size'}]. Empty when the
        table is unreadable."""
        parts = []
        for line in (text or "").splitlines():
            m = re.match(r"^(mtd\d+):\s*([0-9a-fA-F]+)\s+\S+\s+\"([^\"]+)\"", line.strip())
            if m:
                parts.append({"dev": m.group(1), "name": m.group(3),
                              "size": int(m.group(2), 16)})
        return parts

    @staticmethod
    def _active_bank(bootstate_text):
        """'display swm bootstate' output → 'a' | 'b' (RunArea 1=A, 2=B)."""
        m = re.search(r"RunArea:\s*(\d)", bootstate_text or "")
        return "b" if (m and m.group(1) == "2") else "a"

    def firmware_partitions(self):
        """Open ONE shell session: bootstate (WAP prompt) + /proc/mtd →
        (backup_list, mtd_txt, active_bank). Backup list = every partition
        except the always-skipped big ones and the ACTIVE rootfs/kernel bank."""
        t = self._open(shell=False)
        try:
            boot_txt = t.run("display swm bootstate")
        except Exception:
            boot_txt = ""
        if not t.enter_shell(self.creds.get("su_pass", "")):
            raise EngineError("enter shell failed (firmware backup)")
        mtd_txt = t.run("cat /proc/mtd")
        t.close()
        parts = self.parse_mtd(mtd_txt)
        if not parts:
            raise EngineError("could not read the partition table (/proc/mtd)")
        active = self._active_bank(boot_txt)
        out = []
        for p in parts:
            name = p["name"].lower()
            if name in self.FW_SKIP_NAMES:
                continue
            if name in ("rootfsa", "kernela") and active == "a":
                continue  # active bank — reading it hangs the modem
            if name in ("rootfsb", "kernelb") and active == "b":
                continue
            out.append(p)
        return out, mtd_txt, active

    def firmware_backup(self, dest_dir, wp_ip=None, progress_cb=None):
        """Dump every safe partition (dd | gzip ON the modem) and TFTP-pull it.

        Returns {'parts': [(dev, name, gz_path)], 'mtd_txt':…, 'bank':…}.
        Transfers can take a few minutes each (rootfs ≈ 28 MB compressed).

        v0.12.0 — ZG1200-E1 field fix: the small param partitions (~248 KB of
        mostly empty flash) compress to well UNDER 1 KB, so the old naive
        'size < 1024 = empty' check aborted the whole backup with 'transfer
        came back empty'. Validation is now format+size aware: gzip magic,
        a sane minimum, and the modem-side `ls -l` size compared EXACTLY
        against the bytes we received."""
        wp_ip = self.resolve_wp_ip(wp_ip, announce=False)
        os.makedirs(dest_dir, exist_ok=True)
        parts, mtd_txt, bank = self.firmware_partitions()
        self.log("firmware backup: {} partition(s), active bank {}".format(len(parts), bank.upper()))
        out = []
        for i, p in enumerate(parts, 1):
            if progress_cb:
                progress_cb(int(100 * (i - 1) / max(1, len(parts))),
                            "partition {} ({})".format(p["dev"], p["name"]))
            gz_path = os.path.join(dest_dir, "fw-{}-{}.gz".format(p["dev"], p["name"]))
            remote = "fwdump{}{}.gz".format(int(time.time() * 1000) % 1000000, i)
            t = self._open(shell=True)
            try:
                self.log("  dd {} → gzip → TFTP ({} of {})".format(p["name"], i, len(parts)))
                t.send_line("dd if=/dev/{} bs=65536 2>/dev/null | gzip > /var/{}.tmp && "
                            "mv /var/{}.tmp /var/{}".format(p["dev"], remote, remote, remote))
                # the dd+gzip can take a while — wait for the prompt to return
                deadline = time.time() + 300
                seen = ""
                while time.time() < deadline:
                    chunk = t.read(5.0, 2.0)
                    seen += chunk
                    if "#" in seen[-8:] or ">" in seen[-8:]:
                        break
                # modem-side ground truth for the validation below (v0.12.0)
                remote_size = -1
                try:
                    ls = t.run("ls -l /var/{}".format(remote), 20)
                    m = re.search(r"\s(\d+)\s+\w+\s+\w+\s+/var/", ls)
                    if m:
                        remote_size = int(m.group(1))
                except Exception:  # noqa: BLE001 — size check is best-effort
                    remote_size = -1
                self._pull_via(t, "/var/{}".format(remote), gz_path, wp_ip)
                t.run("rm -f /var/{}".format(remote))
            finally:
                t.close()
            if not os.path.exists(gz_path):
                raise EngineError("partition {} transfer produced no file — check the TFTP path".format(p["name"]))
            size = os.path.getsize(gz_path)
            with open(gz_path, "rb") as f:
                magic = f.read(2)
            if magic != b"\x1f\x8b":
                raise EngineError("partition {} transfer is not gzip ({} bytes, head invalid)".format(p["name"], size))
            if size < 64:
                raise EngineError("partition {} transfer is implausibly small ({} bytes)".format(p["name"], size))
            if remote_size >= 0 and size != remote_size:
                raise EngineError("partition {} transfer came back INCOMPLETE ({} of {} bytes) — retry the backup".format(
                    p["name"], size, remote_size))
            out.append((p["dev"], p["name"], gz_path))
            self.log("  ✓ {} ({} bytes gz)".format(p["name"], size))
        if progress_cb:
            progress_cb(100, "done")
        return {"parts": out, "mtd_txt": mtd_txt, "bank": bank}

    def firmware_restore(self, plan, wp_ip=None, progress_cb=None):
        """Write partition images back to flash (ADVANCED — bricking risk).

        plan: [{'dev','name','gz_path'}]. SAFETY GATES:
          * refuses to touch the ACTIVE rootfs/kernel bank;
          * refuses ubifs / file_system / reserved / startcode;
          * refuses when the on-device partition table no longer matches.
        Each image is TFTP-pushed, gunzipped on the modem, written with a
        PAGE-SIZE dd and byte-verified with md5sum afterwards.

        v0.12.0 — ZG1200-E1 field findings: (1) the mtd partitions are UBI
        (NAND pages of 2048) and dd with the default 512-byte block dies with
        'Invalid argument' — the page size is now read from
        /sys/class/mtd/mtdX/writesize and used as the dd block size;
        (2) dd exit codes alone prove nothing, so after every write the
        partition md5 is compared against the image we just wrote."""
        wp_ip = self.resolve_wp_ip(wp_ip, announce=False)
        current, mtd_txt, bank = self.firmware_partitions()
        by_name = {p["name"].lower(): p for p in current}
        for item in plan:
            name = (item["name"] or "").lower()
            if name in self.FW_SKIP_NAMES or name == "startcode":
                raise EngineError("refusing to write '{}' — protected partition".format(name))
            if name in ("rootfsa", "kernela") and bank == "a":
                raise EngineError("refusing to write '{}' — the modem runs from bank A".format(name))
            if name in ("rootfsb", "kernelb") and bank == "b":
                raise EngineError("refusing to write '{}' — the modem runs from bank B".format(name))
            if name not in by_name:
                raise EngineError("partition '{}' does not exist on this modem".format(item["name"]))
        for i, item in enumerate(plan, 1):
            if progress_cb:
                progress_cb(int(100 * (i - 1) / max(1, len(plan))), item["name"])
            # local ground truth: md5 of the DECOMPRESSED image we are writing
            import gzip as _gzip
            import hashlib
            with open(item["gz_path"], "rb") as f:
                image = _gzip.decompress(f.read())
            want_md5 = hashlib.md5(image).hexdigest()
            t = self._open(shell=True)
            try:
                remote = "fwrst{}{}.gz".format(int(time.time() * 1000) % 1000000, i)
                self._tftp_round(t, "send", item["gz_path"], wp_ip, "fw-push",
                                 lambda r: "tftp -g -l /var/{} -r {} {} {}".format(remote, r, wp_ip, self.tftp_port))
                dev = by_name[item["name"].lower()]["dev"]
                # page size from the device itself (UBI/NAND needs block-aligned writes)
                bs = "2048"
                try:
                    ws = t.run("cat /sys/class/mtd/{}/writesize 2>/dev/null".format(dev), 15)
                    m = re.search(r"(\d{3,})", ws)
                    if m and int(m.group(1)) >= 512:
                        bs = m.group(1)
                except Exception:  # noqa: BLE001 — fallback stays 2048
                    pass
                self.log("  gunzip + dd (bs={}) → /dev/{} ({})".format(bs, dev, item["name"]))
                t.send_line("gunzip -c /var/{r} > /var/{r}.bin && dd if=/var/{r}.bin of=/dev/{d} "
                            "bs={bs} conv=notrunc 2>&1 && sync && md5sum /dev/{d}".format(r=remote, d=dev, bs=bs))
                deadline = time.time() + 300
                seen = ""
                md5_line = ""
                while time.time() < deadline:
                    chunk = t.read(5.0, 2.0)
                    seen += chunk
                    m = re.search(r"([0-9a-f]{32})\s+/dev/{}\b".format(dev), seen)
                    if m:
                        md5_line = m.group(1)
                    if md5_line and ("#" in seen[-8:] or ">" in seen[-8:]):
                        break
                got_md5 = md5_line.lower()
                self.log("  md5 want {} / got {}".format(want_md5, got_md5 or "(none)"))
                t.run("rm -f /var/{} /var/{}.bin".format(remote, remote))
            finally:
                t.close()
            if not got_md5:
                raise EngineError("partition {} was written but the verification could not be read — check manually before retrying".format(item["name"]))
            if got_md5 != want_md5:
                raise EngineError("partition {} verification FAILED (flash md5 ≠ image md5) — do not reboot; retry the restore or restore this partition again".format(item["name"]))
            self.log("  ✓ {} verified".format(item["name"]))
        if progress_cb:
            progress_cb(100, "done")
        return True

    # ---------- device identity: MAC / ONT serial (v0.18.0) ----------
    # Where the identity lives: /mnt/jffs2/hw_boardinfo — a PLAIN-TEXT file on
    # every V3R017+ family unit (research/nzt8120c/hw_boardinfo,
    # research/hg8585l/hw_boardinfo):
    #   obj 0x2  = GPON ONT SN (raw 16 hex, e.g. 48575443308EF8AD = 'HWTC'…)
    #   obj 0xa  = base/br0 MAC
    #   obj 0xc..0x13 = the 8 sequential LAN/WAN/SSID MACs (FACTORY layout,
    #                   live-calibrated on unit 485754437E3A9A6C, 2026-11-17:
    #                   pool = base+1..base+8 and obj 0x25 = base+9)
    #   obj 0x25 = one more MAC slot (kept in the factory pool relation)
    #   obj 0x3  = GPON auth password (device-encrypted — NEVER touched by the app)
    # The identity is re-loaded from this file at every boot, so rewriting it
    # and rebooting changes what the modem reports to the OLT (ONT
    # authentication) and what LAN/WiFi clients see.
    # HG8245H (V3R016) runs a WHITELISTED shell (no cat/tftp/cp/echo —
    # research/HG8245H-RESEARCH.md §3) and its web API has no identity
    # objects → the file is unreadable/unwritable there: READ-only via the
    # CLI (display sn / ifconfig), WRITE requires Huawei's multicast
    # burning tool.
    BOARDINFO_PATH = "/mnt/jffs2/hw_boardinfo"
    SN_OBJ = "0x00000002"
    MAC_BASE_OBJ = "0x0000000a"
    MAC_POOL_OBJS = ("0x0000000c", "0x0000000d", "0x0000000e", "0x0000000f",
                     "0x00000010", "0x00000011", "0x00000012", "0x00000013")
    MAC_EXTRA_OBJS = ("0x00000025",)
    GPON_PWD_OBJ = "0x00000003"
    IDENTITY_READONLY_MSG = (
        "Identity change is NOT possible from software on this firmware "
        "(HG8245H V3R016 family): the shell is a debug whitelist (no cat/tftp/"
        "cp/echo) and the web API has no identity objects. Reading the current "
        "MAC/ONT-SN still works. Writing needs Huawei's multicast burning tool.")

    @staticmethod
    def _obj_id_of(line):
        m = re.match(r'\s*obj\.id\s*=\s*"(0x[0-9A-Fa-f]{8})"', line or "")
        return m.group(1).lower() if m else None

    @staticmethod
    def parse_boardinfo(text):
        """Parse /mnt/jffs2/hw_boardinfo → {obj_id_lower: value}. Accepts str
        or bytes. Raises EngineError when the payload is not a readable text
        boardinfo."""
        if isinstance(text, (bytes, bytearray)):
            text = bytes(text).decode("utf-8", "replace")
        txt = (text or "").replace("\x00", "")
        out = {}
        for line in txt.splitlines():
            oid = Engine._obj_id_of(line)
            if not oid:
                continue
            m = re.search(r'obj\.value\s*=\s*"([^"]*)"', line)
            if not m:
                continue
            out[oid] = m.group(1)
        if "0x00000002" not in out or "0x0000000a" not in out:
            raise EngineError(
                "hw_boardinfo is not in the expected plain-text obj.id/obj.value "
                "format (native/binary container?) — identity read/write is not "
                "available on this unit")
        return out

    @staticmethod
    def build_boardinfo(orig_text, changes):
        """Rewrite obj.value on EXACTLY the requested obj.id lines; every other
        byte of the file (layout, spacing, unknown objs) is preserved.
        changes: {obj_id: new_value}. Raises EngineError for a missing obj."""
        want = {k.lower(): v for k, v in (changes or {}).items()}
        if not want:
            raise EngineError("build_boardinfo: nothing to change")
        if isinstance(orig_text, (bytes, bytearray)):
            orig_text = bytes(orig_text).decode("utf-8", "replace")
        lines = (orig_text or "").replace("\x00", "").splitlines(True)
        seen = set()
        out = []
        for line in lines:
            oid = Engine._obj_id_of(line)
            if oid and oid in want:
                m = re.match(r'(\s*obj\.id\s*=\s*"0x[0-9A-Fa-f]{8}"\s*;\s*obj\.value\s*=\s*)"[^"]*"(.*$)',
                             line.rstrip("\r\n"))
                if not m:
                    raise EngineError("boardinfo line for {} has an unexpected layout".format(oid))
                nl = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
                out.append('{0}"{1}"{2}{3}'.format(m.group(1), want[oid], m.group(2), nl))
                seen.add(oid)
            else:
                out.append(line)
        missing = sorted(set(want) - seen)
        if missing:
            raise EngineError("boardinfo does not contain obj id(s): {}".format(", ".join(missing)))
        return "".join(out)

    @staticmethod
    def normalize_mac(raw):
        """Accept AA:BB:CC:DD:EE:FF / AA-BB-… / AABBCCDDEEFF / aabb.ccdd.eeff."""
        s = re.sub(r"[^0-9A-Fa-f]", "", str(raw or ""))
        if len(s) != 12 or not re.match(r"^[0-9A-Fa-f]{12}$", s):
            raise EngineError("invalid MAC address '{}' — expected 12 hex digits (AA:BB:CC:DD:EE:FF)".format(raw))
        b = bytes.fromhex(s)
        if b[0] & 1:
            raise EngineError("invalid MAC address '{}' — the broadcast/multicast bit is set".format(raw))
        return ":".join(format(x, "02X") for x in b)

    @staticmethod
    def mac_plus(mac, n):
        b = bytearray(bytes.fromhex(mac.replace(":", "")))
        v = (int.from_bytes(b, "big") + int(n)) & 0xFFFFFFFFFFFF
        nb = v.to_bytes(6, "big")
        return ":".join(format(x, "02X") for x in nb)

    @staticmethod
    def normalize_sn(raw):
        """Normalize a GPON ONT serial to the raw 16-hex form stored in
        hw_boardinfo obj 0x2. Accepts the raw form (485754435E05255F) and the
        vendor form shown on the label / web UI (HWTC5E05255F — 4 letters +
        8 hex)."""
        s = re.sub(r"[\s:.\-]", "", str(raw or "")).upper()
        if re.match(r"^[0-9A-F]{16}$", s):
            return s
        if re.match(r"^[A-Z]{4}[0-9A-F]{8}$", s):
            vendor = "".join(format(ord(c), "02X") for c in s[:4])
            return vendor + s[4:]
        raise EngineError(
            "invalid ONT serial '{}' — expected 16 hex digits (48575443…) or the "
            "vendor form like HWTC5E05255F".format(raw))

    @staticmethod
    def sn_vendor_form(sn_raw):
        """16-hex → 'HWTC…' label form (best effort; non-ASCII bytes kept hex)."""
        try:
            raw = bytes.fromhex(sn_raw)
        except (ValueError, TypeError):
            return sn_raw or ""
        if len(raw) != 8:
            return sn_raw
        head = raw[:4]
        txt = "".join(chr(c) if 0x41 <= c <= 0x5A else "" for c in head)
        return (txt + raw[4:].hex().upper()) if txt else sn_raw

    # v0.19.0 — one-click "valid random" identity values for the identity dialog
    @staticmethod
    def random_sn():
        """A VALID random ONT serial: the real HWTC vendor prefix (48575443
        hex = 'HWTC', the prefix every Huawei GPON label carries) + 8 random
        hex digits. Always passes normalize_sn and the OLT's vendor check."""
        import random
        return "48575443" + "".join(random.choice("0123456789ABCDEF") for _ in range(8))

    @staticmethod
    def random_mac():
        """A VALID random MAC: locally-administered + unicast (bit 1 of the
        first octet set, broadcast/multicast bit clear) — it can never collide
        with an IEEE-registered OUI, yet passes normalize_mac and works on any
        LAN. Used by the identity dialog's random buttons."""
        import random
        first = random.choice(("02", "06", "0A", "0E"))
        rest = ["{:02X}".format(random.randint(0, 255)) for _ in range(5)]
        return ":".join([first] + rest)

    def identity_mode(self, info=None):
        """'full' = boardinfo readable/writable (V3R017+ family),
        'read-only' = whitelisted-shell firmware (HG8245H V3R016 family)."""
        name = (info or {}).get("model") or self.model.get("base_model") or ""
        return "read-only" if self._is_web_set_model(name) else "full"

    def read_identity(self, work_dir=None, info=None):
        """Read the current device identity. Full mode parses the real
        /mnt/jffs2/hw_boardinfo; read-only mode degrades to CLI sources.
        Returns {mode, sn, sn_form, mac, macs, board_sn, cbu_sn, gpon_pwd_set,
        raw_text, raw_path, model, sw}."""
        mode = self.identity_mode(info)
        out = {"mode": mode, "sn": "", "sn_form": "", "mac": "", "macs": [],
               "board_sn": "", "cbu_sn": "", "gpon_pwd_set": False,
               "raw_text": "", "raw_path": "", "model": (info or {}).get("model", ""),
               "sw": (info or {}).get("sw", "")}
        if mode == "read-only":
            self.log("identity: whitelisted-shell firmware — CLI read (no boardinfo access)")
            det = self.detect()
            out.update(sn=det.get("serial", ""), sn_form=self.sn_vendor_form(det.get("serial", "")),
                       model=det.get("model", ""), sw=det.get("sw", ""))
            t = self._open(shell=True)
            try:
                for ifc in ("br0", "wan0"):
                    txt = t.run("ifconfig {}".format(ifc))
                    m = re.search(r"HWaddr\s+([0-9A-Fa-f:]{17})", txt)
                    if m:
                        out["mac"] = self.normalize_mac(m.group(1))
                        out["mac_source"] = "ifconfig {}".format(ifc)
                        break
                else:
                    out["mac_source"] = ""
            finally:
                t.close()
            return out
        t = self._open(shell=True)
        try:
            self.ensure_config_partition(t)
            text = t.run("cat {}".format(self.BOARDINFO_PATH))
        finally:
            t.close()
        objs = self.parse_boardinfo(text)
        sn = (objs.get(self.SN_OBJ) or "").upper()
        out.update(raw_text=text.replace("\r", ""),
                   sn=sn, sn_form=self.sn_vendor_form(sn),
                   mac=(objs.get(self.MAC_BASE_OBJ) or ""),
                   macs=[objs.get(o, "") for o in self.MAC_POOL_OBJS],
                   board_sn=objs.get("0x00000007", ""), cbu_sn=objs.get("0x00000008", ""),
                   gpon_pwd_set=bool(objs.get(self.GPON_PWD_OBJ)),
                   mac_source="hw_boardinfo obj 0xa")
        if work_dir:
            try:
                os.makedirs(work_dir, exist_ok=True)
                path = os.path.join(work_dir, "boardinfo-{}-{}.bin".format(
                    sn or "nosn", int(time.time() * 1000) % 100000000))
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(text.replace("\x00", ""))
                out["raw_path"] = path
            except OSError as e:
                self.log("identity: local boardinfo copy failed (non-critical): {}".format(e))
        return out

    @staticmethod
    def build_identity_changes(current_text, new_sn="", new_mac="", include_pool=True):
        """Build the obj→value change set for the requested SN/MAC.
        MAC scheme (factory layout, live-calibrated on unit
        485754437E3A9A6C via the field bridge): obj 0xa = the new MAC;
        pool 0xc..0x13 = MAC+1..MAC+8; obj 0x25 = MAC+9."""
        changes = {}
        if new_sn:
            changes[Engine.SN_OBJ] = Engine.normalize_sn(new_sn)
        if new_mac:
            mac = Engine.normalize_mac(new_mac)
            changes[Engine.MAC_BASE_OBJ] = mac
            if include_pool:
                have = set()
                try:
                    have = set(Engine.parse_boardinfo(current_text).keys())
                except EngineError:
                    pass  # build_boardinfo will raise the precise error below
                for i, oid in enumerate(Engine.MAC_POOL_OBJS, start=1):
                    if oid in have or not have:
                        changes[oid] = Engine.mac_plus(mac, i)
                for oid in Engine.MAC_EXTRA_OBJS:
                    if oid in have or not have:
                        changes[oid] = Engine.mac_plus(mac, len(Engine.MAC_POOL_OBJS) + 1)
        if not changes:
            raise EngineError("identity: nothing to change — enter an ONT serial and/or a MAC")
        return Engine.build_boardinfo(current_text, changes)

    def write_identity(self, new_text, wp_ip=None, work_dir=None, info=None):
        """Push the rewritten boardinfo to the modem (family TFTP+cp write
        path), verify by TFTP ROUND-TRIP + PC-side md5, sync. NO reboot here —
        the caller runs engine.flash() + wait_for_reboot() then
        verify_identity()."""
        if self.identity_mode(info) == "read-only":
            raise EngineError(self.IDENTITY_READONLY_MSG)
        wp_ip = self.resolve_wp_ip(wp_ip)  # v0.18.1 — None (GUI "auto") never reached _tftp_round before
        import hashlib
        local = os.path.join(work_dir, "boardinfo-new-{}.bin".format(int(time.time() * 1000) % 100000000))
        with open(local, "w", encoding="utf-8", newline="") as f:
            f.write(new_text.replace("\x00", ""))
        want_md5 = hashlib.md5(new_text.replace("\x00", "").encode("utf-8")).hexdigest()

        def _file_md5(path):
            with open(path, "rb") as fh:
                return hashlib.md5(fh.read()).hexdigest()

        t = self._open(shell=True)
        try:
            self.ensure_config_partition(t)
            self._tftp_round(t, "send", local, wp_ip, "identity-push",
                             lambda r: "tftp -g -l /var/hw_boardinfo_new -r {} {} {}".format(
                                 r, wp_ip, self.tftp_port))
            # v0.18.1 — integrity via TFTP round-trip + md5 computed on the PC:
            # this family's busybox has NO md5sum applet (field-proven on the
            # RMD-11H V3R017 2026-11-18 — the old on-modem md5sum check aborted
            # every identity write with "md5sum: not found").
            back_local = os.path.join(work_dir, "boardinfo-rtrip-{}.bin".format(
                int(time.time() * 1000) % 100000000))
            self._tftp_round(t, "recv", back_local, wp_ip, "identity-verify",
                             lambda r: "tftp -p -l /var/hw_boardinfo_new -r {} {} {}".format(
                                 r, wp_ip, self.tftp_port))
            if _file_md5(back_local) != want_md5:
                t.run("rm -f /var/hw_boardinfo_new")
                raise EngineError("pushed boardinfo round-trip md5 mismatch on /var — write aborted (nothing changed on the modem)")
            t.run("cp /var/hw_boardinfo_new {}".format(self.BOARDINFO_PATH))
            t.run("sync")
            flash_local = os.path.join(work_dir, "boardinfo-flash-{}.bin".format(
                int(time.time() * 1000) % 100000000))
            self._tftp_round(t, "recv", flash_local, wp_ip, "identity-flash-verify",
                             lambda r: "tftp -p -l {} -r {} {} {}".format(
                                 self.BOARDINFO_PATH, r, wp_ip, self.tftp_port))
            if _file_md5(flash_local) != want_md5:
                raise EngineError(
                    "on-flash boardinfo md5 mismatch — the write did not stick; "
                    "do NOT reboot, retry the identity apply")
            t.run("rm -f /var/hw_boardinfo_new")
            self.log("identity: boardinfo rewritten + round-trip md5 verified on-flash ({})".format(want_md5[:12]))
            return {"md5": want_md5, "local_path": local}
        finally:
            t.close()

    def verify_identity(self, expect, work_dir=None):
        """Post-reboot truth: re-read the identity from the device and compare
        with what was requested. Returns (ok, detail)."""
        got = self.read_identity(work_dir=work_dir)
        detail = {"mode": got.get("mode"), "sn": got.get("sn"), "mac": got.get("mac")}
        ok = True
        try:
            want_sn = Engine.normalize_sn(expect.get("sn") or "")
        except EngineError:
            want_sn = (expect.get("sn") or "").strip().upper()
        if want_sn:
            ok = ok and got.get("sn", "").upper() == want_sn
            if got.get("mode") == "full":
                try:
                    det = self.detect()
                    if det.get("serial") and det.get("serial", "").upper() != want_sn:
                        ok = False
                        detail["cli_sn"] = det.get("serial")
                except EngineError as e:
                    self.log("identity: CLI cross-check failed (boardinfo is authoritative): {}".format(e))
        try:
            want_mac = Engine.normalize_mac(expect.get("mac") or "")
        except EngineError:
            want_mac = (expect.get("mac") or "").strip().upper()
        if want_mac:
            ok = ok and got.get("mac", "").upper() == want_mac
        return ok, detail

    # ---------- v0.20.0 — Device Info custom text (X_HW_ProductInfo) ----------
    # The web 'Device Information' custom text lives in the config tree as
    #     <X_HW_ProductInfo originalVersion="…" currentVersion="…"
    #      customInfo="COMMON" customInfoDetail="common"/>
    # (exactly one node per tree, every Dopra/HULK2 model of the fleet ships
    # it with the factory value COMMON). Rewriting it is a config-tree write:
    # the same gzip+shell push the profile apply uses, then a reboot — the
    # device loads the tree into memory at boot, so the web page shows the
    # new text only after it.
    CUSTOM_INFO_MAX = 63
    CUSTOM_INFO_DEFAULT = "COMMON"
    CUSTOM_INFO_UNSUPPORTED = (
        "custom info is not supported on this model yet (web-set firmware — "
        "its shell has no readable config file; the write path needs its own "
        "web-set research round)")

    @classmethod
    def _parse_custom_info(cls, xml):
        """(customInfo, customInfoDetail) from the tree's X_HW_ProductInfo
        node, or (None, None) when the node is absent. Attribute values are
        XML-unescaped so the caller always sees the real text."""
        from xml.sax.saxutils import unescape
        m = re.search(r"<X_HW_ProductInfo\b[^>]*>", xml or "")
        if not m:
            return None, None

        def attr(name):
            a = re.search(name + r'="([^"]*)"', m.group(0))
            return unescape(a.group(1), {"&quot;": '"'}) if a else ""
        return attr("customInfo"), attr("customInfoDetail")

    @classmethod
    def _patch_custom_info(cls, xml, text):
        """Rewrite customInfo/customInfoDetail on the single X_HW_ProductInfo
        node. Empty text resets to the factory COMMON/common. Returns
        (new_xml, final_text). Raises EngineError when the node is missing or
        the text exceeds CUSTOM_INFO_MAX."""
        text = " ".join(str(text or "").split())
        if len(text) > cls.CUSTOM_INFO_MAX:
            raise EngineError(
                "custom info text is too long ({} > {} characters)".format(
                    len(text), cls.CUSTOM_INFO_MAX))
        info = text or cls.CUSTOM_INFO_DEFAULT
        detail = info.lower()
        from xml.sax.saxutils import escape
        esc = escape(info, {'"': "&quot;"})
        escd = escape(detail, {'"': "&quot;"})
        m = re.search(r"<X_HW_ProductInfo\b[^>]*>", xml or "")
        if not m:
            raise EngineError("config tree has no X_HW_ProductInfo node — cannot set custom info")
        tag = m.group(0)
        if 'customInfo="' not in tag:
            raise EngineError("X_HW_ProductInfo has no customInfo attribute to patch")
        new_tag = re.sub(r'customInfo="[^"]*"', 'customInfo="{}"'.format(esc), tag)
        new_tag = re.sub(r'customInfoDetail="[^"]*"', 'customInfoDetail="{}"'.format(escd), new_tag)
        if 'customInfoDetail="' not in tag and new_tag == tag:
            raise EngineError("X_HW_ProductInfo has no customInfoDetail attribute to patch")
        return xml[:m.start()] + new_tag + xml[m.end():], info

    def _custominfo_unsupported(self):
        """v0.21.0 — decide the custom-info capability by the DETECTED modem,
        not the model-box pick. Field report 2026-11-25: the app's model list
        lacked RMD-11H entirely, so the default HG8245H pick made EVERY
        custom-info apply abort as 'web-set unsupported' although the
        connected modem is a full-XML unit — the value never changed and the
        modem kept showing COMMON. Only when the modem itself detects as a
        whitelisted-shell build is the feature truly unsupported."""
        if not self._is_web_set_model((self.model or {}).get("base_model", "")):
            return False
        try:
            info = self.detect()
        except Exception:  # noqa: BLE001 — undetectable → trust the model-box pick
            return True
        return self._is_web_set_model(info.get("model", ""))

    def read_custom_info(self, wp_ip=None, work_dir=None, attempts=3):
        """Current Device Info custom text — read from the REAL flash tree
        (never the baseline). Returns {custom_info, detail, raw_path}.
        attempts=1 for best-effort display reads (native-format units fail
        after pulls anyway — retrying only delays the UI); the default 3
        stays for post-reboot verification."""
        if self._custominfo_unsupported():
            raise EngineError(self.CUSTOM_INFO_UNSUPPORTED)
        wp_ip = self.resolve_wp_ip(wp_ip)
        if work_dir is None:
            import tempfile
            work_dir = tempfile.mkdtemp(prefix="cfg-")
        xml, raw, dest = self._read_config_xml(wp_ip, work_dir, attempts=attempts)
        info, detail = self._parse_custom_info(xml)
        if info is None:
            raise EngineError("config tree has no X_HW_ProductInfo node")
        return {"custom_info": info, "detail": detail, "raw_path": dest}

    def set_custom_info(self, text, wp_ip=None, work_dir=None):
        """Change the Device Info custom text: raw backups of both config
        files first → patch X_HW_ProductInfo → gzip push → on-flash
        validation. Does NOT reboot — the caller reboots (flash()) and
        verifies, exactly like the profile-apply and identity flows."""
        if self._custominfo_unsupported():
            raise EngineError(self.CUSTOM_INFO_UNSUPPORTED)
        wp_ip = self.resolve_wp_ip(wp_ip)
        if work_dir is None:
            import tempfile
            work_dir = tempfile.mkdtemp(prefix="cfg-")
        t = self._open(shell=True)
        self.ensure_config_partition(t)
        pulls = self._pull_both_configs(t, wp_ip, work_dir)
        xml = None
        for flash_file, raw_path, raw in pulls:
            try:
                xml = self._load_tree_from_raw(raw, flash_file)
                break
            except EngineError as e:
                self.log("load {} failed (non-critical): {}".format(flash_file, e))
        if xml is None:
            bl = self._load_baseline((self.model or {}).get("base_model", ""))
            if not bl:
                raise EngineError(
                    "config unreadable and no bundled baseline for this model — custom info not set")
            xml = bl
            self.log("ℹ config unreadable (device-native format) — patching the bundled baseline tree")
        new_xml, final_text = self._patch_custom_info(xml, text)
        new_gz = "{}/ci-{}.xml.gz".format(work_dir, int(time.time()))
        with open(new_gz, "wb") as f:
            f.write(gzip.compress(new_xml.encode("utf-8")))
        self._tftp_round(t, "send", new_gz, wp_ip, "push",
                         lambda r: "tftp -g -l /var/ci_new.xml.gz -r {} {} {}".format(
                             r, wp_ip, self.tftp_port))
        t.run("cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz")
        t.run("cp /var/ci_new.xml.gz /mnt/jffs2/hw_ctree.xml")
        t.run("sync")
        validate = t.run("zcat /mnt/jffs2/hw_ctree.xml > /var/vchk.xml && wc -c /var/vchk.xml")
        flash_ok = bool(re.search(r"\d{5,7}\s+/var", validate))
        # v0.20.0 — content check: grep the value back OUT of the on-flash tree
        # (busybox has no md5sum on this family; the size check alone cannot
        # prove WHICH content landed). If the value is not on flash, the
        # caller must not waste a reboot cycle.
        from xml.sax.saxutils import escape
        esc_grep = escape(final_text, {'"': "&quot;"})
        content = t.run("zcat /mnt/jffs2/hw_ctree.xml | grep 'customInfo='")
        content_ok = 'customInfo="{}"'.format(esc_grep) in content
        if not content_ok:
            self.log("on-flash content check: value NOT found ({})".format(content.strip()[:160] or "no match"))
        t.close()
        return {"text": final_text,
                "raw_backups": [(ff, rp) for ff, rp, _ in pulls],
                "flash_validated": flash_ok,
                "flash_content_ok": content_ok}

    def verify_custom_info(self, text, wp_ip=None, work_dir=None):
        """Read the tree back after the reboot and compare customInfo with the
        expected text. On native-format-after-boot builds (ZG1200-E1 law,
        v0.11.0) the tree is not readable post-reboot — degrade to the same
        'accepted at apply time' soft-pass instead of failing."""
        try:
            got = self.read_custom_info(wp_ip=wp_ip, work_dir=work_dir)
        except NativeConfigError:
            self.log("⚠ config tree is device-native after boot — custom info "
                     "accepted at apply time (on-flash validation), not readable back")
            return True, {"custom_info": text, "native_read": True}
        return (str(got.get("custom_info") or "") == str(text)), got


def group_is_cleared(grp_data):
    """v0.16.1 — True when EVERY value of a profile group (voice/lan/time/system)
    is an empty string / None / False. A cleared group means 'do not touch this
    part of the modem at all' ("0" is an explicit value and still applies).
    Field request: the Yara default profile must never configure the phone
    line, and an operator-cleared voice section must leave the modem's voice
    settings exactly as they are."""
    if not isinstance(grp_data, dict) or not grp_data:
        return False
    return all(str(v).strip() == "" or v is None or v is False for v in grp_data.values())


def recipe_from_profile(model, data):
    """Convert a profile's dotted-key data (e.g. 'tr069.enable') to a canonical
    recipe dict, using the model's schema field map. Port of PHP recipe_from_profile."""
    recipe = {}
    schema = model.get("schema") or {}
    groups = schema.get("groups") or []
    data = data or {}
    wans = []
    for g in groups:
        gid = g.get("id", "")
        fmap = g.get("map") or {}
        ftypes = g.get("field_types") or {}
        if gid in ("tr069", "wifi"):
            for fid, recipe_key in fmap.items():
                key = "{}.{}".format(gid, fid)
                if key in data:
                    val = data[key]
                    if ftypes.get(fid) == "bool":
                        val = 1 if str(val) in ("1", "true", "True") else 0
                    elif ftypes.get(fid) == "number":
                        try:
                            val = int(val)
                        except (TypeError, ValueError):
                            try:
                                val = float(val)
                            except (TypeError, ValueError):
                                pass
                    recipe[recipe_key] = val
            continue
        if gid.startswith("wan_") and g.get("service"):
            wan = {"service": g["service"], "type": "ip", "enabled": 0, "nat": 0}
            saw_type = False
            for f in g.get("fields", []):
                fid = f.get("id")
                key = "{}.{}".format(gid, fid)
                if key not in data:
                    continue
                val = data[key]
                if f.get("type") == "bool":
                    val = 1 if str(val) in ("1", "true", "True") else 0
                if fid == "enable":
                    wan["enabled"] = 1 if val else 0
                elif fid == "type":
                    saw_type = True
                    wan["type"] = "ppp" if val == "ppp" else "ip"
                elif fid == "nat":
                    wan["nat"] = 1 if val else 0
                elif fid == "addressing":
                    wan["addressing"] = val
                else:
                    wan[fid] = val
            # v0.10.0 — batch rows may set PPP credentials without the type
            # column; the PPP fields are only meaningful for a PPP WAN.
            if not saw_type and ("ppp_user" in wan or "ppp_pass" in wan):
                wan["type"] = "ppp"
            wans.append(wan)
            continue
        # v0.12.0 — generic mapped groups (voice/lan/time/system): the group's
        # map turns dotted profile keys into a sub-dict of driver-level keys;
        # Engine.prepare hands it to XmlMod.set_voice/set_lan/set_time/set_system.
        if fmap and gid not in ("tr069", "wifi"):
            grp = {}
            for fid, recipe_key in fmap.items():
                key = "{}.{}".format(gid, fid)
                if key not in data:
                    continue
                val = data[key]
                if ftypes.get(fid) == "bool":
                    val = 1 if str(val) in ("1", "true", "True") else 0
                elif ftypes.get(fid) == "number":
                    try:
                        val = int(val)
                    except (TypeError, ValueError):
                        try:
                            val = float(val)
                        except (TypeError, ValueError):
                            pass
                grp[recipe_key] = val
            if grp:
                recipe[gid] = grp
    if wans:
        recipe["wans"] = wans
    return recipe
