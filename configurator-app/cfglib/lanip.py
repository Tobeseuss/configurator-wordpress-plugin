"""LAN IP resolution for the TFTP data path (v0.8.2).

REAL field bug (user report, dual-adapter PC): the old GUI helper opened a
UDP socket to 8.8.8.8 and used getsockname() — the kernel then picked the
DEFAULT ROUTE interface, which on a laptop is usually the WiFi adapter that
reaches the internet. The modem however sits on the Ethernet card
(192.168.100.x), so every TFTP command told the modem to fetch files from an
IP on the unreachable WiFi subnet → "no request from modem" → apply died
midway. Telnet/detect/conn-test kept working (they dial the modem directly),
which made the failure look random.

The fix: resolve the source IP the same way the kernel would route to the
MODEM itself — a UDP connect() to the modem IP picks the interface that can
actually reach it. UDP connect sends no packets, so this works offline and
even while the modem's daemons are down (as long as the NIC has its IP).

Everything here is stdlib-only and offline-safe (Principle 8)."""
import socket

# Probed in order to enumerate the local IPv4 addresses worth offering in the
# GUI. The modem first, then common modem/gateway subnets, then the internet
# probe last (default route — the WiFi trap we are trying to avoid).
COMMON_PROBES = (
    "192.168.100.1",     # Huawei GPON default — this project's main target
    "192.168.100.254",
    "192.168.1.1",
    "192.168.0.1",
    "10.0.0.138",
    "192.168.8.1",
    "8.8.8.8",           # default-route fallback (internet-facing interface)
)

LOOPBACK = "127.0.0.1"


def probe_ip(target, timeout=0.4):
    """Return the local IPv4 the kernel would use to reach `target`.

    UDP connect() performs route lookup only — no packet leaves the machine,
    so a dead modem/gateway does not slow this down beyond the timeout.
    Returns None when no route/interface exists for the target."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.settimeout(timeout)
            s.connect((target, 53))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return None


def is_ipv4(value):
    """Strict dotted-quad check (the GUI combobox is free-text)."""
    v = (value or "").strip()
    if not v:
        return False
    parts = v.split(".")
    if len(parts) != 4:
        return False
    for p in parts:
        if not p.isdigit() or len(p) > 3:
            return False
        if not 0 <= int(p) <= 255:
            return False
    return True


def list_local_ips(modem_host="", extra_targets=()):
    """Ordered, de-duplicated list of this machine's IPv4 addresses.

    Order = modem route first (that's the one TFTP needs), then the common
    subnets, then the default route. Loopback always last."""
    targets = []
    if modem_host and is_ipv4(modem_host):
        targets.append(modem_host)
    targets.extend(COMMON_PROBES)
    for t in extra_targets:
        t = (t or "").strip()
        if t and t not in targets:
            targets.append(t)
    out = []
    for t in targets:
        ip = probe_ip(t)
        if ip and ip not in out:
            out.append(ip)
    if LOOPBACK not in out:
        out.append(LOOPBACK)
    return out


def resolve_lan_ip(modem_host=""):
    """The ONE IP the modem must be told to fetch from.

    Resolution ladder:
      1. the interface that routes to the modem itself (correct for TFTP);
      2. any other discovered non-loopback address (multi-NIC edge cases);
      3. loopback — makes the later TFTP failure self-explanatory in logs."""
    if modem_host and is_ipv4(modem_host):
        ip = probe_ip(modem_host)
        if ip and ip != LOOPBACK:
            return ip
    for ip in list_local_ips(extra_targets=[modem_host] if modem_host else ()):
        if ip != LOOPBACK:
            return ip
    return LOOPBACK
