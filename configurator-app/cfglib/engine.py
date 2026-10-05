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
  * ensure_firewall_rule() best-effort opens the firewall once before apply."""
import gzip
import os
import re
import socket
import time

from .telnet import TelnetClient, TelnetError
from .tftp import TftpServer
from .xmlmod import XmlMod


class EngineError(Exception):
    pass


def friendly_tftp_error(err_text, port):
    """Turn a raw TFTP failure into an actionable message (v0.7.4)."""
    txt = str(err_text or "")
    if "no request from modem" in txt or not txt:
        return ("TFTP: مودم هیچ درخواستی به PC نفرستاد (UDP پورت {p}) — معمولاً فایروال ویندوز بسته است؛ "
                "برنامه را یک‌بار Run as administrator اجرا کنید یا این قاعده را دستی اضافه کنید: "
                "netsh advfirewall firewall add rule name=\"Configurator TFTP\" dir=in action=allow "
                "protocol=UDP localport={p}").format(p=port)
    if "stalled" in txt:
        return txt + " — انتقال UDP ناپایدار بوده؛ دوباره تلاش کنید"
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

    def log(self, msg):
        if self.log_cb:
            self.log_cb(msg)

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
    def detect(self):
        t = self._open(shell=False)
        info = t.run("display deviceInfo") + "\n" + t.run("display version")
        t.close()
        model = ""
        m = re.search(r"ModelName\s*=\s*(\S+)", info)
        if m:
            model = m.group(1)
        hw = re.search(r"hardware version\s*=\s*(\S+)", info, re.I)
        sw = re.search(r"main software version\s*=\s*(\S+)", info, re.I)
        return {"model": model, "hw": hw.group(1) if hw else "", "sw": sw.group(1) if sw else "", "raw": info}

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

    def _pull_flash_file(self, telnet, flash_file, dest_path, wp_ip):
        self._tftp_round(telnet, "recv", dest_path, wp_ip, "pull",
                         lambda r: "tftp -p -l {} -r {} {} {}".format(flash_file, r, wp_ip, self.tftp_port))

    def _read_config_xml(self, wp_ip, work_dir):
        """Read current config: try hw_ctree.xml, fall back to always-readable hw_ctree_bak.xml."""
        t = self._open(shell=True)
        try:
            for flash_file in ("/mnt/jffs2/hw_ctree.xml", "/mnt/jffs2/hw_ctree_bak.xml"):
                dest = "{}/cfg-read-{}.gz".format(work_dir, int(time.time() * 1000 % 10000000))
                try:
                    self._pull_via(t, flash_file, dest, wp_ip)
                    raw = open(dest, "rb").read()
                    if raw[:2] == b"\x1f\x8b":
                        xml = gzip.decompress(raw).decode("utf-8", "replace")
                        if "<InternetGatewayDevice" in xml:
                            return xml, raw, dest
                except EngineError as e:
                    self.log("pull {} failed: {}".format(flash_file, e))
        finally:
            t.close()
        raise EngineError("config pull failed from both hw_ctree.xml and hw_ctree_bak.xml")

    def _pull_via(self, telnet, flash_file, dest_path, wp_ip):
        self._tftp_round(telnet, "recv", dest_path, wp_ip, "pull",
                         lambda r: "tftp -p -l {} -r {} {} {}".format(flash_file, r, wp_ip, self.tftp_port))

    # ---------- prepare ----------
    def prepare(self, recipe, wp_ip, work_dir):
        steps = []
        info = self.detect()
        steps.append("مدل شناسایی شد: {} / {}".format(info["model"], info["sw"]))

        gz_path = "{}/ctree-{}.xml.gz".format(work_dir, int(time.time()))
        t = self._open(shell=True)
        self._pull_via(t, "/mnt/jffs2/hw_ctree.xml", gz_path, wp_ip)
        try:
            xml = gzip.decompress(open(gz_path, "rb").read()).decode("utf-8", "replace")
            if "<InternetGatewayDevice" not in xml:
                raise EngineError("bad tree from hw_ctree.xml")
        except (OSError, EngineError):
            self.log("hw_ctree.xml unreadable (native format) — using hw_ctree_bak.xml")
            self._pull_via(t, "/mnt/jffs2/hw_ctree_bak.xml", gz_path, wp_ip)
            xml = gzip.decompress(open(gz_path, "rb").read()).decode("utf-8", "replace")
        steps.append("درخت کانفیگ دریافت شد ({} بایت)".format(len(xml)))

        # boardinfo backup
        board_path = "{}/boardinfo-{}.bin".format(work_dir, int(time.time()))
        try:
            self._pull_via(t, "/mnt/jffs2/hw_boardinfo", board_path, wp_ip)
            steps.append("بکاپ hw_boardinfo دریافت شد")
        except EngineError as e:
            board_path = ""
            steps.append("boardinfo ناموفق (غیربحرانی): {}".format(e))

        mod = XmlMod().load(xml)
        changes = mod.set_management_server(recipe)
        steps.extend(changes)

        wans = recipe.get("wans") or []
        if wans:
            steps.extend(mod.apply_wan_recipe(wans))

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
                    steps.append("وایفای {} باند پیکربندی شد".format(n))
            else:
                steps.append("این مودم وایفای ندارد — مرحله وایفای رد شد")

        new_xml = mod.save()
        new_gz = "{}/new-{}.xml.gz".format(work_dir, int(time.time()))
        with open(new_gz, "wb") as f:
            f.write(gzip.compress(new_xml.encode("utf-8")))
        steps.extend(["بکاپ داخلی مودم: hw_ctree.xml → hw_ctree_cfg_bak.gz"])

        # stage: push new config to modem + replace + sync + validate
        self._tftp_round(t, "send", new_gz, wp_ip, "push",
                         lambda r: "tftp -g -l /var/cfg_new.xml.gz -r {} {} {}".format(r, wp_ip, self.tftp_port))
        t.run("cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz")
        t.run("cp /var/cfg_new.xml.gz /mnt/jffs2/hw_ctree.xml")
        t.run("sync")
        validate = t.run("zcat /mnt/jffs2/hw_ctree.xml > /var/vchk.xml && wc -c /var/vchk.xml")
        steps.append("اعتبارسنجی روی فلش: OK" if re.search(r"\d{5,7}\s+/var", validate) else "اعتبارسنجی مبهم: " + validate)
        t.close()

        return {
            "steps": steps, "info": info, "config_xml": xml, "config_gz_path": gz_path,
            "boardinfo_path": board_path, "wifi": wifi_info,
            "pre_wans": mod.list_wans(), "pre_tr069": mod.get_management_server(),
        }

    # ---------- flash ----------
    def flash(self):
        t = self._open(shell=True)
        self.log("reboot command sent — modem will restart (usually 1–4 minutes)")
        t.send_line("reboot")
        t.read(3.0, 1.0)
        t.close()
        return True

    # ---------- reboot wait (v0.7.4) ----------
    def _port_open(self, port=23, timeout=2.0):
        try:
            s = socket.create_connection((self.host, port), timeout=timeout)
            s.close()
            return True
        except OSError:
            return False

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
    def verify(self, wp_ip, work_dir, recipe):
        xml, raw, path = self._read_config_xml(wp_ip, work_dir)
        mod = XmlMod().load(xml)
        tr069 = mod.get_management_server()
        return {
            "ok": True,
            "tr069": tr069,
            "url_ok": bool(recipe.get("acs_url")) and tr069.get("URL") == recipe.get("acs_url"),
            "wans": mod.list_wans(),
            "wifi": mod.has_wifi(),
        }

    # ---------- restore ----------
    def restore(self, gz_path, wp_ip, work_dir):
        steps = ["بکاپ وضعیت فعلی قبل از بازگردانی..."]
        self.prepare({
            "acs_enable": False, "wan_internet_enable": False, "wan_voip_enable": False,
            "wan_tr069_enable": False, "wifi_apply": False,
        }, wp_ip, work_dir)
        steps.append("بارگذاری کانفیگ باندل و ریبوت...")
        self.restore_only(gz_path)
        self.flash()
        return steps

    def restore_only(self, gz_path, wp_ip):
        t = self._open(shell=True)
        self._tftp_round(t, "send", gz_path, wp_ip, "restore",
                         lambda r: "tftp -g -l /var/cfg_restore.xml.gz -r {} {} {}".format(r, wp_ip, self.tftp_port))
        t.run("cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz")
        t.run("cp /var/cfg_restore.xml.gz /mnt/jffs2/hw_ctree.xml")
        t.run("sync")
        t.close()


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
                    wan["type"] = "ppp" if val == "ppp" else "ip"
                elif fid == "nat":
                    wan["nat"] = 1 if val else 0
                elif fid == "addressing":
                    wan["addressing"] = val
                else:
                    wan[fid] = val
            wans.append(wan)
    if wans:
        recipe["wans"] = wans
    return recipe
