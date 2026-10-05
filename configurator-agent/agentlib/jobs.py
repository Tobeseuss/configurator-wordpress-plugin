"""Job handlers for cfg-agent — every remote command the dev-bridge can run.

Handler contract:
    handler(params: dict, ctx: Ctx) -> dict   (raises JobError on failure)

ctx provides: workdir (safe root for file.*), config (modem defaults),
allow_shell (gate for shell.run), logger.
"""
import base64
import concurrent.futures
import getpass
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
import time

from .telnet import TelnetClient, TelnetError
from .tftp import TftpServer, TftpError


class JobError(Exception):
    """Job-level failure reported back to the operator (ok=False)."""


class Ctx(object):
    """Execution context shared by all handlers."""

    def __init__(self, workdir, config, allow_shell, logger):
        self.workdir = os.path.abspath(workdir)
        self.config = config or {}
        self.allow_shell = bool(allow_shell)
        self.logger = logger

    def safe_path(self, rel):
        """Resolve *rel* inside workdir; refuse escapes (file.* safety)."""
        base = os.path.realpath(self.workdir)
        p = os.path.realpath(os.path.join(base, str(rel).replace("\\", os.sep).lstrip("/\\")))
        if p != base and not p.startswith(base + os.sep):
            raise JobError("path escapes agent workdir: {}".format(rel))
        if not os.path.exists(base):
            os.makedirs(base)
        return p


HANDLERS = {}


def job(name):
    def deco(fn):
        HANDLERS[name] = fn
        return fn
    return deco


def run_job(jtype, params, ctx):
    """Dispatch one job; returns (ok, data, error)."""
    fn = HANDLERS.get(jtype)
    if not fn:
        return False, None, "unknown job type: {}".format(jtype)
    try:
        return True, fn(params or {}, ctx), ""
    except JobError as e:
        return False, None, str(e)
    except (TelnetError, TftpError) as e:
        return False, None, str(e)
    except Exception as e:  # noqa: BLE001 — report everything to the operator
        return False, None, "{}: {}".format(type(e).__name__, e)


def _require(params, key):
    v = params.get(key)
    if v in (None, ""):
        raise JobError("missing required param: {}".format(key))
    return v


def _truncate_text(s, limit):
    if len(s) <= limit:
        return s, False
    head = int(limit * 0.6)
    tail = limit - head
    return s[:head] + "\n...[truncated {} chars]...\n".format(len(s) - limit) + s[-tail:], True


def truncate_result(data, limit):
    """Cut oversized string fields so the JSON result fits the queue."""
    if data is None:
        return data
    raw = json.dumps(data, ensure_ascii=False, default=str)
    if len(raw) <= limit:
        return data
    budget = max(1000, limit)

    def walk(v):
        if isinstance(v, str):
            out, cut = _truncate_text(v, budget // 2)
            return out
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(data)


# ---------------------------------------------------------------- system ---

@job("sys.info")
def sys_info(params, ctx):
    info = {
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "python": sys.version.split()[0],
        "hostname": platform.node(),
        "user": getpass.getuser(),
        "cwd": ctx.workdir,
        "disk_free_mb": int(shutil.disk_usage(ctx.workdir or ".").free / 1048576),
        "handlers": sorted(HANDLERS.keys()),
    }
    # Local IPs per active interface (UDP connect trick — no packets sent).
    ips = ["127.0.0.1"]
    for probe in ("192.168.100.1", "192.168.1.1", "10.0.0.138", "8.8.8.8"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect((probe, 53))
            ip = s.getsockname()[0]
            s.close()
            if ip not in ips:
                ips.append(ip)
        except OSError:
            continue
    info["local_ips"] = ips
    # Default gateway (best effort).
    gw = ""
    try:
        if platform.system() == "Windows":
            out = subprocess.run(["route", "print", "0.0.0.0"], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r"0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", out)
            gw = m.group(1) if m else ""
        else:
            out = subprocess.run(["ip", "route"], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r"default via (\d+\.\d+\.\d+\.\d+)", out)
            gw = m.group(1) if m else ""
    except Exception:
        pass
    info["default_gateway"] = gw
    return info


# ---------------------------------------------------------------- network ---

@job("tcp.check")
def tcp_check(params, ctx):
    host = _require(params, "host")
    port = int(params.get("port", 80))
    timeout = float(params.get("timeout", 3))
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        t0 = time.time()
        s.connect((host, port))
        return {"host": host, "port": port, "open": True, "ms": int((time.time() - t0) * 1000)}
    except OSError as e:
        return {"host": host, "port": port, "open": False, "error": str(e)}
    finally:
        s.close()


@job("net.discover")
def net_discover(params, ctx):
    ports = [int(p) for p in (params.get("ports") or [80, 23, 443, 8080, 7547])]
    timeout = float(params.get("timeout", 0.5))
    hosts = [str(h) for h in (params.get("hosts") or [])]
    cidr = params.get("cidr")
    if cidr:
        net = ipaddress.ip_network(str(cidr), strict=False)
        max_hosts = int(params.get("max_hosts", 256))
        hosts += [str(h) for h in list(net.hosts())[:max_hosts]]
    if not hosts:
        modem = (ctx.config.get("modem") or {}).get("host", "192.168.100.1")
        gw = ""
        try:
            gw = sys_info({"timeout": 2}, ctx).get("default_gateway", "")
        except Exception:
            pass
        hosts = [modem, gw, "192.168.1.1", "192.168.100.254", "10.0.0.138"] if not gw else [modem, gw]
    hosts = [h for h in hosts if h]

    def probe(h):
        open_ports = []
        for p in ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            try:
                s.connect((h, p))
                open_ports.append(p)
            except OSError:
                pass
            finally:
                s.close()
        return {"host": h, "open_ports": open_ports}

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(64, max(8, len(hosts)))) as ex:
        results = [r for r in ex.map(probe, hosts) if r["open_ports"]]
    return {"scanned": len(hosts), "ports": ports, "alive": results}


@job("ping")
def ping(params, ctx):
    host = _require(params, "host")
    count = max(1, min(10, int(params.get("count", 3))))
    if platform.system() == "Windows":
        argv = ["ping", "-n", str(count), host]
    else:
        argv = ["ping", "-c", str(count), "-W", "3", host]
    r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=count * 10 + 15)
    out, cut = _truncate_text((r.stdout or "") + (("\n[stderr] " + r.stderr) if r.stderr.strip() else ""), 4000)
    return {"host": host, "exit": r.returncode, "ok": r.returncode == 0, "output": out, "truncated": cut}


# ---------------------------------------------------------------- telnet ---

@job("telnet.run")
def telnet_run(params, ctx):
    modem = ctx.config.get("modem") or {}
    host = params.get("host") or modem.get("host", "192.168.100.1")
    port = int(params.get("port") or modem.get("telnet_port", 23))
    user = params.get("user") or modem.get("telnet_user", "root")
    password = params.get("pass")
    if password is None:
        password = modem.get("telnet_pass", "admin")
    su_pass = params.get("su_pass")
    if su_pass is None:
        su_pass = modem.get("su_pass", "")
    commands = list(params.get("commands") or [])
    if not commands:
        raise JobError("telnet.run needs commands[]")
    cmd_timeout = float(params.get("cmd_timeout", 20))
    enter_shell = bool(params.get("enter_shell", False))
    su = bool(params.get("su", False))

    cl = TelnetClient(host, port)
    transcript = []
    outputs = []
    t0 = time.time()
    cl.connect(timeout=float(params.get("connect_timeout", 10)))
    try:
        login_out = cl.login(user, password)
        transcript.append({"step": "login", "output": login_out[:3000]})
        if su or enter_shell:
            ok = cl.enter_shell(su_pass)
            transcript.append({"step": "shell", "output": "SU/shell entered" if ok else "shell NOT entered"})
            if not ok:
                raise JobError("could not reach busybox shell (su/shell)")
        for c in commands:
            try:
                out = cl.run(c, timeout=cmd_timeout)
                transcript.append({"step": "cmd", "cmd": c, "output": out})
                outputs.append({"cmd": c, "output": out})
            except Exception as e:  # keep going — remaining commands still run
                transcript.append({"step": "cmd-error", "cmd": c, "error": str(e)})
                outputs.append({"cmd": c, "error": str(e)})
        return {
            "host": host,
            "duration_ms": int((time.time() - t0) * 1000),
            "commands": outputs,
            "transcript": transcript,
        }
    finally:
        cl.close()


# ---------------------------------------------------------------- http ---

def _http_digest_token(auth_header):
    m = {}
    for part in re.findall(r'(\w+)=(?:"([^"]*)"|([^,]*))', auth_header):
        m[part[0]] = part[1] or part[2]
    return m


def _http_digest_response(tok, method, uri, user, password):
    import hashlib
    import random
    import uuid
    def ha1(x):
        return hashlib.md5(x.encode("utf-8")).hexdigest()
    def ha2(x):
        return hashlib.md5(x.encode("utf-8")).hexdigest()
    realm = tok.get("realm", "")
    nonce = tok.get("nonce", "")
    qop = tok.get("qop", "")
    algo = tok.get("algorithm", "MD5")
    if algo.lower() not in ("md5", "md5-sess", ""):
        raise JobError("unsupported digest algorithm: " + algo)
    cnonce = uuid.uuid4().hex[:16]
    nc = "00000001"
    a1 = user + ":" + realm + ":" + password
    if algo.lower() == "md5-sess":
        a1 = ha1(a1) + ":" + nonce + ":" + cnonce
    a2 = method + ":" + uri
    if "auth-int" in qop:
        a2 += ":" + ha2("")
    if qop:
        resp = ha1(a1) + ":" + nonce + ":" + nc + ":" + cnonce + ":" + qop.split(",")[0] + ":" + ha2(a2)
        resp = hashlib.md5(resp.encode("utf-8")).hexdigest()
        return 'Digest username="{u}", realm="{r}", nonce="{n}", uri="{uri}", cnonce="{c}", nc={nc}, qop={q}, response="{resp}", opaque="{o}", algorithm={a}'.format(
            u=user, r=realm, n=nonce, uri=uri, c=cnonce, nc=nc, q=qop.split(",")[0], resp=resp, o=tok.get("opaque", ""), a=algo or "MD5")
    resp = hashlib.md5((ha1(a1) + ":" + nonce + ":" + ha2(a2)).encode("utf-8")).hexdigest()
    return 'Digest username="{u}", realm="{r}", nonce="{n}", uri="{uri}", response="{resp}", opaque="{o}"'.format(
        u=user, r=realm, n=nonce, uri=uri, resp=resp, o=tok.get("opaque", ""))


@job("http.request")
def http_request(params, ctx):
    import urllib.error
    import urllib.request

    url = params.get("url")
    if not url:
        modem = ctx.config.get("modem") or {}
        host = modem.get("host", "192.168.100.1")
        port = int(modem.get("http_port", 80))
        url = "http://{}:{}{}".format(host, port, params.get("path") or "/")
    method = str(params.get("method", "GET")).upper()
    timeout = float(params.get("timeout", 20))
    headers = {str(k): str(v) for k, v in (params.get("headers") or {}).items()}

    body = None
    if params.get("text") is not None:
        body = str(params["text"]).encode("utf-8")
    elif params.get("body_b64"):
        body = base64.b64decode(params["body_b64"])
    elif params.get("body") is not None:
        body = str(params["body"]).encode("utf-8")
    if body is not None and "Content-Type" not in headers and "Content-type" not in headers:
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    auth = params.get("auth") or {}
    user = auth.get("user", "")
    password = auth.get("pass", "")
    insecure = bool(params.get("insecure", False))
    if insecure:
        try:
            import ssl
            ctx_ssl = ssl.create_default_context()
            ctx_ssl.check_hostname = False
            ctx_ssl.verify_mode = ssl.CERT_NONE
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx_ssl))
        except Exception:
            opener = urllib.request.build_opener()
    else:
        opener = urllib.request.build_opener()

    max_bytes = int(params.get("max_bytes", 2 * 1024 * 1024))

    def do_request(req_url, extra_headers):
        h = dict(headers)
        h.update(extra_headers or {})
        req = urllib.request.Request(req_url, data=body, headers=h, method=method)
        try:
            resp = opener.open(req, timeout=timeout)
            return resp.getcode(), dict(resp.headers), resp.read(max_bytes + 1), resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read(max_bytes + 1), e.headers.get("Content-Type", "")

    status, rheaders, raw, ctype = do_request(url, None)

    if status == 401 and auth.get("type"):
        www = rheaders.get("WWW-Authenticate") or rheaders.get("www-authenticate") or ""
        if auth.get("type") == "basic":
            tok = base64.b64encode((user + ":" + password).encode("utf-8")).decode("ascii")
            status, rheaders, raw, ctype = do_request(url, {"Authorization": "Basic " + tok})
        elif auth.get("type") == "digest" and www.lower().startswith("digest"):
            from urllib.parse import urlparse
            uri = urlparse(url).path or "/"
            header = _http_digest_response(_http_digest_token(www), method, uri, user, password)
            status, rheaders, raw, ctype = do_request(url, {"Authorization": header})

    truncated = len(raw) > max_bytes
    raw = raw[:max_bytes]
    is_text = any(t in (ctype or "").lower() for t in ("text/", "json", "xml", "html")) or not raw[:64].lstrip().startswith((b"{", b"<")) and all(32 <= b < 127 or b in (9, 10, 13) for b in raw[:512])
    result = {
        "url": url,
        "status": status,
        "content_type": ctype,
        "size": len(raw),
        "truncated": truncated,
    }
    if is_text:
        text, cut = _truncate_text(raw.decode("utf-8", "replace"), 60000)
        result["body"] = text
        result["truncated"] = truncated or cut
    else:
        result["body_b64"] = base64.b64encode(raw).decode("ascii")
    return result


# ---------------------------------------------------------------- shell ---

@job("shell.run")
def shell_run(params, ctx):
    if not ctx.allow_shell:
        raise JobError("shell.run disabled by agent config (allow_shell=false)")
    argv = params.get("argv")
    cmd = params.get("cmd")
    cwd = params.get("cwd") or ctx.workdir
    timeout = float(params.get("timeout", 120))
    use_shell = bool(params.get("shell", bool(cmd) and not argv))
    if platform.system() == "Windows" and isinstance(argv, list):
        argv = [str(a) for a in argv]
    if isinstance(argv, str) and not cmd:
        cmd, argv, use_shell = argv, None, True
    t0 = time.time()
    try:
        r = subprocess.run(cmd if use_shell else argv, shell=use_shell, cwd=cwd if os.path.isdir(cwd) else None,
                           capture_output=True, text=True, errors="replace", timeout=timeout)
        exit_code, out, err = r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        raise JobError("shell timeout after {}s".format(timeout))
    out, cut1 = _truncate_text(out, 60000)
    err, cut2 = _truncate_text(err, 20000)
    return {
        "exit": exit_code,
        "stdout": out,
        "stderr": err,
        "duration_ms": int((time.time() - t0) * 1000),
        "truncated": cut1 or cut2,
    }


# ---------------------------------------------------------------- files ---

@job("file.list")
def file_list(params, ctx):
    base = ctx.safe_path(params.get("path") or ".")
    deep = bool(params.get("deep", False))
    max_entries = int(params.get("max_entries", 500))
    entries = []
    if deep:
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files[:max_entries]:
                p = os.path.join(root, f)
                try:
                    st = os.stat(p)
                    entries.append({"path": os.path.relpath(p, base), "size": st.st_size, "mtime": int(st.st_mtime), "dir": False})
                except OSError:
                    pass
                if len(entries) >= max_entries:
                    break
            if len(entries) >= max_entries:
                break
    else:
        for name in sorted(os.listdir(base))[:max_entries]:
            p = os.path.join(base, name)
            try:
                st = os.stat(p)
                entries.append({"name": name, "size": st.st_size, "mtime": int(st.st_mtime), "dir": os.path.isdir(p)})
            except OSError:
                pass
    return {"path": base, "count": len(entries), "entries": entries}


@job("file.read")
def file_read(params, ctx):
    p = ctx.safe_path(_require(params, "path"))
    max_bytes = int(params.get("max_bytes", 2 * 1024 * 1024))
    if not os.path.isfile(p):
        raise JobError("not a file: {}".format(params.get("path")))
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        raw = f.read(max_bytes)
    truncated = size > max_bytes
    is_text = all(b in (9, 10, 13) or 32 <= b < 127 or b >= 128 for b in raw[:2048]) and b"\x00" not in raw[:2048]
    if is_text:
        text, cut = _truncate_text(raw.decode("utf-8", "replace"), 80000)
        return {"path": p, "size": size, "truncated": truncated or cut, "text": text}
    return {"path": p, "size": size, "truncated": truncated, "b64": base64.b64encode(raw).decode("ascii")}


@job("file.write")
def file_write(params, ctx):
    p = ctx.safe_path(_require(params, "path"))
    append = bool(params.get("append", False))
    if params.get("text") is not None:
        data = str(params["text"]).encode("utf-8")
    elif params.get("b64"):
        data = base64.b64decode(params["b64"])
    else:
        raise JobError("file.write needs text or b64")
    mode = "ab" if append else "wb"
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, mode) as f:
        f.write(data)
    return {"path": p, "size": os.path.getsize(p), "appended": append}


@job("file.delete")
def file_delete(params, ctx):
    p = ctx.safe_path(_require(params, "path"))
    if os.path.isdir(p):
        shutil.rmtree(p)
        return {"path": p, "deleted": "dir"}
    if os.path.isfile(p):
        os.remove(p)
        return {"path": p, "deleted": "file"}
    raise JobError("not found: {}".format(params.get("path")))


# ---------------------------------------------------------------- tftp ---

def _tftp(params, ctx, mode):
    modem = ctx.config.get("modem") or {}
    port = int(params.get("port") or modem.get("tftp_port", 1069))
    seconds = float(params.get("seconds", 90))
    local = ctx.safe_path(_require(params, "filename"))
    parent = os.path.dirname(local)
    if parent:
        os.makedirs(parent, exist_ok=True)  # for recv — TftpServer opens 'wb'
    srv = TftpServer(port)
    try:
        srv.bind()
    except OSError as e:
        raise JobError("tftp bind port {} failed: {} (another transfer running?)".format(port, e))
    try:
        started, peer = False, ""
        ok = srv.transfer(seconds, mode, local)
        return {"mode": mode, "port": port, "file": local, "size": os.path.getsize(local) if os.path.exists(local) else 0, "done": bool(ok), "elapsed_s": round(seconds, 1) if not ok else None}
    finally:
        srv.stop()


@job("tftp.recv")
def tftp_recv(params, ctx):
    """مودم فایل را به ایجنت push می‌کند (backup از مودم)."""
    return _tftp(params, ctx, "recv")


@job("tftp.send")
def tftp_send(params, ctx):
    """مودم فایل را از ایجنت pull می‌کند (restore روی مودم)."""
    return _tftp(params, ctx, "send")


# ---------------------------------------------------------------- misc ---

@job("log.tail")
def log_tail(params, ctx):
    n = max(10, min(2000, int(params.get("lines", 200))))
    path = ctx.config.get("log_file") or "agent.log"
    if not os.path.isfile(path):
        return {"lines": []}
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 400000))
        data = f.read().decode("utf-8", "replace")
    return {"lines": data.splitlines()[-n:]}


@job("sleep")
def sleep_job(params, ctx):
    seconds = max(1, min(300, float(params.get("seconds", 5))))
    time.sleep(seconds)
    return {"slept": seconds}
