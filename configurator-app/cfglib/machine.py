"""Stable per-PC machine identity (v0.17.0).

One random, human-readable ID per computer, generated once and kept in
~/.configurator/machine_id.json — shared by the desktop app, the embedded
bridge service and the standalone agent, so every system running with the
same API key has exactly ONE stable identity the operator can refer to
("test this on M-7QK2X4P9AB") and the operator can never mix up systems.

Format: "M-" + 10 chars from a 32-symbol look-alike-free alphabet
(no I/L/O/0/1) — safe to read aloud or type.
"""
import json
import os
import socket
import time

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_FILE = "machine_id.json"


def _dir(base=None):
    # base, when given, IS the .configurator dir (Storage.base); otherwise
    # derive the default home location.
    d = str(base) if base else os.path.join(os.path.expanduser("~"), ".configurator")
    os.makedirs(d, exist_ok=True)
    return d


def _secrets_choice(n):
    """Random pick without importing the secrets module at module load."""
    import secrets
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def machine_id(base=None):
    """Return the stable machine ID, creating it on first call.

    Never raises — a fallback ID derived from the hostname is returned if
    the home directory is not writable (worst case the ID is still unique
    per hostname)."""
    try:
        p = os.path.join(_dir(base), _FILE)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            mid = str(d.get("machine_id") or "")
            if mid.startswith("M-") and len(mid) >= 6:
                return mid
        mid = "M-" + _secrets_choice(10)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"machine_id": mid,
                       "host": socket.gethostname(),
                       "created_at": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=1)
        return mid
    except Exception:  # noqa: BLE001 — identity must never break startup
        return "M-" + "".join(c for c in socket.gethostname().upper() if c.isalnum())[:10] or "M-UNKNOWN"


def describe(base=None):
    """{machine_id, host, created_at} for display / heartbeat meta."""
    try:
        p = os.path.join(_dir(base), _FILE)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            if d.get("machine_id"):
                return {"machine_id": str(d["machine_id"]),
                        "host": str(d.get("host") or socket.gethostname()),
                        "created_at": str(d.get("created_at") or "")}
    except Exception:  # noqa: BLE001
        pass
    return {"machine_id": machine_id(base), "host": socket.gethostname(), "created_at": ""}
