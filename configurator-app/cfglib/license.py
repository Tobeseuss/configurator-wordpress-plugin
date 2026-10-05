"""Offline-first licensing (Principle 8).

Rules:
  * The app works FULLY OFFLINE after a successful sync — every modem
    operation (detect/apply/backup/restore) needs only the LAN and the
    locally cached db.json; the server is never required for daily work.
  * The API key doubles as a LICENSE: the user must contact the server at
    least once per interval (default 30 days, policy comes from the server)
    — any authenticated call (handshake / sync / license check-in) counts.
  * In the last `grace_days` (default 7) the UI warns on every start.
  * After the interval expires without any check-in, the app LOCKS itself:
    only the renewal window stays available (connection code + renew button,
    which needs internet). A successful renewal unlocks everything again.
  * The lock is a soft lock (local timestamp in license.json) — it is about
    enforcing the update discipline, not cryptographic DRM.
"""
import json
import math
import time
from datetime import datetime, timezone

DEFAULT_INTERVAL_DAYS = 30
DEFAULT_GRACE_DAYS = 7

FRESH = "fresh"        # never checked in (new install) — not blocked, sync required
OK = "ok"              # plenty of days left
WARNING = "warning"    # within the last grace_days of the interval
EXPIRED = "expired"    # interval passed with no check-in → app is locked


class License:
    """Local license state, persisted in <base>/license.json."""

    def __init__(self, storage, interval_days=None, grace_days=None):
        self.storage = storage
        self.data = self._load()
        # policy: explicit args > persisted values (from the server) > defaults
        self.interval_days = int(interval_days or self.data.get("interval_days") or DEFAULT_INTERVAL_DAYS)
        self.grace_days = int(grace_days if grace_days is not None else self.data.get("grace_days", DEFAULT_GRACE_DAYS))

    # ---------- persistence ----------
    def _path(self):
        return self.storage.base / "license.json"

    def _load(self):
        p = self._path()
        if not p.is_file():
            return {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (ValueError, OSError):
            return {}

    def _save(self):
        self._path().write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- check-in ----------
    def record_check(self, server_time=None, interval_days=None, grace_days=None):
        """Record a successful authenticated server contact (handshake/sync/license)."""
        if interval_days:
            try:
                self.interval_days = max(1, int(interval_days))
            except (TypeError, ValueError):
                pass
        if grace_days is not None:
            try:
                self.grace_days = max(0, int(grace_days))
            except (TypeError, ValueError):
                pass
        self.data = {
            "last_check_local": time.time(),  # local epoch — used for elapsed days
            "last_check_server": (server_time or "")[:24],
            "interval_days": self.interval_days,
            "grace_days": self.grace_days,
            "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        self._save()

    # ---------- state ----------
    def seconds_left(self):
        """Seconds until lock; None if never checked in (fresh install)."""
        last = self.data.get("last_check_local") or 0
        try:
            last = float(last)
        except (TypeError, ValueError):
            return None
        if last <= 0:
            return None
        return self.interval_days * 86400.0 - (time.time() - last)

    def days_left(self):
        sl = self.seconds_left()
        return None if sl is None else max(0, int(math.ceil(sl / 86400.0)))

    def state(self):
        sl = self.seconds_left()
        if sl is None:
            return FRESH
        if sl <= 0:
            return EXPIRED
        if sl <= self.grace_days * 86400.0:
            return WARNING
        return OK

    def is_blocked(self):
        return self.state() == EXPIRED

    # ---------- server policy ----------
    def apply_policy(self, policy):
        """Adopt interval/grace/server-time from a server payload (license block)."""
        if not isinstance(policy, dict):
            return
        self.record_check(
            server_time=policy.get("server_time"),
            interval_days=policy.get("interval_days") or self.interval_days,
            grace_days=policy.get("grace_days") if policy.get("grace_days") is not None else self.grace_days,
        )
