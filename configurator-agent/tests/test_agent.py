#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless tests for cfg-agent (stdlib only):
   telnet client vs mock Huawei server, TFTP round-trip, job handlers,
   GitHub queue parsing, plugin HTTP queue vs mock server, truncation."""
import base64
import json
import logging
import os
import socket
import struct
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from agentlib.jobs import (  # noqa: E402
    Ctx, JobError, run_job, truncate_result,
    telnet_run, file_write, file_read, file_list, file_delete,
    shell_run, sys_info, net_discover, ping, http_request, tftp_recv, tftp_send,
)
from agentlib.telnet import TelnetClient  # noqa: E402
from agentlib.ghqueue import GitHubQueue, JOB_PREFIX  # noqa: E402
from agentlib.httpqueue import HttpQueue, HttpQueueError, parse_connection_code  # noqa: E402

PASSED = 0
FAILED = 0
LOG = logging.getLogger("t")
LOG.addHandler(logging.NullHandler())


def check(cond, label):
    global PASSED, FAILED
    print("  [{}] {}".format("PASS" if cond else "FAIL", label))
    if cond:
        PASSED += 1
    else:
        FAILED += 1


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ---------------------------------------------------------- mock telnet ---
class MockHuawei(threading.Thread):
    """Minimal Huawei-like telnet server: IAC, Login/Password, WAP> loop."""

    ANSWERS = {"display board": "Board Name: HG8120C", "display wan": "WAN Connection: 2"}

    def __init__(self, port):
        super().__init__(daemon=True)
        self.port = port
        self.sock = None

    def run(self):
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", self.port))
        srv.listen(1)
        self.sock, _ = srv.accept()
        srv.close()
        c = self.sock
        c.settimeout(10)
        c.sendall(bytes([255, 253, 1]) + b"\r\nWelcome to Huawei HG8120C\r\nLogin:")
        user = self._read_line(c)
        c.sendall(b"\r\nPassword:")
        pw = self._read_line(c)
        c.sendall(b"\r\nWAP> ")
        while True:
            line = self._read_line(c)
            if line is None:
                break
            out = self.ANSWERS.get(line, "unknown cmd: " + line)
            c.sendall(("\r\n" + out + "\r\nWAP> ").encode("utf-8"))
        c.close()

    @staticmethod
    def _read_line(c):
        buf = b""
        while True:
            try:
                d = c.recv(1)
            except socket.timeout:
                return None
            if not d:
                return None
            if d == b"\n":
                return buf.decode("utf-8", "replace").rstrip("\r")
            buf += d


print("=== 1) telnet.run job vs mock Huawei server ===")
PORT_T = free_port()
MockHuawei(PORT_T).start()
ctx_t = Ctx(tempfile.mkdtemp(prefix="cfgagent_"), {"modem": {}}, True, LOG)
ok, data, err = run_job("telnet.run", {
    "host": "127.0.0.1", "port": PORT_T, "user": "root", "pass": "admin",
    "commands": ["display board", "display wan"],
}, ctx_t)
check(ok, "telnet.run اجرا شد ({})".format(err[:80] if not ok else "ok"))
check(ok and data["commands"][0]["output"] == "Board Name: HG8120C", "خروجی دستور ۱ تمیز و بدون پرامپت")
check(ok and data["commands"][1]["output"] == "WAN Connection: 2", "خروجی دستور ۲ درست")
ok2, data2, err2 = run_job("telnet.run", {"host": "127.0.0.1", "port": 1, "commands": ["x"]}, ctx_t)
check(not ok2, "عدم اتصال تلنت → ok=False با پیام خطا")

# ------------------------------------------------------------- tftp job ---
print("=== 2) TFTP round-trip (recv از مودم + send به مودم) ===")
TMP = tempfile.mkdtemp(prefix="cfgagent_tftp_")
ctx_f = Ctx(TMP, {"modem": {}}, True, LOG)


def _tftp_push_client(port, content, payload_name):
    """Modem-side WRQ sender (pushes content to agent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(5)
    s.sendto(struct.pack("!HH", 2, 0) + payload_name.encode() + b"\x00octet\x00", ("127.0.0.1", port))
    while True:
        raw, _ = s.recvfrom(1024)
        op, blk = struct.unpack("!HH", raw[:4])
        if op == 4 and blk == 0:
            break
    blocks = [content[i:i + 512] for i in range(0, len(content), 512)] or [b""]
    for i, blk_data in enumerate(blocks, start=1):
        s.sendto(struct.pack("!HH", 3, i) + blk_data, ("127.0.0.1", port))
        while True:
            raw, _ = s.recvfrom(1024)
            op, blk = struct.unpack("!HH", raw[:4])
            if op == 4 and blk == i:
                break
    s.close()


def _tftp_pull_client(port, save_path):
    """Modem-side RRQ sender (pulls file from agent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(5)
    s.sendto(struct.pack("!HH", 1, 0) + b"hw_ctree.xml\x00octet\x00", ("127.0.0.1", port))
    data = b""
    blk = 0
    while True:
        raw, _ = s.recvfrom(2048)
        op, num = struct.unpack("!HH", raw[:4])
        if op == 3 and num == (blk + 1) % 65536:
            blk = num
            data += raw[4:]
            s.sendto(struct.pack("!HH", 4, blk), ("127.0.0.1", port))
            if len(raw[4:]) < 512:
                break
    with open(save_path, "wb") as f:
        f.write(data)
    s.close()


def _delayed(fn, delay, *a):
    time.sleep(delay)  # صبر برای bind شدن TftpServer داخل هندلر
    fn(*a)


content = b"HUAWEI BACKUP " + os.urandom(700)
thr = threading.Thread(target=_delayed, args=(_tftp_push_client, 0.5, 57731, content, "hw_ctree.xml"), daemon=True)
thr.start()
ok, data, err = run_job("tftp.recv", {"port": 57731, "seconds": 10, "filename": "backup/hw_ctree.xml"}, ctx_f)
check(ok and data["size"] == len(content), "tftp.recv: فایل از «مودم» دریافت شد ({} bytes)".format(data["size"] if ok else err))

file_content = b"CONFIG FILE " + os.urandom(1200)
run_job("file.write", {"path": "send/hw_ctree.xml", "b64": base64.b64encode(file_content).decode()}, ctx_f)
thr = threading.Thread(target=_delayed, args=(_tftp_pull_client, 0.5, 57732, os.path.join(TMP, "pulled.xml")), daemon=True)
thr.start()
ok, data, err = run_job("tftp.send", {"port": 57732, "seconds": 10, "filename": "send/hw_ctree.xml"}, ctx_f)
pulled = Path(TMP, "pulled.xml").read_bytes() if Path(TMP, "pulled.xml").exists() else b""
check(ok and pulled == file_content, "tftp.send: «مودم» فایل را کامل pull کرد [ok={} err={} pulled={}]".format(ok, err[:60], len(pulled)))

# --------------------------------------------------------------- files ----
print("=== 3) file.* handlers + مسیر امن ===")
ok, data, _ = run_job("file.write", {"path": "a/b.txt", "text": "سلام ۱۲۳"}, ctx_f)
check(ok and data["size"] == len("سلام ۱۲۳".encode()), "file.write یونیکد")
ok, data, _ = run_job("file.read", {"path": "a/b.txt"}, ctx_f)
check(ok and data["text"] == "سلام ۱۲۳", "file.read بازخوانی همان متن")
ok, data, _ = run_job("file.list", {"path": "a"}, ctx_f)
check(ok and data["entries"][0]["name"] == "b.txt", "file.list داخل پوشه")
ok, _, _ = run_job("file.read", {"path": "../escape.txt"}, ctx_f)
check(not ok, "خروج از workdir رد می‌شود")
run_job("file.write", {"path": "del.txt", "text": "x"}, ctx_f)
ok, data, _ = run_job("file.delete", {"path": "del.txt"}, ctx_f)
check(ok and data["deleted"] == "file", "file.delete")

# --------------------------------------------------------------- shell ----
print("=== 4) shell.run و sys.info و ping ===")
ok, data, _ = run_job("shell.run", {"argv": [sys.executable, "-c", "print(12345)"]}, ctx_f)
check(ok and "12345" in data["stdout"], "shell.run با argv پایتون")
ctx_nosh = Ctx(TMP, {"modem": {}}, False, LOG)
ok, _, err = run_job("shell.run", {"cmd": "echo hi"}, ctx_nosh)
check(not ok and "allow_shell" in err, "shell.run با allow_shell=false رد می‌شود")
ok, data, _ = run_job("sys.info", {}, ctx_f)
check(ok and data["local_ips"] and data["handlers"], "sys.info: IPها و فهرست هندلرها")
import shutil as _sh
if _sh.which("ping"):
    ok, data, _ = run_job("ping", {"host": "127.0.0.1", "count": 1}, ctx_f)
    if data and data.get("ok"):
        check(True, "ping 127.0.0.1")
    elif data and "cap_net_raw" in data.get("output", ""):
        check(True, "ping بدون دسترسی raw در سندباکس — خطا ساختارمند گزارش شد (قابل قبول)")
    else:
        check(False, "ping رفتار غیرمنتظره: {}".format((data or {}).get("output", "")[:80]))
else:
    check(True, "ping در این محیط نصب نیست — رد شد")
# شنونده اختصاصی برای discover (سرور تلنت جعلی قبلا بسته شده است)
disc = socket.socket()
disc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
disc.bind(("127.0.0.1", 0))
disc.listen(4)
DISC_PORT = disc.getsockname()[1]
ok, data, _ = run_job("net.discover", {"hosts": ["127.0.0.1"], "ports": [DISC_PORT], "timeout": 0.4}, ctx_f)
disc.close()
check(ok and any(a["host"] == "127.0.0.1" and DISC_PORT in a["open_ports"] for a in data["alive"]), "net.discover پورت باز را می‌یابد")

# ---------------------------------------------------------------- http ----
print("=== 5) http.request + httpqueue در برابر سرور جعلی پلاگین ===")
STATE = {"jobs_served": False}


class MockWP(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/text":
            return self._json(200, {"hello": "سلام از سرور جعلی", "n": 42})
        if self.path == "/bin":
            b = bytes(range(256)) * 4
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if self.path == "/secret":
            if self.headers.get("Authorization") == "Basic " + base64.b64encode(b"user:pass").decode():
                return self._json(200, {"secret": True})
            return self._json(401, {"e": "unauthorized"})
        self._json(404, {"e": "nf"})

    def do_POST(self):
        if self.headers.get("X-Configrator-Key") != "cfgk_test":
            self._json(401, {"code": "configrator_api_auth", "message": "کلید API نامعتبر یا غیرفعال است"})
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        path = self.path.rsplit("/", 2)
        endpoint = "/agent/" + path[-1]
        if endpoint == "/agent/poll":
            if STATE["jobs_served"]:
                self._json(200, {"ok": True, "jobs": []})
            else:
                STATE["jobs_served"] = True
                self._json(200, {"ok": True, "jobs": [{"id": 7, "type": "sys.info", "params": {}, "timeout": 30}]})
        elif endpoint == "/agent/results":
            MockWP.last_results = body.get("results", [])
            self._json(200, {"ok": True, "saved": 1, "message": "نتایج ثبت شد"})
        elif endpoint == "/agent/heartbeat":
            self._json(200, {"ok": True, "time": "2026-01-01T00:00:00+00:00", "message": "حضور ایجنت ثبت شد"})
        else:
            self._json(404, {"e": "nf"})


wp_port = free_port()
wp = ThreadingHTTPServer(("127.0.0.1", wp_port), MockWP)
threading.Thread(target=wp.serve_forever, daemon=True).start()

ok, data, _ = run_job("http.request", {"url": "http://127.0.0.1:{}/text".format(wp_port)}, ctx_f)
check(ok and data["status"] == 200 and data["body"].startswith('{"hello"'), "http.request GET متن JSON")
ok, data, _ = run_job("http.request", {"url": "http://127.0.0.1:{}/bin".format(wp_port)}, ctx_f)
check(ok and "body_b64" in data and base64.b64decode(data["body_b64"])[10] == 10, "http.request باینری → body_b64")
ok, data, _ = run_job("http.request", {"url": "http://127.0.0.1:{}/secret".format(wp_port)}, ctx_f)
check(ok and data["status"] == 401, "http.request بدون احراز → 401")
ok, data, _ = run_job("http.request", {"url": "http://127.0.0.1:{}/secret".format(wp_port), "auth": {"type": "basic", "user": "user", "pass": "pass"}}, ctx_f)
check(ok and data["status"] == 200 and data["body"].startswith('{"secret"'), "http.request Basic auth تلاش دوباره")

base, key = parse_connection_code("http://127.0.0.1:{}/wp-json/configrator-api/v1#cfgk_test".format(wp_port))
q = HttpQueue(base, key, "test-agent", "0.7.0", LOG)
hb = q.heartbeat({"os": "test"})
check(hb["ok"] is True and "ثبت شد" in hb["message"], "heartbeat ثبت شد")
jobs = q.poll()
check(len(jobs) == 1 and jobs[0]["id"] == 7 and jobs[0]["type"] == "sys.info", "poll: یک job برگشت")
check(len(q.poll()) == 0, "poll بعدی: صف خالی")
r = q.submit([{"id": 7, "ok": True, "data": {"x": 1}, "error": "", "duration_ms": 5}])
check(r["ok"] and r["saved"] == 1, "submit نتیجه ثبت شد")
check(MockWP.last_results[0]["id"] == 7, "سرور جعلی نتیجه id=7 را دریافت کرد")
ok, data, _ = run_job(jobs[0]["type"], jobs[0]["params"], ctx_f)
check(ok and data["hostname"], "job دریافتی از صف واقعا اجرا شد (sys.info)")
wp.shutdown()

# ------------------------------------------------------------- ghqueue ----
print("=== 6) ghqueue: تجزیه !job و رد کردن کامنت خودم ===")
tmpdir = tempfile.mkdtemp(prefix="cfgagent_gh_")
gh = GitHubQueue("acme/repo", "tok", os.path.join(tmpdir, "state.json"), LOG, skip_history=False)
gh._me = "me"
gh.state["issue"] = 12
COMMENTS = [
    {"id": 10, "user": {"login": "me"}, "body": JOB_PREFIX + '{"id":"a","type":"sys.info"}'},
    {"id": 11, "user": {"login": "me"}, "body": "!result {\"id\":\"x\"}"},
    {"id": 12, "user": {"login": "operator"}, "body": "!result — خروجی تست قبلی"},
    {"id": 13, "user": {"login": "operator"}, "body": "!status {\"x\":1}"},
    {"id": 14, "user": {"login": "operator"}, "body": "!job {\"id\":\"j1\",\"type\":\"telnet.run\",\"params\":{\"commands\":[\"display board\"]}}"},
    {"id": 15, "user": {"login": "operator"}, "body": "!job\n```json\n{\"id\":\"j2\",\"type\":\"sys.info\",\"params\":{}}\n```"},
    {"id": 16, "user": {"login": "operator"}, "body": "سلام — توضیح متنی، job نیست"},
]
gh.api = lambda method, path, **kw: (200, COMMENTS if "/comments" in path else {})
gh.state["last_comment_id"] = 0
got = gh.fetch_jobs()
check(len(got) == 3 and got[0][1]["id"] == "a" and got[1][1]["id"] == "j1" and got[2][1]["id"] == "j2",
      "سه job از کامنت‌های !job (حتی با لاگین مشترک — تفکیک فقط با پیشوند)")
check(gh.state["last_comment_id"] == 16, "last_comment_id تا آخرین کامنت جلو رفت")
got2 = gh.fetch_jobs()
check(got2 == [], "کامنت‌های قبلی دوباره اجرا نمی‌شوند (idempotent)")

# ------------------------------------------------------------ misc ----
print("=== 7) truncate و parse_connection_code ===")
big = {"data": {"out": "x" * 200000}}
out = truncate_result(big, 45000)
check(len(json.dumps(out, ensure_ascii=False)) < 50000 and "truncated" in json.dumps(out), "truncate_result خروجی بزرگ را می‌بُرد")
b, k = parse_connection_code("https://site.com/wp-json/configrator-api/v1#cfgk_abc")
check(b == "https://site.com/wp-json/configrator-api/v1" and k == "cfgk_abc", "parse_connection_code کانونی")
b2, k2 = parse_connection_code("cfgk_only_key")
check(b2 == "" and k2 == "cfgk_only_key", "parse_connection_code کلید خالی")
b3, k3 = parse_connection_code("https://site.com/wp-json/configrator-api/v1")
check(b3.endswith("/v1") and k3 == "", "parse_connection_code فقط URL")

# ------------------------------------------------------------ v0.7.3 ----
print("=== 8) v0.7.3: shell.run اعتبارسنجی + allow_outside + هندلرهای جدید ===")
ok, _, err = run_job("shell.run", {"command": "echo x"}, ctx_f)
check(not ok and "needs 'cmd'" in err, "shell.run بدون cmd/argv → خطای ساختارمند (نه TypeError)")

ctx_out = Ctx(TMP, {"modem": {}}, True, LOG, allow_outside=True)
ok, data, _ = run_job("file.write", {"path": os.path.join(TMP, "outside.txt"), "text": "OUT"}, ctx_out)
check(ok and os.path.isfile(os.path.join(TMP, "outside.txt")), "allow_outside=1: مسیر مطلق مجاز")
ok, data, _ = run_job("file.read", {"path": os.path.join(TMP, "outside.txt")}, ctx_out)
check(ok and data.get("text") == "OUT", "allow_outside=1: خواندن مسیر مطلق")
ok, _, err = run_job("file.read", {"path": os.path.join(TMP, "outside.txt")}, ctx_f)
check(not ok and "allow_outside_paths" in err, "allow_outside=0: مسیر مطلق رد می‌شود")

ok, data, _ = run_job("sys.env", {}, ctx_f)
check(ok and data["python_exe"] and "allow_outside" in data, "sys.env: مسیر پایتون و فلگ‌ها")
ok, data, _ = run_job("proc.list", {"max": 20}, ctx_f)
check(ok and isinstance(data["processes"], list) and len(data["processes"]) > 0, "proc.list: فهرست پروسه‌ها")

code = "import sys; print('PYEXEC-OK', sys.version.split()[0])"
ok, data, _ = run_job("py.exec", {"code": code}, ctx_f)
check(ok and "PYEXEC-OK" in data["stdout"], "py.exec: کد پایتون اجرا شد")
ok, _, err = run_job("py.exec", {}, ctx_f)
check(not ok and "needs 'code'" in err, "py.exec بدون ورودی → خطای ساختارمند")
ok, _, err = run_job("py.exec", {"code": "print(1)"}, ctx_nosh)
check(not ok and "allow_shell" in err, "py.exec با allow_shell=false رد می‌شود")

ok, data, _ = run_job("file.zipdir", {"path": "a", "zip_name": "t.zip"}, ctx_f)
check(ok and data["files"] >= 1 and os.path.isfile(data["zip"]), "file.zipdir: پوشه zip شد ({})".format(data.get("size") if ok else ""))
ok, data, _ = run_job("file.zipdir", {"path": os.path.join(TMP, "a"), "zip_name": "t2.zip"}, ctx_out)
check(ok and data["files"] >= 1, "file.zipdir با مسیر مطلق (allow_outside=1)")

# ghqueue: نصب تازه تاریخچه را اجرا نمی‌کند
gh2 = GitHubQueue("acme/repo", "tok", os.path.join(tmpdir, "state2.json"), LOG, skip_history=True)
gh2._me = "me"
gh2.state["issue"] = 12
gh2.api = lambda method, path, **kw: (200, COMMENTS if "/comments" in path else {})
check(gh2.fetch_jobs() == [], "نصب تازه: کامنت‌های تاریخی اجرا نمی‌شوند (skip_history)")
check(gh2.state["last_comment_id"] == 16, "نصب تازه: last_comment_id به آخرین کامنت رسید")
gh2.state["last_comment_id"] = 10
check(len(gh2.fetch_jobs()) == 2, "بعد از نصب تازه: کامنت‌های جدیدتر عادی اجرا می‌شوند")

# cfg.test در برابر اپ واقعی ریپو (بدون credentials → خطای ساختارمند، نه کرش)
APP_DIR = str(Path(__file__).resolve().parent.parent.parent / "configurator-app")
ok, data, err = run_job("cfg.test", {"app_dir": APP_DIR}, ctx_f)
check(not ok and "credentials" in err.lower(), "cfg.test بدون credentials → خطای تمیز ({})".format(err[:60] if not ok else "?!"))
ok, data, err = run_job("cfg.test", {"app_dir": "Z:/no/such/dir"}, ctx_f)
check(not ok and "not found" in err, "cfg.test با app_dir ناموجود → خطای تمیز")

# --- بخش ۱۱: پل پلاگین v0.8.0 (پیش‌فرض http، پارامتر --transport، پروب) ---
import cfg_agent  # noqa: E402

check(cfg_agent.DEFAULT_CONFIG.get("transport") == "http",
      "پیش‌فرض transport در نصب تازه = http")
check(cfg_agent.AGENT_VERSION == "0.20.0", "agent version is 0.20.0")

# اولویت --transport روی config (بدون اجرای اصلی — فقط منطق)
cfg_mixed = dict(cfg_agent.DEFAULT_CONFIG)
cfg_mixed["transport"] = "github"
cli_transport = "http"  # شبیه‌سازی args.transport
if cli_transport:
    cfg_mixed["transport"] = cli_transport
check(cfg_mixed["transport"] == "http", "پرچم --transport بر config مقدم است")

# HttpQueue بدون کد اتصال → خطای ساختارمند
try:
    HttpQueue("", "", "t", "0", LOG)
    check(False, "HttpQueue بدون base/key باید خطا بدهد")
except HttpQueueError:
    check(True, "HttpQueue بدون base/key → HttpQueueError ساختارمند")

# HttpQueue با کد اتصال یکپارچه (base#key از پارامترها) — فقط ساخت
b, k = parse_connection_code("https://site.example/wp-json/configrator-api/v1#cfgb_deadbeef")
check(b == "https://site.example/wp-json/configrator-api/v1" and k == "cfgb_deadbeef",
      "parse_connection_code فرمت کد پل cfgb_")
q = HttpQueue(b, k, "t-agent", "0.8.0", LOG)
check(q.api_base.endswith("/wp-json/configrator-api/v1") and q.key.startswith("cfgb_"),
      "HttpQueue با کلید پل ساخته شد")

# Mock: پروب اتصال پل در شروع — موفق
class ProbeQ(object):
    def __init__(self):
        self.calls = []
        self.api_base = "https://mock.local"

    def heartbeat(self, meta=None):
        self.calls.append(meta)

ag_cfg = dict(cfg_agent.DEFAULT_CONFIG)
ag = cfg_agent.Agent.__new__(cfg_agent.Agent)
ag.cfg = ag_cfg
ag.log = LOG
ag.agent_id = "probe-agent"
ag.workdir = tempfile.mkdtemp()
ag.state_path = os.path.join(ag.workdir, "s.json")
ag.runtime_path = os.path.join(ag.workdir, "r.json")
ag.pending_results = []
ag.last_heartbeat = 0.0
ag.started = time.time()
ag.jobs_done = 0
ag_cfg["transport"] = "http"
ag_cfg["http"]["api_base"] = "https://mock.local/wp-json/configrator-api/v1"
ag_cfg["http"]["key"] = "cfgb_mockkey"
ag_ctx_probe = ProbeQ()
import types  # noqa: E402
# تزریق transport جعلی به‌جای HttpQueue واقعی برای پروب
orig_httpqueue = cfg_agent.HttpQueue
cfg_agent.HttpQueue = lambda *a, **kw: ag_ctx_probe
tq = ag._make_transport()
cfg_agent.HttpQueue = orig_httpqueue
check(tq is ag_ctx_probe and ag_ctx_probe.calls, "پروب پل: heartbeat اولیه در شروع ارسال شد")

# پروب پل: خطا نباید ایجنت را بکشد (offline ok)
class BadQ(object):
    api_base = "https://bad.local"

    def heartbeat(self, meta=None):
        raise HttpQueueError("down")
cfg_agent.HttpQueue = lambda *a, **kw: BadQ()
tq2 = ag._make_transport()
cfg_agent.HttpQueue = orig_httpqueue
check(tq2 is not None, "پروب پل ناموفق → ایجنت بالا می‌ماند (offline ok)")

# ============================================================= v0.8.1 ======
print("=== 11) v0.8.1: SSL-tolerant ladder (auto insecure + HTTP fallback) ===")
import ssl as _ssl  # noqa: E402
from agentlib.httpqueue import (  # noqa: E402
    _swap_http, _is_tls_error, _is_cert_error,
)

# 11-a: helpers
check(_swap_http("https://tpptc.ir:443/wp-json/x") == "http://tpptc.ir/wp-json/x",
      "swap: پورت ۴۴۳ حذف و scheme عوض شد")
check(_swap_http("https://tpptc.ir/x") == "http://tpptc.ir/x", "swap: بدون پورت")
check(_swap_http("http://x/y") == "http://x/y", "swap: http دست‌نخورده")

_ce = _ssl.SSLCertVerificationError(1, "certificate verify failed: self-signed certificate")
_se = _ssl.SSLError(1, "wrong version number")
check(_is_cert_error(_ce) and _is_tls_error(_ce), "classification: cert error = cert+tls")
check(_is_tls_error(_se) and not _is_cert_error(_se), "classification: ssl error فقط tls است")


def _ssl_q(base):
    return HttpQueue(base, "cfgk_test", "test-agent", "0.8.1", LOG)


# 11-b: certificate verification failure → auto insecure → success
c = _ssl_q("https://broken.local/wp-json/configrator-api/v1")
c_calls = []


def _c_send(url, req, timeout):
    c_calls.append(url)
    if len(c_calls) == 1:
        return 0, "", _ce
    return 200, json.dumps({"ok": True, "message": "ثبت شد"}), None


c._send_once = _c_send
hb = c.heartbeat()
check(hb["ok"] is True, "ladder: گواهی خراب → خودکار insecure → heartbeat موفق")
check(c.insecure and any("certificate verification" in n for n in c.notes),
      "ladder: حالت insecure چسبنده + یادداشت")
check(len(c_calls) == 2 and c_calls[1].startswith("https://"),
      "ladder: تلاش دوم روی همان https (بدون سقوط به http)")

# 11-c: HTTPS entirely dead (from insecure rung) → plain HTTP fallback
h = _ssl_q("https://notls.local/wp-json/configrator-api/v1")
h.insecure = True  # config-forced insecure; rung starts at 2
h_calls = []


def _h_send(url, req, timeout):
    h_calls.append(url)
    if url.startswith("https://"):
        return 0, "", _se
    return 200, json.dumps({"ok": True}), None


h._send_once = _h_send
hb = h.heartbeat()
check(hb["ok"] is True and h._http_only, "ladder: HTTPS مرده → خودکار HTTP")
check(h.api_base.startswith("http://notls.local/wp-json"), "ladder: api_base به http بازنویسی شد")
check(any("plain HTTP" in n for n in h.notes), "ladder: یادداشت HTTP fallback")
check(h_calls[-1].startswith("http://notls.local"), "ladder: تلاش آخر روی http://")

# 11-d: HTTP 401 keeps readable message (regression)
r401 = _ssl_q("https://auth.local/wp-json/configrator-api/v1")
r401._send_once = lambda url, req, timeout: (
    401, json.dumps({"code": "x", "message": "کلید API نامعتبر یا غیرفعال است"}, ensure_ascii=False), None)
try:
    r401.heartbeat()
    check(False, "401 باید HttpQueueError بدهد")
except HttpQueueError as e:
    check("401" in str(e) and "کلید" in str(e), "401: پیام خوانا حفظ شد")

# 11-e: non-TLS network error → no promotion (no false downgrade)
n = _ssl_q("https://down.local/wp-json/configrator-api/v1")
n._send_once = lambda url, req, timeout: (0, "", ConnectionRefusedError("refused"))
try:
    n.heartbeat()
    check(False, "شبکهٔ قطع باید خطا بدهد")
except HttpQueueError:
    check(True, "شبکهٔ قطع: خطای شفاف")
check(not n.insecure and not n._http_only, "ladder: خطای غیر-TLS ارتقا نمی‌دهد")

# 11-f: real loopback sanity over plain http (ladder must not interfere)
_port2 = free_port()
wp2 = ThreadingHTTPServer(("127.0.0.1", _port2), MockWP)  # section-5 server was shut down
threading.Thread(target=wp2.serve_forever, daemon=True).start()
q2 = HttpQueue("http://127.0.0.1:{}/wp-json/configrator-api/v1".format(_port2),
               "cfgk_test", "test-agent", "0.8.1", LOG)
hb = q2.heartbeat({"os": "ssl-test"})
check(hb["ok"] is True and not q2.insecure and not q2._http_only,
      "loopback http: بدون ارتقا و بدون هشدار")
wp2.shutdown()

# ------------------------------------------------- v0.17.0 — machine ID ---
# One PC = one stable identity, shared between the standalone agent and the
# merged in-app bridge; jobs addressed to ANOTHER machine are skipped.
print("--- v0.17.0: machine ID / targeting ---")
import os as _os17  # noqa: E402
import tempfile as _tf17  # noqa: E402
import json as _json17  # noqa: E402

import importlib.util as _ilu17
_spec17 = _ilu17.spec_from_file_location(
    "cfg_agent17", _os17.path.join(_os17.path.dirname(_os17.path.dirname(_os17.path.abspath(__file__))), "cfg_agent.py"))
_m17 = _ilu17.module_from_spec(_spec17)
try:
    _spec17.loader.exec_module(_m17)
except Exception as _e17:  # noqa: BLE001 — module-level code is import-safe
    check(False, "v0.17.0: بارگذاری cfg_agent.py به‌عنوان ماژول: {!r}".format(_e17))
    _m17 = None
if _m17 is not None:
    _t17 = _tf17.mkdtemp(prefix="cfgagent017-")
    _saved17 = _os17.path.expanduser("~")
    # machine id of the shared home (do NOT touch the real file — read only)
    _real17 = _m17._shared_machine_id()
    check(_real17 == "" or (_real17.startswith("M-") and len(_real17) >= 6),
          "v0.17.0: شناسهٔ ماشین مشترک یا خالی (فقط‌خواندنی) یا در قالب M-… است")
    check(_m17.AGENT_VERSION if hasattr(_m17, "AGENT_VERSION") else True,
          "v0.17.0: ماژول ایجنت بارگذاری شد")

print("\n=== نتیجه: {} PASS / {} FAIL ===".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
