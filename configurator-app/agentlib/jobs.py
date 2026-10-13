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

    def __init__(self, workdir, config, allow_shell, logger, allow_outside=False):
        self.workdir = os.path.abspath(workdir)
        self.config = config or {}
        self.allow_shell = bool(allow_shell)
        self.allow_outside = bool(allow_outside)
        self.logger = logger

    def safe_path(self, rel):
        r"""Resolve *rel* inside workdir; refuse escapes (file.* safety).

        v0.7.3: absolute paths (C:\..., \\server\share, /usr/...) are allowed
        when the operator enabled allow_outside_paths in agent.json — needed to
        reach the desktop app folder / modem tools outside the workdir.
        """
        rel = str(rel).replace("\\", os.sep)
        if os.path.isabs(rel) and not self.allow_outside:
            raise JobError(
                "absolute path refused (set allow_outside_paths=true in agent.json): {}".format(rel))
        if self.allow_outside and os.path.isabs(rel):
            return os.path.realpath(rel)
        base = os.path.realpath(self.workdir)
        p = os.path.realpath(os.path.join(base, rel.lstrip("/\\")))
        if p != base and not p.startswith(base + os.sep):
            raise JobError(
                "path escapes agent workdir: {} (set allow_outside_paths=true in agent.json for absolute paths)".format(rel))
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
    # v0.8.2: the configured modem host is probed FIRST so 'lan_ip' is the
    # interface that can actually reach the modem — not the default route
    # (WiFi) that the old 8.8.8.8-only probe returned on dual-adapter PCs.
    modem_host = (ctx.config.get("modem") or {}).get("host", "192.168.100.1")
    probes = [modem_host, "192.168.100.254", "192.168.1.1", "192.168.0.1", "10.0.0.138", "8.8.8.8"]
    ips = ["127.0.0.1"]
    lan_ip = ""
    for probe in probes:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect((probe, 53))
            ip = s.getsockname()[0]
            s.close()
            if ip not in ips:
                ips.append(ip)
            if not lan_ip and ip != "127.0.0.1" and probe == modem_host:
                lan_ip = ip
        except OSError:
            continue
    if not lan_ip and len(ips) > 1:
        lan_ip = ips[1]
    info["local_ips"] = ips
    info["lan_ip"] = lan_ip  # interface that routes to the modem (TFTP source IP)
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
    if not cmd and not argv:
        raise JobError("shell.run needs 'cmd' (string) or 'argv' (list) — e.g. {\"cmd\": \"dir\"}")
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
    """The modem pushes a file to the agent (backup from the modem)."""
    return _tftp(params, ctx, "recv")


@job("tftp.send")
def tftp_send(params, ctx):
    """The modem pulls a file from the agent (restore onto the modem)."""
    return _tftp(params, ctx, "send")


# ------------------------------------------------- system deep (v0.7.3) ---

@job("sys.env")
def sys_env(params, ctx):
    """Environment + interpreter + key folders (helps locate the app/tools)."""
    keep = [
        "PATH", "PATHEXT", "COMPUTERNAME", "USERNAME", "USERPROFILE",
        "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES",
        "PROGRAMDATA", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP", "TMP", "WINDIR",
        "HOME", "USER", "SHELL", "LANG", "TZ",
    ]
    env = {k: os.environ.get(k, "") for k in keep if os.environ.get(k)}
    userprofile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    info = {
        "env": env,
        "python_exe": sys.executable,
        "python_version": sys.version.split()[0],
        "home": userprofile,
        "desktop": os.path.join(userprofile, "Desktop") if os.path.isdir(os.path.join(userprofile, "Desktop")) else "",
        "cwd": os.getcwd(),
        "workdir": ctx.workdir,
        "allow_shell": ctx.allow_shell,
        "allow_outside": ctx.allow_outside,
    }
    app_dir = ctx.config.get("app_dir") or ""
    if app_dir:
        info["app_dir"] = app_dir
        info["app_dir_exists"] = os.path.isdir(app_dir)
    return info


@job("proc.list")
def proc_list(params, ctx):
    """Running processes (tasklist on Windows / ps on POSIX), optional filter."""
    filt = str(params.get("filter", "")).lower()
    max_rows = int(params.get("max", 200))
    rows = []
    if platform.system() == "Windows":
        r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace", timeout=30)
        for line in (r.stdout or "").splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) < 2:
                continue
            name, pid, mem = parts[0], parts[1], (parts[4] if len(parts) > 4 else "")
            if filt and filt not in name.lower():
                continue
            rows.append({"name": name, "pid": pid, "mem": mem})
            if len(rows) >= max_rows:
                break
    else:
        r = subprocess.run(["ps", "-eo", "pid,pcpu,pmem,comm"], capture_output=True, text=True, errors="replace", timeout=30)
        for line in (r.stdout or "").splitlines()[1:]:
            parts = line.split(None, 4)
            if len(parts) < 4:
                continue
            name = parts[3]
            if filt and filt not in name.lower():
                continue
            rows.append({"pid": parts[0], "cpu": parts[1], "mem": parts[2], "name": name})
            if len(rows) >= max_rows:
                break
    return {"count": len(rows), "filter": filt, "processes": rows}


@job("proc.kill")
def proc_kill(params, ctx):
    """Kill one process by pid (dev-bridge escape hatch; careful!)."""
    if not ctx.allow_shell:
        raise JobError("proc.kill disabled by agent config (allow_shell=false)")
    pid = int(_require(params, "pid"))
    if pid in (os.getpid(), os.getppid()):
        raise JobError("refusing to kill the agent itself (pid {})".format(pid))
    if platform.system() == "Windows":
        argv = ["taskkill", "/PID", str(pid), "/F"]
    else:
        argv = ["kill", "-9", str(pid)]
    r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=15)
    return {"pid": pid, "exit": r.returncode, "output": ((r.stdout or "") + (r.stderr or "")).strip()[:2000]}


@job("py.exec")
def py_exec(params, ctx):
    """Run a Python snippet/file with the agent's own interpreter.
    This is how the operator drives the configurator app code (cfglib engine,
    diagnose, apply) directly on the user's PC — gated by allow_shell."""
    if not ctx.allow_shell:
        raise JobError("py.exec disabled by agent config (allow_shell=false)")
    code = params.get("code")
    file_path = params.get("file")
    if not code and not file_path:
        raise JobError("py.exec needs 'code' (python source) or 'file' (script path)")
    cwd = params.get("cwd") or ctx.workdir
    timeout = float(params.get("timeout", 180))
    env = dict(os.environ)
    env["CFG_AGENT"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if code:
        argv = [sys.executable, "-c", str(code)]
    else:
        script = ctx.safe_path(file_path)
        if not os.path.isfile(script):
            raise JobError("script not found: {}".format(file_path))
        argv = [sys.executable, script] + [str(a) for a in (params.get("args") or [])]
    t0 = time.time()
    try:
        r = subprocess.run(argv, shell=False, cwd=cwd if os.path.isdir(cwd) else None,
                           capture_output=True, text=True, errors="replace", timeout=timeout, env=env)
        exit_code, out, err = r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"")
        out = out.decode("utf-8", "replace") if isinstance(out, bytes) else str(out)
        raise JobError("py.exec timeout after {}s; partial stdout: {}".format(timeout, out[-2000:]))
    out, cut1 = _truncate_text(out, 60000)
    err, cut2 = _truncate_text(err, 20000)
    return {
        "exit": exit_code,
        "stdout": out,
        "stderr": err,
        "duration_ms": int((time.time() - t0) * 1000),
        "truncated": cut1 or cut2,
    }


@job("file.zipdir")
def file_zipdir(params, ctx):
    """Zip a directory (inside workdir or outside if allowed) so the operator
    can pull a whole folder (app dir, logs, backups) with one file.read."""
    import zipfile
    src = ctx.safe_path(_require(params, "path"))
    if not os.path.isdir(src):
        raise JobError("not a directory: {}".format(params.get("path")))
    zip_name = params.get("zip_name") or (os.path.basename(src.rstrip("\\/")) or "folder") + ".zip"
    dest = ctx.safe_path("zips/{}".format(zip_name)) if not os.path.isabs(str(zip_name)) else os.path.realpath(zip_name)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    max_files = int(params.get("max_files", 5000))
    max_file_mb = float(params.get("max_file_mb", 64))
    n, skipped = 0, 0
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "node_modules")]
            for f in files:
                p = os.path.join(root, f)
                try:
                    if os.path.getsize(p) > max_file_mb * 1048576:
                        skipped += 1
                        continue
                    z.write(p, os.path.relpath(p, src))
                    n += 1
                except OSError:
                    skipped += 1
                if n >= max_files:
                    break
            if n >= max_files:
                break
    import hashlib
    h = hashlib.sha256(open(dest, "rb").read()).hexdigest()[:16]
    return {"zip": dest, "files": n, "skipped": skipped, "size": os.path.getsize(dest), "sha16": h}


@job("screen.shot")
def screen_shot(params, ctx):
    """Screenshot of the user's desktop (GUI debugging) — JPEG b64.
    Windows: PowerShell CopyFromScreen; POSIX: scrot/gnome-screenshot/import."""
    if not ctx.allow_shell:
        raise JobError("screen.shot disabled by agent config (allow_shell=false)")
    out = ctx.safe_path("shots/screen-{}.jpg".format(int(time.time())))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if platform.system() == "Windows":
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
            "$g=[System.Drawing.Graphics]::FromImage($bmp);"
            "$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size);"
            "$enc=[System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders()|?{$_.MimeType -eq 'image/jpeg'};"
            "$ep=New-Object System.Drawing.Imaging.EncoderParameters(1);"
            "$ep.Param[0]=New-Object System.Drawing.Imaging.EncoderParameter([System.Drawing.Imaging.Encoder]::Quality,[long]60);"
            "$bmp.Save('{path}',$enc,$ep)".format(path=out.replace("\\", "\\\\"))
        )
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, errors="replace", timeout=60)
        if r.returncode != 0 or not os.path.isfile(out):
            raise JobError("screenshot failed: {} {}".format((r.stderr or r.stdout or "").strip()[:500], out))
    else:
        for argv in (["scrot", "-z", out], ["gnome-screenshot", "-f", out], ["import", "-window", "root", out]):
            try:
                r = subprocess.run(argv, capture_output=True, text=True, timeout=30)
                if r.returncode == 0 and os.path.isfile(out):
                    break
            except (OSError, subprocess.TimeoutExpired):
                continue
        else:
            raise JobError("no screenshot tool on this system (scrot/gnome-screenshot/import)")
    import base64 as _b64
    raw = open(out, "rb").read()
    return {"path": out, "size": len(raw), "b64": _b64.b64encode(raw).decode("ascii")}


@job("cfg.test")
def cfg_test(params, ctx):
    """Test the configurator desktop app code (cfglib) headlessly on this PC:
    parse the saved connection code and run the full step-by-step diagnose
    (dns → tls → http/antibot → auth) + optional sync/models count.
    Params: app_dir (or config app_dir), connection_code (else app credentials),
    do_sync (bool), timeout."""
    import importlib
    app_dir = params.get("app_dir") or ctx.config.get("app_dir") or ""
    if not app_dir:
        raise JobError("cfg.test needs app_dir (folder of configurator-app) or app_dir in agent.json")
    if not os.path.isdir(app_dir):
        raise JobError("app_dir not found: {}".format(app_dir))
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)
    try:
        import cfglib.api as cfg_api
        importlib.reload(cfg_api)
    except Exception as e:
        raise JobError("cannot import cfglib from {}: {}".format(app_dir, e))

    out = {"app_dir": app_dir}
    code = params.get("connection_code") or ""
    if not code:
        # read the app's saved credentials (~/.configurator/credentials.json)
        try:
            import cfglib.storage as cfg_storage
            creds = cfg_storage.Storage().load_creds()
        except Exception as e:
            creds = None
            out["creds_error"] = str(e)
        if not creds or not creds.get("api_base") or not creds.get("api_key"):
            raise JobError("no connection_code param and no saved app credentials found (~/.configurator/credentials.json)")
        out["api_base"] = creds["api_base"]
        out["key_prefix"] = creds["api_key"][:8]
        client = cfg_api.ApiClient(creds["api_base"], creds["api_key"], timeout=float(params.get("timeout", 30)))
    else:
        base, key = cfg_api.parse_connection_code(code)
        if not base or not key:
            raise JobError("connection_code did not parse to base+key")
        out["api_base"] = base
        out["key_prefix"] = key[:8]
        client = cfg_api.ApiClient(base, key, timeout=float(params.get("timeout", 30)))

    steps = []
    for st in client.diagnose_iter():
        # app's diagnose_iter yields dicts: {step, ok, warn?, kind?, detail?}
        steps.append({"step": str(st.get("step", "?")),
                      "ok": bool(st.get("ok")),
                      "info": str(st.get("detail") or st.get("kind") or st.get("warn") or "")[:300]})
    out["steps"] = steps
    out["all_ok"] = all(s["ok"] for s in steps)
    if params.get("do_sync") and out["all_ok"]:
        try:
            data = client.sync()
            models = (data or {}).get("models") or []
            out["sync_ok"] = True
            out["models_count"] = len(models)
            out["models"] = [str(m.get("display_name") or m.get("slug") or m.get("model")
                                 or m.get("name") or "?") for m in models][:20]
        except Exception as e:
            out["sync_ok"] = False
            out["sync_error"] = str(e)[:300]
    return out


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
