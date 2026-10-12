"""Modem auto-probe watcher (v0.9.0).

A daemon thread that probes the modem address every few seconds (cheap TCP
connect on the telnet/web ports). On a DOWN→UP transition it runs a full
telnet detect; when the detected model matches the model selected in the GUI,
it fires `on_match(info)` — the GUI then starts the 10-second auto-apply
countdown for the default profile.

Safety rails:
  * skips every cycle while a GUI operation is busy (never pokes a modem
    that is mid-apply/reboot);
  * the target host is re-read from the GUI every cycle (editable in-app);
  * a modem that was already auto-configured in this session (same serial)
    never triggers a second auto-apply — the post-reboot UP transition after
    a successful apply would otherwise loop the whole flow;
  * every exception is swallowed — the watcher must never die or disturb
    the GUI thread.
"""
import socket
import threading


def _norm_model(x):
    """v0.16.1 — alphanumeric-only lowercase form: 'NZT-8120C' and
    'NZT 8120C' (the seed display name!) must compare equal; dashes,
    spaces and case made the containment check miss this exact pair."""
    import re as _re
    return _re.sub(r"[^a-z0-9]", "", str(x or "").lower())


def model_matches(detected, selected):
    """Case-insensitive containment match between the detected model name and
    the GUI's selected model display name ('Zoltrix HG8120C (V3R018)' vs
    'HG8120C' → True). v0.16.1 — non-alphanumeric-insensitive: the detected
    'NZT-8120C' now matches the display 'NZT 8120C (Internet Box)' too."""
    d = (detected or "").strip().lower()
    s = (selected or "").strip().lower()
    if not d or not s:
        return False
    base = s.split("(")[0].strip()  # drop the firmware hint part
    if d in base or base in d or d in s or s in d:
        return True
    dn, sn, bn = _norm_model(d), _norm_model(s), _norm_model(base)
    if not dn or not sn:
        return False
    return dn in bn or bn in dn or dn in sn or sn in dn


def _port_open(host, port, timeout=1.5):
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    except OSError:
        return False


class ModemWatcher(threading.Thread):
    """Poll the modem host; fire on_match when it connects and model-matches."""

    def __init__(self, host_fn, busy_fn, enabled_fn, selected_model_fn, detect_fn,
                 on_match, on_state=None, interval=5.0, probe_ports=(23, 80),
                 skip_serial_fn=None, on_skip=None):
        super().__init__(daemon=True)
        self.stop_event = threading.Event()
        self.host_fn = host_fn                # () -> modem address (GUI entry)
        self.busy_fn = busy_fn                # () -> bool, True while an op runs
        self.enabled_fn = enabled_fn          # () -> bool, GUI toggle
        self.selected_model_fn = selected_model_fn  # () -> display name
        self.detect_fn = detect_fn            # () -> detect dict (blocking, watcher thread)
        self.on_match = on_match              # (info) — matched modem connected
        self.on_state = on_state              # (up, info, matched) — optional
        self.skip_serial_fn = skip_serial_fn  # (serial) -> bool — v0.16.1 persistent guard
        self.on_skip = on_skip                # (info, serial) — v0.16.1 skip report
        self.interval = interval
        self.probe_ports = probe_ports
        self._applied_serials = set()         # serials already auto-applied this session
        self._fired_unknown = set()           # host+model keys fired with no readable serial
        self._prev_enabled = None
        self._lock = threading.Lock()

    # ---------- session-level auto-apply memory ----------
    def note_applied(self, serial):
        """Remember a serial that was auto-configured so the post-reboot
        transition does not re-trigger the whole flow."""
        serial = (serial or "").strip().upper()
        if not serial:
            return
        with self._lock:
            self._applied_serials.add(serial)

    def already_applied(self, serial):
        with self._lock:
            return (serial or "").strip().upper() in self._applied_serials

    def clear_unknown_keys(self):
        """Manual re-arm: forget the no-serial fire memory (serial-guarded
        modems are NOT forgotten — their protection is what prevents the
        post-reboot auto-apply loop)."""
        with self._lock:
            self._fired_unknown.clear()

    def stop(self):
        self.stop_event.set()

    # ---------- main loop ----------
    def run(self):
        was_up = False
        while not self.stop_event.wait(self.interval):
            try:
                enabled = bool(self.enabled_fn())
                if not self._prev_enabled and enabled:
                    self.clear_unknown_keys()  # manual re-arm via the GUI toggle
                self._prev_enabled = enabled
                if not enabled or self.busy_fn():
                    continue
                host = (self.host_fn() or "").strip()
                if not host:
                    continue
                up = any(_port_open(host, p) for p in self.probe_ports)
                if not up:
                    if was_up and self.on_state:
                        self.on_state(False, None, False)
                    was_up = False
                    continue
                if not was_up:
                    info, matched = None, False
                    try:
                        info = self.detect_fn()
                        matched = model_matches(info.get("model"), self.selected_model_fn())
                    except Exception:
                        matched = False
                    if self.on_state:
                        self.on_state(True, info, matched)
                    serial = ((info or {}).get("serial") or "").strip().upper()
                    if matched and info:
                        if serial:
                            if not self.already_applied(serial):
                                # v0.16.1 — persistent guard: a serial that was
                                # configured in ANY previous session (recorded
                                # in settings.json / seeded from backups) is
                                # never auto-reconfigured; manual Apply stays
                                # available. Report the skip once per UP edge.
                                if self.skip_serial_fn and self.skip_serial_fn(serial):
                                    if self.on_skip:
                                        try:
                                            self.on_skip(info, serial)
                                        except Exception:
                                            pass
                                else:
                                    self.on_match(info)
                        else:
                            # no readable serial → fire once per host+model so a
                            # successful apply's post-reboot UP cannot loop forever
                            key = "{}|{}".format(host, (info.get("model") or "").upper())
                            with self._lock:
                                fresh = key not in self._fired_unknown
                                if fresh:
                                    self._fired_unknown.add(key)
                            if fresh:
                                self.on_match(info)
                was_up = True
            except Exception:
                continue
