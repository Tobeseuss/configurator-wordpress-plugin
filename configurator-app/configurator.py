"""Configurator — desktop app (Tkinter GUI, stdlib only).

First run: asks for the combined CONNECTION CODE (API address + key, one string —
like a QR payload but textual; from the panel: Users & API keys). Stored in
~/.configurator/credentials.json, not asked again unless removed manually.
Then downloads models/profiles from the site (sync) and applies them LOCALLY
over telnet — fully offline capable.

Clipboard: copy/cut/paste/select-all via keyboard (Ctrl+C/V/X/A) works on every
field, and right-click shows a context menu with the same actions.

Principle 8 (offline-first + monthly licensing):
  * After the first successful sync the app needs NO internet: detect/apply/
    backup/restore all run from local data over the LAN.
  * The API key doubles as a license: every successful handshake/sync/license
    call renews it for the server-provided interval (default 30 days). Within
    the last grace days the status bar warns; after expiry the app opens in a
    minimal RENEWAL window (internet required once) and the main UI is locked.
  * When online, a copy of each local backup bundle is ALSO uploaded to the
    site (best-effort); offline this step is silently skipped — never fatal.
"""
import json
import gzip
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

from cfglib import api as cfg_api
from cfglib import engine as cfg_engine
from cfglib import i18n as cfg_i18n
from cfglib import machine as cfg_machine
from cfglib import sound as cfg_sound
from cfglib import watcher as cfg_watcher
from cfglib import __version__ as APP_VERSION
from cfglib.bridgesvc import EmbeddedBridge, load_bridge_settings, save_bridge_settings
from cfglib.lanip import is_ipv4, list_local_ips
from cfglib.license import License
from cfglib.storage import SessionLog, Storage, check_app_integrity


def enable_clipboard(root):
    """Keyboard shortcuts for copy/cut/paste/select-all on EVERY widget.

    Bound via bind_all and returning 'break' so the default class bindings
    don't run a second time (double paste on Windows). Also covers widgets
    created later.
    """
    def focused():
        return root.focus_get()

    def via_event(name):
        def handler(e):
            w = focused()
            if w is not None:
                try:
                    w.event_generate(name)
                except tk.TclError:
                    pass
            return "break"
        return handler

    def copy_handler(e):
        w = focused()
        if w is None:
            return "break"
        cls = getattr(w, "winfo_class", lambda: "")()
        try:
            if cls in ("Entry", "TEntry"):
                data = w.get()
                if w.selection_present():
                    data = w.selection_get()
                w.clipboard_clear()
                w.clipboard_append(data)
            elif cls in ("Text", "tkText"):
                data = w.get("sel.first", "sel.last") if w.tag_ranges("sel") else w.get("1.0", "end-1c")
                w.clipboard_clear()
                w.clipboard_append(data)
        except tk.TclError:
            pass
        return "break"

    def cut_handler(e):
        w = focused()
        if w is None:
            return "break"
        try:
            copy_handler(e)
            if w.selection_present():
                w.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        return "break"

    def paste_handler(e):
        w = focused()
        if w is None:
            return "break"
        try:
            data = w.clipboard_get()
        except tk.TclError:
            return "break"
        try:
            if w.selection_present():
                w.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        try:
            w.insert(tk.INSERT, data)
        except tk.TclError:
            pass
        return "break"

    def select_all_handler(e):
        w = focused()
        if w is None:
            return "break"
        cls = getattr(w, "winfo_class", lambda: "")()
        try:
            if cls in ("Entry", "TEntry"):
                w.select_range(0, tk.END)
            elif cls in ("Text", "tkText"):
                w.tag_add("sel", "1.0", "end-1c")
        except tk.TclError:
            pass
        return "break"

    root.bind_all("<Control-c>", copy_handler)
    root.bind_all("<Control-C>", copy_handler)
    root.bind_all("<Control-v>", paste_handler)
    root.bind_all("<Control-V>", paste_handler)
    root.bind_all("<Control-x>", cut_handler)
    root.bind_all("<Control-X>", cut_handler)
    root.bind_all("<Control-a>", select_all_handler)
    root.bind_all("<Control-A>", select_all_handler)
    root.bind_all("<Control-y>", paste_handler)  # X11 convention


def attach_context_menu(widget, t):
    """Right-click context menu (copy/cut/paste/select-all) on a widget."""
    menu = tk.Menu(widget, tearoff=0)

    def paste_cmd():
        try:
            data = widget.clipboard_get()
        except tk.TclError:
            return
        try:
            if widget.selection_present():
                widget.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        try:
            widget.insert(tk.INSERT, data)
        except tk.TclError:
            pass

    def has_selection():
        try:
            if widget.winfo_class() in ("Text", "tkText"):
                return bool(widget.tag_ranges("sel"))
            return bool(widget.selection_present())
        except tk.TclError:
            return False

    def can_paste():
        try:
            return bool(widget.clipboard_get())
        except tk.TclError:
            return False

    def popup(e):
        menu.delete(0, "end")
        menu.add_command(label=t("copy"), command=lambda: widget.event_generate("<<Copy>>"), state="normal" if has_selection() else "disabled")
        try:
            if widget.winfo_class() == "Entry":
                menu.add_command(label=t("cut"), command=lambda: widget.event_generate("<<Cut>>"), state="normal" if has_selection() else "disabled")
        except tk.TclError:
            pass
        menu.add_command(label=t("paste"), command=paste_cmd, state="normal" if can_paste() else "disabled")
        menu.add_command(label=t("select_all"), command=lambda: widget.event_generate("<<SelectAll>>"))
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()
        return "break"

    widget.bind("<Button-3>", popup)
    widget.bind("<Button-2>", popup)  # macOS middle-click convention


class App:
    # default auto-apply profile hints: 'yara' (+ its Persian spelling, kept as
    # escapes so the source stays ASCII — v0.8.3 English-only policy)
    YARA_HINTS = ("yara", "\u06CC\u0627\u0631\u0627")

    def __init__(self):
        self.storage = Storage()
        self.creds = self.storage.load_creds()
        self.db = self.storage.load_db()
        self.engine = None
        self.busy = False
        # v0.16.7 — persistent session log: every GUI line lands in
        # ~/.configurator/logs/session-*.log and survives the window, so no
        # failure is ever invisible again (field law: 'why do I have to remind
        # you about the same problem every version?').
        self._slog = None
        self._slog_t0 = time.time()
        try:
            self._slog = SessionLog(self.storage.base / "logs")
            self._slog.header([
                "Configurator session — app v{}".format(APP_VERSION),
                "python: {}".format(sys.version.split()[0]),
                "host: {}".format(os.environ.get("COMPUTERNAME", "?")),
                # v0.17.0 — stable machine identity: report sessions by the ID
                # the operator sees in the title bar, never by "a PC".
                "machine: {} ({})".format(cfg_machine.machine_id(str(self.storage.base)),
                                          os.environ.get("COMPUTERNAME", "?")),
            ])
        except Exception:  # noqa: BLE001 — logging must never block startup
            self._slog = None
        # v0.16.7 — install integrity self-check: a partially-deployed app
        # (new cfglib + old GUI, antivirus quarantine, interrupted copy) used
        # to reproduce 'already-fixed' bugs forever; with app_manifest.json
        # next to configurator.py every startup proves the file set.
        self._integrity_problems = []
        try:
            _app_root = os.path.dirname(os.path.abspath(__file__))
            self._integrity_problems, self._integrity_checked = check_app_integrity(_app_root)
            if self._slog is not None:
                self._slog.write("# integrity: {} file(s) checked, {} problem(s)".format(
                    self._integrity_checked, len(self._integrity_problems)))
        except Exception as e:  # noqa: BLE001 — never block startup
            self._integrity_problems = ["check error: {}".format(e)]
        self.license = License(self.storage)
        # v0.16.1 — one-time backfill of the persistent auto-apply guard from
        # existing serial-keyed backup bundles (modems configured in past
        # sessions are protected immediately).
        try:
            self.storage.backfill_applied_serials()
        except Exception:  # noqa: BLE001 — never block startup
            pass

        self.root = tk.Tk()
        self.root.title("{}  ·  v{}  ·  {}".format(cfg_i18n.I18n.t("app_title"), APP_VERSION,
                                                    cfg_machine.machine_id(str(self.storage.base))))
        self.root.geometry("880x640")
        enable_clipboard(self.root)

        if not self.creds:
            self.show_connect_dialog()
        if self.creds and self.license.is_blocked():
            # Principle 8 — renewal interval passed; only the renewal window opens (internet needed once)
            self.show_license_window()
            return
        self.build_ui()
        self.set_status()
        self.notify_license_state()
        # v0.16.7 — persistent-log location + integrity verdict, always visible
        try:
            self._log_startup_notes()
        except Exception:  # noqa: BLE001 — notices must never block startup
            pass
        # v0.17.0 — embedded dev bridge (the standalone agent, merged): one
        # program instead of two. Started automatically from the SAME saved
        # key; a stable machine ID identifies this PC when several systems
        # share one key.
        self._bridge = None
        try:
            self._start_bridge()
        except Exception:  # noqa: BLE001 — bridge must never block startup
            pass

    # ---------- clipboard helpers ----------
    def paste_from_clipboard(self, entry):
        try:
            data = entry.clipboard_get()
        except tk.TclError:
            return
        entry.delete(0, tk.END)
        entry.insert(0, data.strip())

    # ---------- connect dialog (first run / manual reset) ----------
    def show_connect_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("{}  ·  v{}".format(cfg_i18n.I18n.t("app_title"), APP_VERSION))
        dlg.geometry("660x490")
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=cfg_i18n.I18n.t("connection_code")).grid(row=0, column=0, sticky="w")
        code = ttk.Entry(frm, width=58)
        code.grid(row=1, column=0, columnspan=2, pady=4, sticky="we")
        if self.creds:
            code.insert(0, "{}#{}".format(self.creds.get("api_base", ""), self.creds.get("api_key", "")))
        ttk.Button(frm, text=cfg_i18n.I18n.t("paste"), command=lambda: self.paste_from_clipboard(code)).grid(
            row=1, column=2, padx=6)
        ttk.Label(frm, text=cfg_i18n.I18n.t("connection_code_hint"), wraplength=560, foreground="#555").grid(
            row=2, column=0, columnspan=3, sticky="w")
        ttk.Label(frm, text=cfg_i18n.I18n.t("connection_code_example"), foreground="#888").grid(
            row=3, column=0, columnspan=3, sticky="w")
        status = ttk.Label(frm, text="")
        status.grid(row=5, column=0, columnspan=3)
        frm.columnconfigure(0, weight=1)
        attach_context_menu(code, cfg_i18n.I18n.t)

        def run_diag():
            """Step-by-step connection diagnosis — v0.7.2 (added after the connection bug report)."""
            if diag_busy["on"]:
                return
            raw = code.get().strip()
            try:
                base, key = cfg_api.parse_connection_code(raw)
                if not base and self.creds:
                    base = self.creds.get("api_base", "")
                if not base or not key:
                    status.config(text=cfg_i18n.I18n.t("invalid_code"))
                    return
            except Exception as e:
                status.config(text=str(e))
                return
            diag_busy["on"] = True
            client = cfg_api.ApiClient(base, key)
            report.config(state="normal")
            report.delete("1.0", "end")
            report.insert("end", "— " + cfg_i18n.I18n.t("diag_running") + "\n")
            report.see("end")
            report.config(state="disabled")

            def put(line):
                def app():
                    report.config(state="normal")
                    report.insert("end", line + "\n")
                    report.see("end")
                    report.config(state="disabled")
                dlg.after(0, app)

            def worker():
                ok_all = True
                try:
                    for st in client.diagnose_iter():
                        if st.get("ok"):
                            mark = "⚠ " if st.get("warn") else "✓ "
                        else:
                            mark, ok_all = "✗ ", False
                        label = cfg_i18n.I18n.t("diag_step_" + st["step"])
                        if st.get("kind"):
                            label += " — " + cfg_i18n.I18n.t("diag_" + st["kind"])
                        if st.get("detail"):
                            label += "  [{}]".format(st["detail"])
                        put(mark + label)
                except Exception as e:  # noqa: BLE001 — diagnosis must never crash the dialog
                    put("✗ {}: {}".format(cfg_i18n.I18n.t("diag_error"), e))
                    ok_all = False
                put(cfg_i18n.I18n.t("diag_verdict_ok") if ok_all else cfg_i18n.I18n.t("diag_verdict_fail"))
                diag_busy["on"] = False

            threading.Thread(target=worker, daemon=True).start()

        diag_busy = {"on": False}

        def save():
            raw = code.get().strip()
            if not raw:
                status.config(text=cfg_i18n.I18n.t("invalid_code"))
                return
            try:
                base, key = cfg_api.parse_connection_code(raw)
                if not base and self.creds:
                    base = self.creds.get("api_base", "")  # key-only paste → keep saved address
                if not base:
                    status.config(text=cfg_i18n.I18n.t("invalid_code"))
                    return
                client = cfg_api.ApiClient(base, key)
                hs = client.handshake()
            except Exception as e:
                status.config(text=str(e))
                return
            self.storage.save_creds(base, key)
            self.creds = self.storage.load_creds()
            self.license.apply_policy(hs.get("license"))  # Principle 8 — successful connect = renewal
            warn = client.transport_warning()  # v0.8.1 — SSL-tolerant
            if warn:
                messagebox.showwarning(cfg_i18n.I18n.t("conn_warn_title"), warn)
            messagebox.showinfo("", cfg_i18n.I18n.t("code_saved"))
            dlg.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=4, column=0, columnspan=3, sticky="w", pady=8)
        ttk.Button(btns, text=cfg_i18n.I18n.t("connect"), command=save).pack(side="left")
        ttk.Button(btns, text=cfg_i18n.I18n.t("diagnose"), command=run_diag).pack(side="left", padx=8)

        ttk.Label(frm, text=cfg_i18n.I18n.t("diag_report"), foreground="#555").grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(10, 0))
        report = scrolledtext.ScrolledText(frm, height=9, font=("Consolas", 9), state="disabled")
        report.grid(row=7, column=0, columnspan=3, sticky="we")

        dlg.bind("<Return>", lambda e: save())

    # ---------- main UI ----------
    def build_ui(self):
        # v0.9.0 — toggles + watcher state (plain attrs so the watcher thread
        # never touches Tk — only callbacks marshalled through root.after do)
        self._countdown_token = None
        self.sound_var = tk.BooleanVar(value=bool(int(self.storage.get_setting("sound_enabled", 1) or 0)))
        self._sound_enabled = self.sound_var.get()
        self.auto_watch_var = tk.BooleanVar(value=bool(int(self.storage.get_setting("auto_watch", 1) or 0)))
        self._watch_enabled = self.auto_watch_var.get()

        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text=cfg_i18n.I18n.t("refresh_db"), command=self.refresh_db).pack(side="left")
        self.status_lbl = ttk.Label(top, text="")
        self.status_lbl.pack(side="left", padx=12)
        ttk.Checkbutton(top, text=cfg_i18n.I18n.t("auto_watch"), variable=self.auto_watch_var,
                        command=self._on_toggle_watch).pack(side="right")
        ttk.Checkbutton(top, text=cfg_i18n.I18n.t("sound_alerts"), variable=self.sound_var,
                        command=self._on_toggle_sound).pack(side="right", padx=(0, 14))
        menubar = tk.Menu(self.root)
        m = tk.Menu(menubar, tearoff=0)
        m.add_command(label=cfg_i18n.I18n.t("reset_creds"), command=self.reset_creds)
        m.add_command(label=cfg_i18n.I18n.t("open_log"), command=self._open_install_log)
        # v0.16.1 — operator re-arm for the persistent auto-apply guard
        m.add_command(label=cfg_i18n.I18n.t("rearm_auto"), command=self._rearm_auto_apply)
        # v0.17.0 — the merged dev bridge (built-in agent) settings
        m.add_command(label=cfg_i18n.I18n.t("bridge_menu"), command=self.show_bridge_dialog)
        m.add_separator()
        m.add_command(label=cfg_i18n.I18n.t("exit"), command=self.root.destroy)
        menubar.add_cascade(label="⚙", menu=m)
        self.root.config(menu=menubar)

        # v0.17.0 — always-visible machine ID + bridge state (one glance:
        # which system am I on, and is the built-in agent polling?)
        self.bridge_lbl = ttk.Label(top, text="", foreground="#0a6")
        self.bridge_lbl.pack(side="right", padx=(0, 14))

        mid = ttk.Frame(self.root, padding=8)
        mid.pack(fill="both", expand=True)
        ttk.Label(mid, text=cfg_i18n.I18n.t("models")).grid(row=0, column=0, sticky="w")
        self.model_box = ttk.Combobox(mid, state="readonly", width=34)
        self.model_box.grid(row=1, column=0, sticky="we", pady=3)
        self.model_box.bind("<<ComboboxSelected>>", self._on_model_pick)

        ttk.Label(mid, text=cfg_i18n.I18n.t("profiles")).grid(row=2, column=0, sticky="w")
        self.profile_box = ttk.Combobox(mid, state="readonly", width=34)
        self.profile_box.grid(row=3, column=0, sticky="we", pady=3)
        self.profile_box.bind("<<ComboboxSelected>>", lambda e: self._cancel_countdown())

        ttk.Label(mid, text=cfg_i18n.I18n.t("host")).grid(row=0, column=1, sticky="w", padx=(16, 0))
        self.host_entry = ttk.Entry(mid, width=18)
        self.host_entry.insert(0, "192.168.100.1")
        self.host_entry.grid(row=1, column=1, sticky="w", padx=(16, 0))
        ttk.Button(mid, text=cfg_i18n.I18n.t("conn_test"), command=self.conn_test).grid(row=2, column=1, sticky="w", padx=(16, 0))
        ttk.Button(mid, text=cfg_i18n.I18n.t("detect"), command=self.detect).grid(row=3, column=1, sticky="w", padx=(16, 0))
        # v0.18.0 — modem identity (MAC / ONT authentication serial)
        ttk.Button(mid, text=cfg_i18n.I18n.t("identity_btn"), command=self.show_identity_dialog).grid(row=6, column=1, sticky="w", padx=(16, 0))
        ttk.Button(mid, text=cfg_i18n.I18n.t("fw_backup_btn"), command=self.fw_backup).grid(row=7, column=1, sticky="w", padx=(16, 0))

        # v0.8.2 — LAN IP used in the TFTP commands ('auto' = resolve via the
        # modem route; manual pick for exotic multi-NIC setups).
        ttk.Label(mid, text=cfg_i18n.I18n.t("lan_ip_label")).grid(row=4, column=1, sticky="w", padx=(16, 0))
        lan_row = ttk.Frame(mid)
        lan_row.grid(row=5, column=1, sticky="w", padx=(16, 0))
        self.lan_ip_box = ttk.Combobox(lan_row, width=16)
        self.lan_ip_box.pack(side="left")
        self.lan_ip_box.bind("<<ComboboxSelected>>", self._on_lan_ip_pick)
        ttk.Button(lan_row, text="↻", width=3, command=self.refresh_lan_ips).pack(side="left", padx=(4, 0))
        self.host_entry.bind("<FocusOut>", lambda e: self.refresh_lan_ips())
        self.host_entry.bind("<KeyRelease>", lambda e: self._on_host_typed())

        ttk.Button(mid, text=cfg_i18n.I18n.t("apply"), command=self.apply_profile).grid(
            row=4, column=0, rowspan=2, sticky="we", pady=8)

        mid.columnconfigure(0, weight=1)

        # v0.10.0 — Batch (Excel) row + tool windows
        batchf = ttk.Frame(self.root, padding=(8, 0))
        batchf.pack(fill="x")
        ttk.Button(batchf, text=cfg_i18n.I18n.t("batch_make_template"),
                   command=self._make_batch_template).pack(side="left")
        ttk.Button(batchf, text=cfg_i18n.I18n.t("batch_load"),
                   command=self._load_batch).pack(side="left", padx=(6, 0))
        ttk.Button(batchf, text=cfg_i18n.I18n.t("batch_browse"),
                   command=self._browse_batch).pack(side="left", padx=(6, 0))
        self.batch_lbl = ttk.Label(batchf, text=cfg_i18n.I18n.t("batch_none_loaded"), foreground="#555")
        self.batch_lbl.pack(side="left", padx=12)
        ttk.Button(batchf, text=cfg_i18n.I18n.t("profiles_window_title").split(" —")[0],
                   command=self._open_profiles).pack(side="right")
        ttk.Button(batchf, text=cfg_i18n.I18n.t("backups_window_title").split(" —")[0],
                   command=self._open_backups).pack(side="right", padx=(0, 6))

        ttk.Label(self.root, text=cfg_i18n.I18n.t("log"), padding=(8, 0)).pack(anchor="w")
        self.log_box = scrolledtext.ScrolledText(self.root, height=16, font=("Consolas", 9))
        self.log_box.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        self.progress = ttk.Progressbar(self.root, mode="determinate")
        self.progress.pack(fill="x", padx=8, pady=(0, 8))

        attach_context_menu(self.host_entry, cfg_i18n.I18n.t)
        attach_context_menu(self.lan_ip_box, cfg_i18n.I18n.t)
        attach_context_menu(self.log_box, cfg_i18n.I18n.t)

        self.refresh_lan_ips()
        self.reload_models()  # (also refreshes the v0.16.3 guard fingerprint)
        self._watch_host = self.host_entry.get().strip()
        self._watch_model = self.model_box.get() or ""
        self._watcher = cfg_watcher.ModemWatcher(
            host_fn=lambda: self._watch_host,
            busy_fn=lambda: self.busy,
            enabled_fn=lambda: self._watch_enabled,
            selected_model_fn=lambda: self._watch_model,
            detect_fn=self._watch_detect,
            on_match=self._on_modem_match,
            on_state=self._on_modem_state,
            interval=5.0,
            # v0.16.1/v0.16.3 — persistent, PROFILE-AWARE guard: a serial is
            # skipped only while the profile that would be applied is
            # unchanged since its last successful apply; manual Apply stays
            # available always.
            skip_serial_fn=self._auto_should_skip,
            on_skip=self._on_auto_apply_skip,
        )
        self._watcher.start()

        # v0.16.1 — AUTO-SYNC at startup: the app used to run on whatever
        # db.json was cached (field report: 4-day-old cache → profile edits on
        # the panel never reached the app and new models were missing). The
        # background refresh right after the window shows keeps models +
        # profiles fresh without any operator action; offline it logs and
        # falls back to the local db exactly like the manual button.
        if self.creds:
            self.root.after(1200, self.refresh_db)

    # ---------- v0.16.1/v0.16.3 — persistent auto-apply guard ----------
    @staticmethod
    def _profile_fp(model, profile):
        """Fingerprint of (model, profile) — the identity the v0.16.3 guard
        compares. Any operator-visible edit to the profile data (or a model/
        profile switch) changes it; a plain re-plug of the same modem does
        not. Must never raise."""
        try:
            import hashlib
            payload = {
                "model": ((model or {}).get("base_model")
                          or (model or {}).get("display_name") or ""),
                "profile": (profile or {}).get("name") or "",
                "data": (profile or {}).get("data") or {},
            }
            blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
            return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]
        except Exception:  # noqa: BLE001 — a broken fingerprint degrades to re-apply
            return ""

    def _default_profile_fp(self):
        """Fingerprint of the profile the AUTO-APPLY would use right now:
        the Yara (default) profile of the selected model, resolved from the
        synced db without touching any Tk widget (watcher-thread safe)."""
        db = self.storage.load_db() or {}
        models = db.get("models") or []
        want = (getattr(self, "_watch_model", "") or "").strip().lower()
        # the combobox shows "display (sw_hint)" — compare the display part
        want_disp = want.split("(")[0].strip()
        model = None
        for m in models:
            name = (m.get("display_name") or m.get("base_model") or "").strip().lower()
            if want_disp and (want_disp == name or want_disp in name or name in want_disp):
                model = m
                break
        model = model or (models[0] if models else None)
        if not model:
            return ""
        mid = model.get("id")
        pool = [p for p in (db.get("assignments", []) + db.get("profiles", []))
                if p.get("model_id") == mid]
        pick = None
        for p in pool:
            nm = (p.get("name") or "").lower()
            if any(h in nm for h in self.YARA_HINTS):
                pick = p
                break
        pick = pick or (pool[0] if pool else None)
        if not pick:
            return ""
        return self._profile_fp(model, pick)

    def _refresh_default_fp(self):
        """UI-thread: cache the fingerprint of the auto-apply profile so the
        watcher thread never reads the db file mid-sync."""
        try:
            self._default_fp = self._default_profile_fp()
        except Exception:  # noqa: BLE001
            self._default_fp = ""

    def _auto_should_skip(self, serial):
        """Watcher thread → True = this serial must NOT be auto-configured.

        v0.16.3 semantics (field report: after the 0.16.1/0.16.2 profile
        changes every previously-configured modem was skipped forever and
        'nothing configures anymore'):
          * unknown serial                → run
          * stored fingerprint == current → skip (unchanged re-plug)
          * stored fingerprint empty      → run ONCE (legacy/backfilled entry;
            a bare serial cannot prove the modem matches the latest profile)
          * fingerprint differs           → run (the profile changed — the
            operator's edit must reach the modem)"""
        try:
            marks = self.storage.applied_marks()
        except Exception:  # noqa: BLE001 — the guard must never break the watcher
            return False
        mark = marks.get((serial or "").strip().upper())
        if mark is None:
            return False
        fp = getattr(self, "_default_fp", "") or ""
        if fp and mark.get("fp") == fp:
            return True
        if fp:  # legacy empty mark or profile changed → re-provision now
            def ui():
                if self._watch_enabled:
                    self.log("↺ " + cfg_i18n.I18n.t("auto_reapply_fmt").format(serial=serial))
            try:
                self.root.after(0, ui)
            except (RuntimeError, tk.TclError):
                pass
        return False

    def _on_auto_apply_skip(self, info, serial):
        """Watcher thread → a matched modem was skipped (already configured)."""
        def ui():
            if not self._watch_enabled:
                return
            self._play("detect_ok")
            self.log("⏭ " + cfg_i18n.I18n.t("auto_skip_fmt").format(
                model=info.get("model", "?"), serial=serial))
        try:
            self.root.after(0, ui)
        except (RuntimeError, tk.TclError):
            pass

    def _rearm_auto_apply(self):
        """Operator re-arm: forget the persistent auto-applied serials so the
        watcher may auto-configure those modems again."""
        try:
            n = len(self.storage.applied_marks())
            self.storage.forget_applied_serials()
            self.log("↺ " + cfg_i18n.I18n.t("rearm_done_fmt").format(n=n))
        except Exception as e:  # noqa: BLE001
            self.log("✗ re-arm: {}".format(e))

    # ---------- LAN IP (v0.8.2) ----------
    def refresh_lan_ips(self, keep=None):
        """(Re)list local IPv4s — modem-routed interface first. Keeps the
        current selection when still valid, else falls back to the saved pick
        or 'auto'.

        v0.20.2 — a SAVED manual IP that is no longer one of this PC's
        addresses must NOT silently win (field-proven 2026-11-25: settings
        held 192.168.100.56 while the modem NIC was 192.168.100.53 — every
        TFTP transfer then timed out blaming the firewall). A saved pick now
        survives only while it still exists on an interface; only a pick made
        in THIS session (keep/cur — the operator just typed it) may point
        outside the probe list."""
        host = self.host_entry.get().strip()
        ips = [ip for ip in list_local_ips(host) if ip != "127.0.0.1"] or ["127.0.0.1"]
        values = ["auto"] + ips
        self.lan_ip_box["values"] = values
        cur = (self.lan_ip_box.get() or "").strip() if hasattr(self, "lan_ip_box") else ""
        saved = (self.storage.get_setting("lan_ip") or "").strip()
        pick = "auto"
        for cand, typed_this_session in ((keep, True), (cur, True), (saved, False)):
            cand = (cand or "").strip()
            if cand == "auto" or cand in ips:
                pick = cand
                break
            if typed_this_session and is_ipv4(cand):  # fresh manual entry honored as typed
                pick = cand
                break
        if is_ipv4(saved) and saved not in ips and pick == "auto":
            # persist the cleanup so the dead address stops resurfacing
            self.storage.set_setting("lan_ip", None)
        self.lan_ip_box.set(pick)

    def _on_lan_ip_pick(self, _event=None):
        val = (self.lan_ip_box.get() or "auto").strip()
        self.storage.set_setting("lan_ip", None if val == "auto" else val)

    def _selected_wp_ip(self):
        """None → Engine auto-resolves via the modem route (v0.8.2)."""
        val = (self.lan_ip_box.get() if hasattr(self, "lan_ip_box") else "auto") or "auto"
        val = val.strip()
        return val if (val and val != "auto" and is_ipv4(val)) else None

    # ---------- audio + auto-apply watcher (v0.9.0) ----------
    def _play(self, name):
        """Audio feedback for the current stage — every stage has its own
        preset (see cfglib/sound.py). Silently skipped when disabled/offline."""
        if getattr(self, "_sound_enabled", False):
            cfg_sound.play(name)

    def _on_toggle_sound(self):
        self._sound_enabled = bool(self.sound_var.get())
        self.storage.set_setting("sound_enabled", 1 if self._sound_enabled else 0)
        if self._sound_enabled:
            self._play("detect_ok")  # audible confirmation that sound is back on

    def _on_toggle_watch(self):
        self._watch_enabled = bool(self.auto_watch_var.get())
        self.storage.set_setting("auto_watch", 1 if self._watch_enabled else 0)
        if not self._watch_enabled:
            self._cancel_countdown()

    def _on_model_pick(self, _event=None):
        self.load_profiles()
        self._watch_model = self.model_box.get() or ""
        self._watch_model_obj = self.current_model()
        self._refresh_default_fp()  # v0.16.3 — the guard tracks the selected model
        self._cancel_countdown()

    def _on_host_typed(self):
        self._watch_host = self.host_entry.get().strip()  # probe target is editable in-app
        self._cancel_countdown()

    def _watch_detect(self):
        """Blocking detect executed on the watcher thread (log kept silent).
        Uses only plain attributes — never touches Tk from this thread."""
        eng = cfg_engine.Engine(self._watch_host, getattr(self, "_watch_model_obj", None), log_cb=None)
        return eng.detect()

    def _on_modem_state(self, up, info, matched):
        def ui():
            if not up:
                self._cancel_countdown()
                self.log("ℹ " + cfg_i18n.I18n.t("watcher_down"))
            elif matched:
                pass  # on_match reports the full detail
            elif info:
                self.log("ℹ " + cfg_i18n.I18n.t("auto_mismatch_fmt").format(model=info.get("model", "?")))
            else:
                self.log("ℹ " + cfg_i18n.I18n.t("auto_undetected"))
        try:
            self.root.after(0, ui)
        except (RuntimeError, tk.TclError):
            pass

    def _on_modem_match(self, info):
        """Watcher thread → the modem just connected and its model matches the
        GUI selection: preselect the default (Yara) profile and start the
        10-second countdown. v0.10.0 — with a batch file loaded the NEXT
        PENDING row takes over (its profile column, or its inline fields)."""
        def ui():
            if not self._watch_enabled or self.busy:
                return
            batch_row = None
            if getattr(self, "_batch", None):
                batch_row = self._batch.next_pending()
            if batch_row is not None:
                self._batch_row = batch_row
                model = self.current_model()
                if model:
                    matched = self._select_batch_profile(batch_row)
                profile_name = (batch_row.get("profile") or "").strip() \
                    or ((self.current_profile() or {}).get("name") if self.current_profile() else "")
                self._play("modem_found")
                self.log("🔔 " + cfg_i18n.I18n.t("auto_armed_fmt").format(
                    model=info.get("model", "?"), serial=info.get("serial") or "—"))
                self.log("  " + cfg_i18n.I18n.t("batch_next_fmt").format(
                    rowno=batch_row.get("__rowno"), tag=(batch_row.get("tag") or "—")))
                self._start_auto_countdown(profile_name or "batch")
                return
            profile_name = self._select_default_profile()
            if not profile_name:
                self.log("⚠ " + cfg_i18n.I18n.t("auto_profile_missing"))
                return
            self._play("modem_found")
            self.log("🔔 " + cfg_i18n.I18n.t("auto_armed_fmt").format(
                model=info.get("model", "?"), serial=info.get("serial") or "—"))
            self._start_auto_countdown(profile_name)
        try:
            self.root.after(0, ui)
        except (RuntimeError, tk.TclError):
            pass

    def _select_batch_profile(self, row):
        """If the batch row names a profile, select it in the combobox so the
        countdown shows what will be applied; inline-field rows keep whatever
        is selected (the row fields override at apply time)."""
        pname = (row.get("profile") or "").strip()
        if not pname:
            return
        pmap = getattr(self, "_profile_map", []) or []
        items = list(self.profile_box["values"] or [])
        for i, p in enumerate(pmap):
            if (p.get("name") or "").strip().lower() == pname.lower() and i < len(items):
                self.profile_box.current(i)
                return p

    def _select_default_profile(self):
        """Pick the default (Yara) profile for the selected model and select it
        in the combobox so the user SEES what will be auto-applied."""
        pmap = getattr(self, "_profile_map", []) or []
        items = list(self.profile_box["values"] or [])
        for i, p in enumerate(pmap):
            name = (p.get("name") or "").lower()
            if any(h in name for h in self.YARA_HINTS) and i < len(items):
                self.profile_box.current(i)
                return p.get("name")
        if pmap and items:
            self.profile_box.current(0)
            return pmap[0].get("name")
        return None

    def _countdown_secs(self):
        try:
            v = int(self.storage.get_setting("auto_countdown_s", 10))
        except (TypeError, ValueError):
            v = 10
        return max(3, min(60, v))

    def _start_auto_countdown(self, profile_name):
        self._countdown_token = {"on": True}
        token = self._countdown_token
        secs = self._countdown_secs()
        self.log("▶ " + cfg_i18n.I18n.t("auto_countdown_fmt").format(profile=profile_name, sec=secs))
        self._countdown_tick(token, profile_name, secs)

    def _countdown_tick(self, token, profile_name, remaining):
        if self._countdown_token is not token:
            return
        if remaining <= 0:
            self._countdown_token = None
            self._play("countdown_go")
            self.log("▶ " + cfg_i18n.I18n.t("auto_go_fmt").format(profile=profile_name))
            self.apply_profile()
            return
        self._play("countdown_tick")
        self.log(cfg_i18n.I18n.t("auto_tick_fmt").format(sec=remaining))
        self.root.after(1000, lambda: self._countdown_tick(token, profile_name, remaining - 1))

    def _cancel_countdown(self, reason="", silent=False):
        # v0.16.8 — any user takeover (model/host/watch change) also stops the
        # dead-web auto-completion watcher: the operator is driving now.
        rec = getattr(self, "_web_recovery_token", None)
        if rec is not None:
            self._web_recovery_token = None
            if not silent:
                self.log(cfg_i18n.I18n.t("web_recovery_cancelled"))
        if self._countdown_token is None:
            return
        self._countdown_token = None
        if silent:
            return
        self._play("countdown_cancel")
        if reason:
            self.log(cfg_i18n.I18n.t("auto_cancelled_reason_fmt").format(reason=reason))
        else:
            self.log(cfg_i18n.I18n.t("auto_cancelled"))

    # ---------- v0.16.8 — dead-web field mode + auto-completion ----------
    def _webdown_field_mode(self, err):
        """The web write layer is down (V3R016 warm-reboot law). v0.16.8 turns
        the old dead-end into a FIELD MODE: show the modem's audited state,
        the evidence-driven recovery ladder (rung 2 appears only when a FRESH
        boot is still dead), and arm the auto-completion loop — the app
        applies everything by itself the moment the web service answers."""
        audit = dict(getattr(err, "audit", {}) or {})
        self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), err))
        self._evidence("apply", err)
        self._play("apply_fail")
        parts = []
        if audit.get("uptime_s") is not None:
            parts.append(cfg_i18n.I18n.t("audit_uptime_fmt").format(s=audit["uptime_s"]))
        if audit.get("serial"):
            parts.append("SN={}".format(audit["serial"]))
        if audit.get("wifi_ssid"):
            parts.append("SSID={}".format(audit["wifi_ssid"]))
        if audit.get("voice_domain"):
            parts.append(cfg_i18n.I18n.t("audit_voice_fmt").format(d=audit["voice_domain"]))
        if parts:
            self.log("ℹ " + cfg_i18n.I18n.t("audit_line_fmt").format(audit=" | ".join(parts)))
        # evidence-driven escalation (v0.16.8 field law: a short unplug can
        # leave the unit quasi-warm; the reset button is the documented rung 2)
        serial = (audit.get("serial") or "").upper()
        attempts = getattr(self, "_webdown_attempts", None)
        if not isinstance(attempts, dict):
            attempts = {}
        n = attempts.get(serial, 0) + 1
        attempts[serial] = n
        self._webdown_attempts = attempts
        fresh_boot = (audit.get("uptime_s") or 0) < 900
        if n >= 2 and fresh_boot:
            self.log("⚠ " + cfg_engine.WEB_DOWN_ESCALATE_MSG)
            self.log(cfg_engine.WEB_DOWN_ESCALATE_FA)
        else:
            self.log(cfg_engine.WEB_LAYER_DOWN_FA)
        profile_name = ""
        try:
            profile_name = (self.current_profile() or {}).get("name") or ""
        except Exception:  # noqa: BLE001 — UI thread only reads
            pass
        self._arm_web_recovery(profile_name, serial)

    def _arm_web_recovery(self, profile_name, serial=""):
        """Poll the modem's web write layer every 30s with a CHEAP HTTP probe
        (no telnet, no login). The moment it answers, the normal auto-apply
        countdown runs and the whole profile is applied + verified without
        any further operator action. The watcher's own UP-edge path covers a
        full power-cycle; this loop covers the web layer coming back WITHOUT
        a port flap."""
        if getattr(self, "_web_recovery_token", None):
            return  # already armed
        if not self.auto_watch_var.get():
            return
        token = {"on": True, "profile": profile_name, "serial": (serial or "").upper()}
        self._web_recovery_token = token
        self.log("⟳ " + cfg_i18n.I18n.t("web_recovery_armed_fmt"))
        self.root.after(5000, lambda: self._web_recovery_tick(token, 0))

    def _web_recovery_tick(self, token, n):
        if self._web_recovery_token is not token:
            return
        if not self.auto_watch_var.get():
            self._web_recovery_token = None
            return
        if self.busy:
            self.root.after(10000, lambda: self._web_recovery_tick(token, n))
            return
        host = self.host_entry.get().strip()
        if not host:
            self.root.after(15000, lambda: self._web_recovery_tick(token, n))
            return

        def probe():
            try:
                alive = cfg_engine.web_write_alive(host)
            except Exception:  # noqa: BLE001 — probe must never raise
                alive = False
            self.root.after(0, lambda: self._web_recovery_after_probe(token, alive, n + 1))

        threading.Thread(target=probe, daemon=True).start()

    def _web_recovery_after_probe(self, token, alive, n):
        if self._web_recovery_token is not token:
            return
        if alive:
            self._web_recovery_token = None
            self.log("✓ " + cfg_i18n.I18n.t("web_recovery_alive_fmt"))
            self._play("detect_ok")
            # the persistent guard decides: an unchanged already-applied modem
            # is reported as skipped instead of re-applied (v0.16.3 law)
            serial = token.get("serial") or ""
            if serial and self._auto_should_skip(serial):
                self.log("ℹ " + cfg_i18n.I18n.t("web_recovery_skip_fmt").format(serial=serial))
                return
            if not self.busy:
                self._start_auto_countdown(token.get("profile") or "")
            return
        if n % 6 == 0:  # ~3 min heartbeat — oriented, not spammed
            self.log("⟳ " + cfg_i18n.I18n.t("web_recovery_wait_fmt"))
        self.root.after(30000, lambda: self._web_recovery_tick(token, n))

    # ---------- installation log (v0.9.0) ----------
    def _ask_install_info(self, info, profile_name):
        """Modal form after a successful apply: the operator enters the modem's
        installation address; serial + model + hw/sw + profile + date/time go
        into the Excel log (Documents/Configurator-Install-Log.xlsx)."""
        t = cfg_i18n.I18n.t
        self._play("form_prompt")
        dlg = tk.Toplevel(self.root)
        dlg.title(t("install_form_title"))
        dlg.geometry("540x340")
        dlg.transient(self.root)
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=t("install_form_hint"), wraplength=500, foreground="#555").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        def ro_row(r, label, value):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=2)
            e = ttk.Entry(frm, width=42, state="readonly")
            e.grid(row=r, column=1, sticky="we", pady=2)
            e.insert(0, value or "—")

        ro_row(1, t("install_serial"), (info or {}).get("serial"))
        ro_row(2, t("install_model"), (info or {}).get("model"))
        ro_row(3, t("install_profile"), profile_name)
        ttk.Label(frm, text=t("install_addr")).grid(row=4, column=0, sticky="w", pady=(8, 0))
        addr = ttk.Entry(frm, width=46)
        addr.grid(row=5, column=0, columnspan=2, sticky="we", pady=2)
        attach_context_menu(addr, t)
        hint_lbl = ttk.Label(frm, text="", foreground="#8a1f1f")
        hint_lbl.grid(row=6, column=0, columnspan=2, sticky="w")
        frm.columnconfigure(1, weight=1)

        def save():
            val = addr.get().strip()
            if not val:
                hint_lbl.config(text=t("install_need_addr"))
                addr.focus_set()
                return
            rec = {"serial": (info or {}).get("serial", ""), "model": (info or {}).get("model", ""),
                   "hw": (info or {}).get("hw", ""), "sw": (info or {}).get("sw", ""),
                   "profile": profile_name or "", "address": val,
                   "date": time.strftime("%Y-%m-%d"), "time": time.strftime("%H:%M:%S")}
            try:
                path, n = self.storage.append_install_record(rec)
            except Exception as e:  # noqa: BLE001 — the form must never crash the app
                hint_lbl.config(text=str(e))
                return
            self._play("saved")
            self.log("💾 " + t("install_saved_fmt").format(n=n, path=path))
            dlg.destroy()

        def skip():
            self.log("ℹ " + t("install_skipped"))
            dlg.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=7, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Button(btns, text=t("install_save"), command=save).pack(side="left")
        ttk.Button(btns, text=t("install_skip"), command=skip).pack(side="left", padx=8)
        addr.focus_set()
        dlg.bind("<Return>", lambda e: save())
        dlg.protocol("WM_DELETE_WINDOW", skip)

    def _open_install_log(self):
        path = self.storage.install_log_xlsx_path()
        if not path.exists():
            messagebox.showinfo("", cfg_i18n.I18n.t("log_missing"))
            return
        try:
            if os.name == "nt":
                os.startfile(str(path))  # noqa: S606 — opening the user's own log
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as e:
            messagebox.showerror("", str(e))

    # ---------- helpers ----------
    def log(self, text):
        # v0.16.7 — mirror every line into the persistent session log (the Tk
        # part is deferred to the UI thread; the file write is thread-safe).
        if getattr(self, "_slog", None) is not None:
            try:
                self._slog.write("[{:>7.1f}] {}".format(time.time() - self._slog_t0, text))
            except Exception:  # noqa: BLE001
                pass

        def append():
            self.log_box.insert("end", "{}\n".format(text))
            self.log_box.see("end")
        self.root.after(0, append)

    def _log_startup_notes(self):
        """v0.16.7 — one-time, always-visible notices: where the session log
        lives + the install integrity verdict."""
        if self._slog is not None:
            self.log(cfg_i18n.I18n.t("session_log_fmt").format(path=str(self._slog.path)))
        if self._integrity_problems:
            self.log(cfg_i18n.I18n.t("integrity_fail_fmt").format(
                n=len(self._integrity_problems),
                files="; ".join(self._integrity_problems[:6])))

    # ---------- embedded dev bridge (v0.17.0 — the merged agent) ----------
    def _start_bridge(self):
        """Start the built-in bridge agent if a key/config resolves.
        Replaces the separate cfg_agent.py window on this PC."""
        st = load_bridge_settings(str(self.storage.base))
        if not st or not st.get("enabled"):
            self._bridge = None
            self._bridge_tick()
            return
        if self._bridge is not None and self._bridge.is_alive():
            return
        self._bridge = EmbeddedBridge(st, log_cb=self.log,
                                      storage_base=str(self.storage.base),
                                      app_version=APP_VERSION)
        self._bridge.start()
        self.log("⇄ " + cfg_i18n.I18n.t("bridge_started_fmt").format(
            mid=self._bridge.mid, src=st.get("source", "")))
        if st.get("source") == "credentials.json":
            self.log("ℹ " + cfg_i18n.I18n.t("bridge_merged_note"))
        self._bridge_tick()

    def _bridge_tick(self):
        """Refresh the always-visible machine-ID/bridge label every 5s."""
        try:
            mid = cfg_machine.machine_id(str(self.storage.base))
            if self._bridge is not None and self._bridge.is_alive():
                stt = self._bridge.status()
                state = stt.get("state", "?")
                if state == "running":
                    txt = "⇄ {} · {}".format(mid, cfg_i18n.I18n.t("bridge_state_running"))
                elif state == "offline":
                    txt = "⇄ {} · {}".format(mid, cfg_i18n.I18n.t("bridge_state_offline"))
                else:
                    txt = "⇄ {} · {}".format(mid, state)
                self.bridge_lbl.config(text=txt, foreground="#0a6" if state == "running" else "#c70")
            else:
                self.bridge_lbl.config(text="⇄ {} · {}".format(mid, cfg_i18n.I18n.t("bridge_state_off")),
                                       foreground="#888")
        except Exception:  # noqa: BLE001 — a label must never crash the UI
            pass
        try:
            self.root.after(5000, self._bridge_tick)
        except Exception:  # noqa: BLE001
            pass

    def show_bridge_dialog(self):
        """v0.17.0 — settings for the merged agent + the machine ID card."""
        dlg = tk.Toplevel(self.root)
        dlg.title(cfg_i18n.I18n.t("bridge_menu"))
        dlg.geometry("640x430")
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)
        st = load_bridge_settings(str(self.storage.base)) or {
            "enabled": False, "connection_code": "", "poll_interval": 5, "source": ""}

        ttk.Label(frm, text=cfg_i18n.I18n.t("bridge_machine_fmt").format(
            mid=cfg_machine.machine_id(str(self.storage.base))),
            font=("TkDefaultFont", 11, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(frm, text=cfg_i18n.I18n.t("bridge_machine_hint"), wraplength=580,
                  foreground="#555").grid(row=1, column=0, columnspan=3, sticky="w")
        ttk.Button(frm, text=cfg_i18n.I18n.t("copy"),
                   command=lambda: self._copy_text(cfg_machine.machine_id(str(self.storage.base)))).grid(
            row=2, column=0, sticky="w", pady=4)

        ttk.Separator(frm).grid(row=3, column=0, columnspan=3, sticky="we", pady=8)
        en = tk.BooleanVar(value=bool(st.get("enabled", True)))
        ttk.Checkbutton(frm, text=cfg_i18n.I18n.t("bridge_enable"), variable=en).grid(
            row=4, column=0, columnspan=3, sticky="w")
        ttk.Label(frm, text=cfg_i18n.I18n.t("bridge_code")).grid(row=5, column=0, sticky="w", pady=(8, 0))
        code = ttk.Entry(frm, width=62)
        code.grid(row=6, column=0, columnspan=2, sticky="we")
        code.insert(0, str(st.get("connection_code") or ""))
        ttk.Button(frm, text=cfg_i18n.I18n.t("paste"),
                   command=lambda: self.paste_from_clipboard(code)).grid(row=6, column=2, padx=4)
        ttk.Label(frm, text=cfg_i18n.I18n.t("bridge_code_hint"), wraplength=580,
                  foreground="#555").grid(row=7, column=0, columnspan=3, sticky="w")
        info = cfg_i18n.I18n.t("bridge_source_fmt").format(src=st.get("source", "—"))
        ttk.Label(frm, text=info, foreground="#888").grid(row=8, column=0, columnspan=3, sticky="w")

        cur = self._bridge.status() if self._bridge else {"state": "off", "jobs_done": 0,
                                                          "last_poll": "—", "machine_id": ""}
        live = ttk.Label(frm, text=cfg_i18n.I18n.t("bridge_status_fmt").format(
            state=cur.get("state"), jobs=cur.get("jobs_done", 0), poll=cur.get("last_poll") or "—"),
            foreground="#0a6")
        live.grid(row=9, column=0, columnspan=3, sticky="w", pady=(10, 0))

        def save_and_restart():
            save_bridge_settings({"enabled": bool(en.get()),
                                  "connection_code": code.get().strip(),
                                  "poll_interval": int(st.get("poll_interval") or 5)},
                                 str(self.storage.base))
            if self._bridge is not None:
                self._bridge.stop()
                self._bridge = None
            self._start_bridge()
            dlg.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=10, column=0, columnspan=3, sticky="we", pady=(12, 0))
        ttk.Button(btns, text=cfg_i18n.I18n.t("bridge_save"), command=save_and_restart).pack(side="right")
        ttk.Button(btns, text=cfg_i18n.I18n.t("exit"), command=dlg.destroy).pack(side="right", padx=6)

        def refresh_live():
            if not dlg.winfo_exists():
                return
            c = self._bridge.status() if self._bridge else {"state": "off", "jobs_done": 0, "last_poll": "—"}
            live.config(text=cfg_i18n.I18n.t("bridge_status_fmt").format(
                state=c.get("state"), jobs=c.get("jobs_done", 0), poll=c.get("last_poll") or "—"))
            dlg.after(3000, refresh_live)
        dlg.after(3000, refresh_live)

    def _copy_text(self, text):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.log("✓ " + cfg_i18n.I18n.t("copied_fmt").format(text=text))
        except Exception:  # noqa: BLE001
            pass

    def _evidence(self, phase, exc):
        """v0.16.7 — write the structured failure block to the session log so
        any report is answerable from the file alone (no more blind diagnosis)."""
        if getattr(self, "_slog", None) is None:
            return
        try:
            model = ""
            try:
                model = (self.current_model() or {}).get("base_model", "")
            except Exception:  # noqa: BLE001
                pass
            eng = getattr(self, "engine", None)
            self._slog.evidence({
                "phase": phase,
                "error": str(exc)[:800],
                "error_class": type(exc).__name__,
                "app_version": APP_VERSION,
                "model": model,
                "modem_host": getattr(eng, "host", "") if eng else self.host_entry.get().strip(),
                "detected_serial": getattr(eng, "last_detect", {}).get("serial", "") if eng else "",
                "integrity_problems": len(self._integrity_problems),
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            self.log(cfg_i18n.I18n.t("evidence_note"))
        except Exception:  # noqa: BLE001 — evidence must never crash the handler
            pass

    def set_progress(self, pct):
        self.root.after(0, lambda: self.progress.configure(value=max(0, min(100, pct))))

    def reload_models(self):
        prev = ""
        try:
            prev = self.model_box.get() or ""
        except Exception:  # noqa: BLE001 — first call, widget may not exist yet
            pass
        self.db = self.storage.load_db()
        models = (self.db or {}).get("models", [])
        names = ["{} ({})".format(m.get("display_name") or m.get("base_model"), m.get("sw_hint") or "?") for m in models]
        self.model_box["values"] = names
        if names:
            # v0.17.0 — KEEP the operator's selection across syncs. The startup
            # auto-sync used to force the selection back to the FIRST model
            # mid-session, so an apply launched right after 'database updated'
            # silently ran the WRONG model's driver against the modem (field-
            # proven on the laptop's NZT-8120C: selected NZT, applied HG8245H).
            idx = 0
            if prev:
                for i, n in enumerate(names):
                    if n == prev:
                        idx = i
                        break
            self.model_box.current(idx)
            self.load_profiles()
        self._watch_model = self.model_box.get() or ""
        self._watch_model_obj = self.current_model()  # plain dict — read by the watcher thread
        self._refresh_default_fp()  # v0.16.3 — keep the auto-apply guard fingerprint fresh

    def current_model(self):
        db = self.storage.load_db() or {}
        models = db.get("models", [])
        # v0.17.0 — resolve by the VISIBLE text FIRST: an index into a list
        # that a background sync re-ordered is exactly how the wrong-model
        # apply happened (selection looked right, driver was another model's).
        txt = (self.model_box.get() or "").strip()
        if txt:
            for m in models:
                label = "{} ({})".format(m.get("display_name") or m.get("base_model"), m.get("sw_hint") or "?")
                if label == txt:
                    return m
        idx = self.model_box.current()
        if 0 <= idx < len(models):
            return models[idx]
        return models[0] if models else None

    def load_profiles(self):
        model = self.current_model()
        db = self.storage.load_db() or {}
        mid = model.get("id") if model else 0
        mine = [p for p in db.get("assignments", []) if p.get("model_id") == mid]
        glob = [p for p in db.get("profiles", []) if p.get("model_id") == mid]
        items = ["[{}] {}".format("U" if p.get("scope") == "user" else "G", p["name"]) for p in mine + glob]
        self._profile_map = mine + glob
        self.profile_box["values"] = items
        if items:
            self.profile_box.current(0)

    def current_profile(self):
        idx = self.profile_box.current()
        return self._profile_map[idx] if hasattr(self, "_profile_map") and 0 <= idx < len(self._profile_map) else None

    def set_status(self):
        db = self.storage.load_db() or {}
        user = (db.get("user") or {}).get("login", "?")
        api_base = (self.creds or {}).get("api_base", "—")
        self.status_lbl.config(text="{}: {} | {}: {} | {}: {} | {}: {}".format(
            cfg_i18n.I18n.t("connected_as"), user,
            cfg_i18n.I18n.t("last_sync"), (db.get("generated_at") or "—")[:19],
            cfg_i18n.I18n.t("api_base_label"), api_base,
            cfg_i18n.I18n.t("license_label"), self.license_text()))

    def license_text(self):
        st = self.license.state()
        if st == "expired":
            return cfg_i18n.I18n.t("license_locked_title")
        if st == "fresh":
            return cfg_i18n.I18n.t("license_fresh")
        return cfg_i18n.I18n.t("license_ok_fmt").format(self.license.days_left())

    def notify_license_state(self):
        """Log the offline/licensing state once at startup (Principle 8)."""
        if (self.storage.load_db() or {}).get("models"):
            self.log("◎ " + cfg_i18n.I18n.t("offline_ready"))
        st = self.license.state()
        if st == "warning":
            self.log(cfg_i18n.I18n.t("license_warning_fmt").format(self.license.days_left()))
        elif st == "fresh":
            self.log(cfg_i18n.I18n.t("license_policy_fmt").format(self.license.interval_days, self.license.grace_days))

    # ---------- license renewal window (Principle 8) ----------
    def show_license_window(self):
        t = cfg_i18n.I18n.t
        self.root.title("{}  ·  v{}".format(t("license_locked_title"), APP_VERSION))
        frm = ttk.Frame(self.root, padding=18)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=t("license_locked_title"), font=("", 13, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(frm, text=t("license_locked_msg"), wraplength=640, foreground="#8a1f1f").pack(anchor="w", pady=(0, 6))
        ttk.Label(frm, text=t("license_policy_fmt").format(self.license.interval_days, self.license.grace_days),
                  foreground="#555").pack(anchor="w", pady=(0, 12))

        ttk.Label(frm, text=t("connection_code")).pack(anchor="w")
        code = ttk.Entry(frm, width=62)
        code.pack(fill="x", pady=3)
        if self.creds:
            code.insert(0, "{}#{}".format(self.creds.get("api_base", ""), self.creds.get("api_key", "")))
        attach_context_menu(code, t)
        st_lbl = ttk.Label(frm, text="", foreground="#555")
        st_lbl.pack(anchor="w", pady=6)

        def renew():
            raw = code.get().strip()
            base, key = (self.creds.get("api_base", ""), self.creds.get("api_key", ""))
            if raw:
                try:
                    b, k = cfg_api.parse_connection_code(raw)
                    base = b or base
                    key = k or key
                except Exception as e:
                    st_lbl.config(text=str(e))
                    return
            if not base or not key:
                st_lbl.config(text=t("invalid_code"))
                return
            st_lbl.config(text=t("working"))
            self.renew_btn.config(state="disabled")

            def worker():
                try:
                    client = cfg_api.ApiClient(base, key, timeout=30)
                    res = client.check_license()
                    self.license.apply_policy(res.get("license"))
                    if not self.creds:
                        self.storage.save_creds(base, key)
                    self.root.after(0, lambda: (messagebox.showinfo("", t("renewed")),
                                                self.root.destroy(), App()))
                except Exception as e:
                    def on_fail():
                        st_lbl.config(text="{}: {}".format(t("renew_failed"), e))
                        self.renew_btn.config(state="normal")
                    self.root.after(0, on_fail)
            threading.Thread(target=worker, daemon=True).start()

        self.renew_btn = ttk.Button(frm, text=t("renew"), command=renew)
        self.renew_btn.pack(anchor="w", pady=(4, 10))
        ttk.Button(frm, text=t("exit"), command=self.root.destroy).pack(anchor="w")

    def run_threaded(self, fn):
        """v0.7.4 fix — busy is now ALWAYS reset when the thread function returns
        (success OR error). Previously only _apply_profile reset it in its own
        finally, so after 'Detect modem' / 'Update from server' every other
        button silently refused to run (and vice versa)."""
        if self.busy:
            self.log("⏳ " + cfg_i18n.I18n.t("working"))
            return
        self.busy = True
        self._countdown_token = None  # a manual action takes over — drop any pending auto-apply

        def wrapped():
            try:
                fn()
            except Exception as e:  # noqa: BLE001 — thread must never die silently
                try:
                    self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
                except Exception:
                    pass
            finally:
                self.busy = False

        threading.Thread(target=wrapped, daemon=True).start()

    # ---------- batch config via Excel (v0.10.0) ----------
    def _model_with_profiles(self, model):
        """Attach the model's profiles (user + global) under `_profiles` so
        batch rows referencing a profile name can resolve offline."""
        if not model:
            return model
        m = dict(model)
        db = self.storage.load_db() or {}
        mid = model.get("id")
        m["_profiles"] = ([p for p in db.get("assignments", []) if p.get("model_id") == mid] +
                          [p for p in db.get("profiles", []) if p.get("model_id") == mid])
        return m

    def _batch_update_label(self):
        if not getattr(self, "_batch", None):
            self.batch_lbl.config(text=cfg_i18n.I18n.t("batch_none_loaded"))
            return
        t = cfg_i18n.I18n.t
        total = len(self._batch.rows)
        pending = len(self._batch.pending())
        done = total - pending - sum(1 for r in self._batch.rows if self._batch.is_sample(r))
        self.batch_lbl.config(text="{}  ·  {}".format(
            os.path.basename(self._batch.path),
            t("batch_loaded_fmt").format(file="", total=total, pending=pending, done=done)
        ).replace("  —   —", " —"))

    def _make_batch_template(self):
        from tkinter import filedialog
        from cfglib.batch import write_template
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            initialfile="Configurator-Batch-Template.xlsx",
            filetypes=[("Excel", "*.xlsx")])
        if not path:
            return
        db = self.storage.load_db() or {}
        from cfglib.batch import field_headers
        # v0.13.1: attach each model's profiles so the generator can pre-fill
        # ONE sample row per model with the default (Yara) profile values
        models = [self._model_with_profiles(m) for m in (db.get("models") or [])]
        try:
            write_template(path, models)
        except Exception as e:  # noqa: BLE001 — surfaced in the log
            self.log("✗ template: {}".format(e))
            return
        n = len(field_headers(models))
        from cfglib.batch import default_profile_for
        n_yara = sum(1 for m in models if default_profile_for(m))
        self.log("✓ " + cfg_i18n.I18n.t("batch_template_done_fmt").format(path=path))
        self.log("  {} model(s) → {} setting column(s) + Fields sheet".format(len(models), n))
        if n_yara:
            self.log("  {} Yara sample row(s) pre-filled at the top — clear the status cell to use one".format(n_yara))

    def _load_batch(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title=cfg_i18n.I18n.t("batch_pick_title"),
            filetypes=[("Excel", "*.xlsx"), ("All files", "*.*")])
        if not path:
            return
        try:
            from cfglib.batch import BatchFile, BatchError
            self._batch = BatchFile(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(cfg_i18n.I18n.t("batch_bad_file"), str(e))
            return
        self._batch_row = None
        self._batch_update_label()
        pending = self._batch.pending()
        if pending:
            r = pending[0]
            self.log("✓ " + cfg_i18n.I18n.t("batch_loaded_fmt").format(
                file=os.path.basename(path), total=len(self._batch.rows),
                pending=len(pending), done=len(self._batch.rows) - len(pending)))
            self.log("  " + cfg_i18n.I18n.t("batch_next_fmt").format(
                rowno=r.get("__rowno"), tag=(r.get("tag") or "—")))

    def _browse_batch(self):
        """Search window over the loaded batch rows (v0.10.0 request #2):
        find a row by any column and apply exactly THAT row to the modem."""
        if not getattr(self, "_batch", None):
            messagebox.showinfo("", cfg_i18n.I18n.t("batch_none_loaded"))
            return
        t = cfg_i18n.I18n.t
        dlg = tk.Toplevel(self.root)
        dlg.title(t("batch_browse"))
        dlg.geometry("860x460")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        search_row = ttk.Frame(frm)
        search_row.pack(fill="x")
        ttk.Label(search_row, text=t("batch_search")).pack(side="left")
        var = tk.StringVar()
        ent = ttk.Entry(search_row, textvariable=var, width=34)
        ent.pack(side="left", padx=8)
        attach_context_menu(ent, t)

        cols = ("rowno", "status", "serial", "model", "tag", "profile", "address")
        tree = ttk.Treeview(frm, columns=cols, show="headings", height=13)
        widths = {"rowno": 44, "status": 210, "serial": 140, "model": 110,
                  "tag": 140, "profile": 110, "address": 150}
        for c in cols:
            tree.heading(c, text=t("batch_" + c + "_col") if c != "rowno" else t("batch_rowno_col"))
            tree.column(c, width=widths[c], anchor="w")
        tree.pack(fill="both", expand=True, pady=(8, 6))

        def refresh_view():
            tree.delete(*tree.get_children())
            for r in self._batch.search(var.get()):
                tree.insert("", "end", iid=str(r["__rowno"]), values=(
                    r["__rowno"], (r.get("status") or "—")[:40], (r.get("serial") or "—"),
                    (r.get("model") or "—"), (r.get("tag") or "—"),
                    (r.get("profile") or "—"), (r.get("address") or "—")))
            if not tree.get_children():
                tree.insert("", "end", values=(t("batch_search_empty"), "", "", "", "", "", ""))

        var.trace_add("write", lambda *a: refresh_view())
        refresh_view()

        def pick(_e=None):
            sel = tree.selection()
            if not sel:
                return
            rowno = int(sel[0])
            row = next((r for r in self._batch.rows if r["__rowno"] == rowno), None)
            if row and not self._batch.is_done(row):
                self._batch_row = row
                self._batch_update_label()
                self.log("▶ " + t("batch_next_fmt").format(
                    rowno=rowno, tag=(row.get("tag") or "—")))
                dlg.destroy()

        ttk.Button(frm, text=t("batch_apply_selected"), command=pick).pack(side="left")
        tree.bind("<Double-1>", pick)
        ent.focus_set()

    def _batch_recipe_or_skip(self, model, row):
        """Recipe for the pending batch row against the DETECTED model.
        Returns (recipe, None) or (None, note) when the row defines nothing
        usable for this model."""
        from cfglib.batch import model_field_keys, cell_value
        m = self._model_with_profiles(model)
        recipe, notes = self._batch.recipe_for(m, row)
        keys = set(model_field_keys(model))
        defined = [k for k in row if k in keys and cell_value(row, k)]
        if not recipe or not defined:
            return None, "; ".join(notes) or "empty row"
        return recipe, None

    def _batch_after_apply(self, model_name, serial, info, recipe_note=""):
        """Write serial+model+status back INTO the Excel file (the next modem
        can then never take this row) and continue the queue."""
        row = getattr(self, "_batch_row", None)
        if row is None or not getattr(self, "_batch", None):
            return
        self._batch.mark_done(row, serial, model_name, recipe_note)
        self.log("💾 " + cfg_i18n.I18n.t("batch_row_applied_fmt").format(
            rowno=row.get("__rowno"), serial=serial or "—", file=os.path.basename(self._batch.path)))
        self._batch_row = None
        self._batch_update_label()
        # install-log integration: address column filled → automatic record
        addr = (row.get("address") or "").strip()
        if addr:
            rec = {"serial": serial or "", "model": model_name or "",
                   "hw": (info or {}).get("hw", ""), "sw": (info or {}).get("sw", ""),
                   "profile": (row.get("profile") or "batch"), "address": addr,
                   "date": time.strftime("%Y-%m-%d"), "time": time.strftime("%H:%M:%S")}
            try:
                path, n = self.storage.append_install_record(rec)
                self.log("💾 " + cfg_i18n.I18n.t("install_saved_fmt").format(n=n, path=path))
            except Exception:  # noqa: BLE001 — never block the queue
                pass
        nxt = self._batch.next_pending()
        if nxt:
            self.log("▶ " + cfg_i18n.I18n.t("batch_next_fmt").format(
                rowno=nxt.get("__rowno"), tag=(nxt.get("tag") or "—")))

    # ---------- tool windows (v0.10.0): backups / profiles ----------
    def _open_backups(self):
        t = cfg_i18n.I18n.t
        dlg = tk.Toplevel(self.root)
        dlg.title(t("backups_window_title"))
        dlg.geometry("780x420")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        cols = ("file", "serial", "model", "created", "size")
        widths = {"file": 300, "serial": 140, "model": 110, "created": 160, "size": 90}
        # v0.16.4 — multi-select (extended) so the operator can delete a whole
        # group of bundles in one confirmation (field request).
        tree = ttk.Treeview(frm, columns=cols, show="headings", height=14,
                            selectmode="extended")
        for c in cols:
            tree.heading(c, text=t("backups_col_" + c))
            tree.column(c, width=widths[c], anchor="w")
        tree.pack(fill="both", expand=True)

        def items():
            tree.delete(*tree.get_children())
            data = self.storage.list_backups()
            for b in data:
                tree.insert("", "end", iid=b["file"], values=(
                    b["file"], b["serial"] or "—", b["model"] or "—",
                    b["created"].replace("T", " "), "{} KB".format(b["size"] // 1024)))
            if not data:
                tree.insert("", "end", values=(t("backups_empty"), "", "", "", ""))

        def selected_files():
            sel = tree.selection()
            return [s for s in sel if s.endswith(".zip")]

        def select_all():
            tree.selection_set(tree.get_children())

        def do_delete():
            files = selected_files()
            if not files:
                return
            if len(files) == 1:
                if not messagebox.askyesno("", t("backups_delete_confirm").format(file=files[0])):
                    return
            else:
                if not messagebox.askyesno("", t("backups_delete_many_confirm").format(n=len(files))):
                    return
            n = 0
            for f in files:
                if self.storage.delete_backup(f):
                    n += 1
            items()
            self.log("🗑 " + t("backups_deleted_many_fmt").format(n=n))

        def do_open():
            try:
                if os.name == "nt":
                    os.startfile(str(self.storage.backups))  # noqa: S606
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(self.storage.backups)])
                else:
                    subprocess.Popen(["xdg-open", str(self.storage.backups)])
            except OSError as e:
                messagebox.showerror("", str(e))

        def do_restore():
            files = selected_files()
            f = files[0] if files else None
            if not f:
                return
            for b in self.storage.list_backups():
                if b["file"] == f and not b["restorable"]:
                    messagebox.showwarning("", t("backups_not_restorable"))
                    return
            if not messagebox.askyesno(
                    "", t("backups_restore_confirm").format(file=f, host=self.host_entry.get().strip())):
                return
            dlg.destroy()
            self.run_threaded(lambda: self._restore_bundle(os.path.join(str(self.storage.backups), f), f))

        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(6, 0))
        ttk.Button(btns, text=t("backups_restore"), command=do_restore).pack(side="left")
        ttk.Button(btns, text=t("backups_delete"), command=do_delete).pack(side="left", padx=6)
        ttk.Button(btns, text=t("backups_select_all"), command=select_all).pack(side="left", padx=6)
        ttk.Button(btns, text=t("backups_open"), command=do_open).pack(side="left", padx=6)
        ttk.Button(btns, text=t("profiles_refresh"), command=items).pack(side="left", padx=6)
        items()

    def _restore_bundle(self, path, name):
        """Worker: safety-backup the CURRENT modem state, then write the bundle
        config back and reboot (v0.10.0 — visible, manageable restores)."""
        try:
            host = self.host_entry.get().strip()
            model = self.current_model() or {}
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            work_dir = str(self.storage.base / "tmp")
            os.makedirs(work_dir, exist_ok=True)
            self.set_progress(5)
            self.log("▶ restore: {} → {}".format(name, host))
            # pick the best payload: the pushed gz, else the first raw pull
            import zipfile
            payload = None
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
                if "hw_ctree.xml.gz" in names:
                    payload = work_dir + "/restore-payload.gz"
                    with open(payload, "wb") as fo:
                        fo.write(z.read("hw_ctree.xml.gz"))
                elif "raw-0" in names:
                    payload = work_dir + "/restore-payload-raw0.bin"
                    with open(payload, "wb") as fo:
                        fo.write(z.read("raw-0"))
            if not payload:
                raise RuntimeError(cfg_i18n.I18n.t("backups_not_restorable"))
            self.engine.restore_only(payload, self._selected_wp_ip())
            self.set_progress(60)
            self.engine.flash()
            back = self.engine.wait_for_reboot(
                deadline_s=420, poll_s=10,
                log_cb=lambda m: self.log(cfg_i18n.I18n.t("waiting_reboot_fmt").format(elapsed=m)),
                progress_cb=self.set_progress)
            if back is None:
                raise RuntimeError(cfg_i18n.I18n.t("no_reboot_back"))
            self.set_progress(100)
            self.log("✔ " + cfg_i18n.I18n.t("backups_restored_fmt"))
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            self._play("apply_fail")

    def _open_profiles(self):
        """Define profiles for the installed modem IN THE APP and sync them to
        the user panel through the API key (v0.10.0 request #3)."""
        t = cfg_i18n.I18n.t
        if not self.creds:
            messagebox.showwarning("", t("profiles_offline"))
            return
        dlg = tk.Toplevel(self.root)
        dlg.title(t("profiles_window_title"))
        dlg.geometry("560x430")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=t("models")).pack(anchor="w")
        mvar = tk.StringVar()
        mbox = ttk.Combobox(frm, textvariable=mvar, state="readonly", width=40)
        mbox.pack(fill="x", pady=(0, 8))
        db = self.storage.load_db() or {}
        models = db.get("models") or []
        names = ["{} ({})".format(m.get("display_name") or m.get("base_model"),
                                  m.get("sw_hint") or "?") for m in models]
        mbox["values"] = names
        if names:
            # preselect the GUI's current model when possible
            try:
                cur = self.model_box.current()
                mbox.current(cur if 0 <= cur < len(names) else 0)
            except Exception:  # noqa: BLE001
                mbox.current(0)
        ttk.Label(frm, text=t("profiles_scope_user")).pack(anchor="w")
        lst = ttk.Treeview(frm, columns=("id", "name", "default"), show="headings", height=9)
        for c, w in (("id", 46), ("name", 320), ("default", 90)):
            lst.heading(c, text={"id": "ID", "name": t("profiles_name"),
                                 "default": t("profiles_default")}[c])
            lst.column(c, width=w, anchor="w")
        lst.pack(fill="both", expand=True, pady=(2, 6))

        def user_profiles():
            mid = models[mbox.current()].get("id") if models and mbox.current() >= 0 else 0
            mine = [p for p in db.get("assignments", []) if p.get("model_id") == mid]
            glob = [p for p in db.get("profiles", []) if p.get("model_id") == mid]
            lst.delete(*lst.get_children())
            for p in mine:
                _iid = "u{}".format(p.get("id") if p.get("id") is not None else "x")
                lst.insert("", "end", iid=_iid,
                           values=(p.get("id"), p.get("name"), "✓" if p.get("is_default") else "—"))
            for p in glob:
                _iid = "g{}".format(p.get("id") if p.get("id") is not None else "x")
                if lst.exists(_iid):
                    continue  # defensive: synced ids must be unique per scope
                lst.insert("", "end", iid=_iid,
                           values=(p.get("id"), "· " + (p.get("name") or ""), "✓" if p.get("is_default") else "—"))

        mbox.bind("<<ComboboxSelected>>", lambda e: user_profiles())
        user_profiles()

        def do_new():
            if not models:
                return
            model = models[mbox.current()]
            dlg2 = tk.Toplevel(dlg)
            dlg2.title(t("profiles_new"))
            dlg2.geometry("600x470")
            f2 = ttk.Frame(dlg2, padding=10)
            f2.pack(fill="both", expand=True)
            ttk.Label(f2, text="{}: {}".format(t("models"), model.get("display_name"))).pack(anchor="w")
            name_row = ttk.Frame(f2)
            name_row.pack(fill="x", pady=4)
            ttk.Label(name_row, text=t("profiles_name")).pack(side="left")
            name_in = ttk.Entry(name_row, width=28)
            name_in.pack(side="left", padx=8)
            def_var = tk.BooleanVar()
            ttk.Checkbutton(f2, text=t("profiles_default"), variable=def_var).pack(anchor="w")
            ttk.Label(f2, text=t("profiles_group_hint"), foreground="#555").pack(anchor="w")
            body = ttk.Frame(f2)
            body.pack(fill="both", expand=True, pady=4)
            canvas = tk.Canvas(body, highlightthickness=0)
            sb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
            inner = ttk.Frame(canvas)
            inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=inner, anchor="nw")
            canvas.configure(yscrollcommand=sb.set)
            canvas.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            inputs = []
            schema = model.get("schema") or {}
            for g in schema.get("groups") or []:
                ttk.Label(inner, text=g.get("title") or g.get("id"), font=("", 9, "bold")).pack(anchor="w", pady=(8, 0))
                for f in g.get("fields", []):
                    row = ttk.Frame(inner)
                    row.pack(fill="x", pady=1)
                    ttk.Label(row, text=f.get("label") or f.get("id"), width=34).pack(side="left")
                    if f.get("type") == "bool":
                        v = tk.StringVar(value="0")
                        cb = ttk.Checkbutton(row, variable=v, onvalue="1", offvalue="0")
                        cb.pack(side="left")
                        inputs.append((g.get("id"), f, v))
                    else:
                        e = ttk.Entry(row, width=26, show="•" if f.get("type") == "secret" else "")
                        e.pack(side="left")
                        if f.get("value"):
                            e.insert(0, str(f.get("value")))
                        inputs.append((g.get("id"), f, e))

            def do_save():
                name = name_in.get().strip()
                if not name:
                    messagebox.showwarning("", t("profiles_need_name"), parent=dlg2)
                    return
                data = {}
                for gid, f, w in inputs:
                    val = w.get() if hasattr(w, "get") else ("1" if w.get() else "0")
                    if val not in ("", None):
                        data["{}.{}".format(gid, f.get("id"))] = val
                btn.config(state="disabled")
                def worker():
                    try:
                        client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"], timeout=30)
                        res = client.save_user_profile(model.get("id"), name, data, 1 if def_var.get() else 0)
                        self.root.after(0, lambda: (
                            self.log("✓ " + t("profiles_saved_fmt").format(name=name, id=res.get("id", "?"))),
                            self._play("saved"), dlg2.destroy(), user_profiles()))
                    except Exception as e:  # noqa: BLE001
                        self.root.after(0, lambda: (messagebox.showerror("", str(e), parent=dlg2),
                                                    btn.config(state="normal")))
                threading.Thread(target=worker, daemon=True).start()
            btn = ttk.Button(f2, text=t("profiles_save"), command=do_save)
            btn.pack(anchor="w", pady=(8, 0))

        def do_delete():
            sel = lst.selection()
            if not sel or not sel[0].startswith("u"):
                return  # panel-managed (global) profiles are admin territory
            pid = int(sel[0][1:])
            def worker():
                try:
                    client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"], timeout=30)
                    client.delete_user_profile(pid)
                    self.root.after(0, lambda: (self.log("🗑 " + t("profiles_deleted")), user_profiles()))
                except Exception as e:  # noqa: BLE001
                    self.root.after(0, lambda: messagebox.showerror("", str(e), parent=dlg))
            threading.Thread(target=worker, daemon=True).start()

        btns = ttk.Frame(frm)
        btns.pack(fill="x")
        ttk.Button(btns, text=t("profiles_new"), command=do_new).pack(side="left")
        ttk.Button(btns, text=t("profiles_delete"), command=do_delete).pack(side="left", padx=6)
        ttk.Button(btns, text=t("profiles_refresh"), command=user_profiles).pack(side="left", padx=6)

    # ---------- firmware backup / restore (v0.10.0) ----------
    def fw_backup(self):
        if not messagebox.askyesno("", cfg_i18n.I18n.t("fw_backup_confirm")):
            return
        self.run_threaded(self._fw_backup)

    def _fw_backup(self):
        try:
            host = self.host_entry.get().strip()
            model = self.current_model() or {}
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            info = self.engine.detect()
            work_dir = str(self.storage.base / "tmp")
            os.makedirs(work_dir, exist_ok=True)
            self.set_progress(3)
            res = self.engine.firmware_backup(
                work_dir, wp_ip=self._selected_wp_ip(),
                progress_cb=lambda pct, what: (
                    self.set_progress(min(90, pct)),
                    self.log("⚙ " + cfg_i18n.I18n.t("fw_progress_fmt").format(pct=pct, what=what))))
            self.set_progress(95)
            path = self.storage.save_firmware_archive(
                info.get("model") or model.get("base_model") or "modem", info.get("sw") or "",
                res["parts"], mtd_txt=res.get("mtd_txt", ""), serial=info.get("serial") or "")
            self.set_progress(100)
            self.log("💾 " + cfg_i18n.I18n.t("fw_backup_done_fmt").format(
                path=path, parts=len(res["parts"]), bank=(res.get("bank") or "?").upper()))
            self._play("apply_success")
            self._upload_backup_online(path, host, info.get("model") or "", note="firmware")
        except Exception as e:  # noqa: BLE001
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            self._play("apply_fail")

    def fw_restore(self):
        """Advanced — offered from the Backups window (firmware archives tab)."""
        t = cfg_i18n.I18n.t
        archs = self.storage.list_firmware_archives()
        if not archs:
            messagebox.showinfo(t("fw_window_title"), t("fw_empty"))
            return
        dlg = tk.Toplevel(self.root)
        dlg.title(t("fw_window_title"))
        dlg.geometry("640x300")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        tree = ttk.Treeview(frm, columns=("file", "size"), show="headings", height=10)
        tree.heading("file", text=t("backups_col_file"))
        tree.heading("size", text=t("backups_col_size"))
        tree.column("file", width=430)
        tree.column("size", width=120)
        tree.pack(fill="both", expand=True)
        for a in archs:
            tree.insert("", "end", iid=a["file"], values=(a["file"], "{} MB".format(a["size"] // 1048576)))

        def go():
            sel = tree.selection()
            if not sel:
                return
            fname = sel[0]
            if not messagebox.askyesno(t("fw_restore_title"),
                                       t("fw_restore_confirm").format(file=fname)):
                return
            dlg.destroy()
            self.run_threaded(lambda: self._fw_restore(
                str(self.storage.fw_dir() / fname), fname))

        ttk.Button(frm, text=t("fw_restore_selected"), command=go).pack(anchor="w", pady=(8, 0))

    def _fw_restore(self, path, name):
        """Worker: unpack the archive and write every stored partition with the
        engine's safety gates (active bank + protected partitions refused)."""
        try:
            import zipfile
            host = self.host_entry.get().strip()
            model = self.current_model() or {}
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            work_dir = str(self.storage.base / "tmp")
            os.makedirs(work_dir, exist_ok=True)
            plan = []
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if not n.endswith(".gz") or n == "meta.json.gz":
                        continue
                    m = n[:-3]  # mtd11-rootfsA
                    parts = m.split("-", 1)
                    if len(parts) != 2:
                        continue
                    dest = os.path.join(work_dir, "fwrestore-" + n)
                    with open(dest, "wb") as fo:
                        fo.write(z.read(n))
                    plan.append({"dev": parts[0], "name": parts[1], "gz_path": dest})
            if not plan:
                raise RuntimeError("no partition images in " + name)
            self.log("▶ fw restore: {} ({} partition(s))".format(name, len(plan)))
            self.set_progress(5)
            self.engine.firmware_restore(
                plan, wp_ip=self._selected_wp_ip(),
                progress_cb=lambda pct, what: (
                    self.set_progress(min(92, pct)),
                    self.log("⚙ " + cfg_i18n.I18n.t("fw_progress_fmt").format(pct=pct, what=what))))
            self.set_progress(100)
            self.log("✔ fw restore written — reboot the modem to switch banks if needed")
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            self._play("apply_fail")

    # ---------- modem identity: MAC / ONT serial (v0.18.0) ----------
    def show_identity_dialog(self):
        t = cfg_i18n.I18n.t
        dlg = tk.Toplevel(self.root)
        dlg.title(t("identity_title"))
        dlg.geometry("720x520")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        self._idstate = {"cur": None}

        row = ttk.Frame(frm)
        row.pack(fill="x")
        ttk.Button(row, text=t("identity_read"), command=lambda: self.run_threaded(
            lambda: self._identity_read(dlg, lbls, note))).pack(side="left")
        note = ttk.Label(frm, text="", foreground="#0a6", wraplength=680, justify="left")
        note.pack(fill="x", pady=(4, 8))
        ttk.Separator(frm).pack(fill="x")
        ttk.Label(frm, text=t("identity_current"), font=("", 10, "bold")).pack(anchor="w", pady=(6, 2))
        lbls = {}
        for key in ("model", "sw", "sn", "mac", "macs", "board_sn", "gpon_pwd", "custom"):
            lbls[key] = ttk.Label(frm, text="—", wraplength=680, justify="left")
            lbls[key].pack(anchor="w")
        ttk.Separator(frm).pack(fill="x", pady=8)

        ttk.Label(frm, text=t("identity_new_sn")).pack(anchor="w")
        snrow = ttk.Frame(frm)
        snrow.pack(anchor="w", fill="x")
        e_sn = ttk.Entry(snrow, width=34)
        e_sn.pack(side="left")
        ttk.Button(snrow, text=t("identity_random_sn"),
                   command=lambda: self._identity_set_entry(e_sn, "sn")).pack(side="left", padx=(8, 0))
        ttk.Label(frm, text=t("identity_new_mac")).pack(anchor="w")
        macrow = ttk.Frame(frm)
        macrow.pack(anchor="w", fill="x")
        e_mac = ttk.Entry(macrow, width=26)
        e_mac.pack(side="left")
        ttk.Button(macrow, text=t("identity_random_mac"),
                   command=lambda: self._identity_set_entry(e_mac, "mac")).pack(side="left", padx=(8, 0))
        pool_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text=t("identity_pool"), variable=pool_var).pack(anchor="w")

        # v0.20.0 — Device Info custom text (X_HW_ProductInfo.customInfo)
        ttk.Separator(frm).pack(fill="x", pady=(8, 2))
        ttk.Label(frm, text=t("custominfo_label"), font=("", 10, "bold")).pack(anchor="w", pady=(2, 2))
        cirow = ttk.Frame(frm)
        cirow.pack(anchor="w", fill="x")
        e_ci = ttk.Entry(cirow, width=40)
        e_ci.pack(side="left")
        ttk.Button(cirow, text=t("custominfo_apply"),
                   command=lambda: self._custominfo_apply(dlg, e_ci.get().strip())).pack(
                       side="left", padx=(8, 0))

        btns = ttk.Frame(frm)
        btns.pack(anchor="w", pady=(12, 0))
        ttk.Button(btns, text=t("identity_apply"), command=lambda: self._identity_apply(
            dlg, e_sn.get().strip(), e_mac.get().strip(), pool_var.get(),
            e_ci.get().strip())).pack(side="left")
        ttk.Button(btns, text=t("identity_restore"),
                   command=lambda: self._identity_restore_pick(dlg)).pack(side="left", padx=(10, 0))

    def _identity_engine(self):
        host = self.host_entry.get().strip()
        model = self.current_model() or {}
        return cfg_engine.Engine(host, model, log_cb=self.log)

    def _identity_set_entry(self, entry, what):
        """v0.19.0 — fill an identity-dialog entry with a VALID random value
        (HWTC-prefixed ONT serial / locally-administered unicast MAC). The
        normal Apply → confirm chain still runs, so nothing is written until
        the operator accepts the old → new preview."""
        val = cfg_engine.Engine.random_sn() if what == "sn" else cfg_engine.Engine.random_mac()
        entry.delete(0, "end")
        entry.insert(0, val)
        self.log("🎲 {} → {}".format("random valid ONT serial" if what == "sn" else "random valid MAC", val))

    def _identity_read(self, dlg, lbls, note):
        t = cfg_i18n.I18n.t

        def note_ui(text, color):
            self.root.after(0, lambda: note.config(text=text, foreground=color))

        # v0.20.1 — reading flag + stale-state reset: the Apply gate can now
        # tell 'read is running' from 'read never ran' (owner field report
        # 2026-11-24: Apply always said 'read first' although the read had run).
        self._idstate["reading"] = True
        self._idstate["cur"] = None
        self._idstate["ci"] = None
        note_ui(t("identity_reading_note"), "#a60")
        try:
            eng = self._identity_engine()
            info = {}
            try:
                info = eng.detect()
            except Exception:  # noqa: BLE001 — detect is a bonus for the display
                pass
            ident = eng.read_identity(work_dir=str(self.storage.base / "tmp"), info=info)
            self._idstate["cur"] = ident

            # phase 1 — identity values appear as soon as they exist; they must
            # NOT wait for the custom-info pull (60-120 s on native-format units)
            def ui():
                lbls["model"].config(text="Model: {}   |   Firmware: {}".format(
                    ident.get("model") or "?", ident.get("sw") or "?"))
                lbls["sw"].config(text="ONT SN: {}   (label form: {})".format(
                    ident.get("sn") or "?", ident.get("sn_form") or "-"))
                lbls["sn"].config(text="Base MAC: {}   (source: {})".format(
                    ident.get("mac") or "?", ident.get("mac_source") or "-"))
                lbls["mac"].config(text=t("identity_macs_fmt").format(
                    macs=", ".join(ident.get("macs") or []) or "-"))
                lbls["macs"].config(text="{}: {} / {}".format(
                    t("identity_board_sn"), ident.get("board_sn") or "-", ident.get("cbu_sn") or "-"))
                lbls["board_sn"].config(text="{}: {}".format(
                    t("identity_gpon_pwd"),
                    t("identity_pwd_set") if ident.get("gpon_pwd_set") else t("identity_pwd_empty")))
                lbls["gpon_pwd"].config(text="")
                lbls["custom"].config(text=t("custominfo_reading"))
                if ident.get("mode") == "read-only":
                    note.config(text=t("identity_readonly_note"), foreground="#a60")
                else:
                    note.config(text="✓ " + (ident.get("raw_path") or ""), foreground="#0a6")
                self._play("apply_success")
            self.root.after(0, ui)

            # phase 2 — current Custom Info (bonus display; non-critical;
            # single attempt: identity rows above are already final)
            ci = None
            ci_err = ""
            try:
                ci = eng.read_custom_info(work_dir=str(self.storage.base / "tmp"), attempts=1)
            except Exception as ce:  # noqa: BLE001 — web-set models / unreadable tree
                ci_err = str(ce)

            def ui2():
                if ci:
                    self._idstate["ci"] = ci.get("custom_info") or ""
                    lbls["custom"].config(text="Custom Info: {}   (detail: {})".format(
                        ci.get("custom_info") or "?", ci.get("detail") or "-"))
                else:
                    self._idstate["ci"] = None
                    lbls["custom"].config(text="Custom Info: — {}".format(ci_err))
            self.root.after(0, ui2)
        except Exception as e:  # noqa: BLE001
            err = str(e)
            self.log("✗ " + t("identity_read_failed").format(err=err))
            note_ui(t("identity_read_failed").format(err=err), "#c00")
            self._play("apply_fail")
        finally:
            self._idstate["reading"] = False

    def _identity_apply(self, dlg, new_sn, new_mac, include_pool, new_ci=""):
        t = cfg_i18n.I18n.t
        if not new_sn and not new_mac:
            messagebox.showinfo(t("identity_title"), t("identity_empty"))
            return
        if len(new_ci) > cfg_engine.Engine.CUSTOM_INFO_MAX:
            messagebox.showerror(t("custominfo_title"),
                                 t("custominfo_toolong_fmt").format(max=cfg_engine.Engine.CUSTOM_INFO_MAX))
            return
        # v0.20.1 — the gate must say WHY it stops (owner field report
        # 2026-11-24): 'read first' ONLY when no read ran in this dialog; a
        # COMPLETED read on read-only firmware (HG8245H family — labels filled
        # from CLI, raw_text empty) must say that firmware cannot change its
        # identity from software, not ask for a read that already happened.
        if self._idstate.get("reading"):
            messagebox.showinfo(t("identity_title"), t("identity_reading"))
            return
        cur = self._idstate.get("cur") if hasattr(self, "_idstate") else None
        if not cur:
            messagebox.showwarning(t("identity_title"),
                                   t("identity_read") + " — " + t("identity_current"))
            return
        if cur.get("mode") != "full" or not cur.get("raw_text"):
            messagebox.showwarning(t("identity_title"), t("identity_unsupported"))
            return
        eng = self._identity_engine()
        try:
            sn_raw = cfg_engine.Engine.normalize_sn(new_sn) if new_sn else ""
            mac_n = cfg_engine.Engine.normalize_mac(new_mac) if new_mac else ""
        except cfg_engine.EngineError as e:
            messagebox.showerror(t("identity_title"), str(e))
            return
        old_sn = cur.get("sn_form") or cur.get("sn") or "—"
        old_mac = cur.get("mac") or "—"
        # v0.21.0 — the Custom Info box rides along with the identity Apply
        # (owner request 2026-11-25): one Apply click → boardinfo write +
        # config-tree customInfo patch, ONE reboot, both verified.
        msg = t("identity_confirm").format(
            old_sn=old_sn, new_sn=cfg_engine.Engine.sn_vendor_form(sn_raw) if sn_raw else old_sn,
            old_mac=old_mac, new_mac=mac_n or old_mac,
            host=self.host_entry.get().strip())
        if new_ci:
            msg += "\n" + t("identity_confirm_ci_fmt").format(
                new_ci=new_ci, host=self.host_entry.get().strip())
        if not messagebox.askyesno(t("identity_title"), msg):
            return
        dlg.destroy()
        self.run_threaded(lambda: self._identity_apply_worker(
            new_sn, new_mac, include_pool, new_ci))

    def _identity_apply_worker(self, new_sn, new_mac, include_pool, new_ci=""):
        """Read → snapshot bundle → write → (optional custom-info patch) →
        reboot ladder → verify identity + custom info."""
        t = cfg_i18n.I18n.t
        try:
            eng = self._identity_engine()
            host = self.host_entry.get().strip()
            info = {}
            try:
                info = eng.detect()
            except Exception:  # noqa: BLE001
                pass
            self.set_progress(5)
            cur = eng.read_identity(work_dir=str(self.storage.base / "tmp"), info=info)
            if cur.get("mode") == "read-only":
                raise cfg_engine.EngineError(t("identity_unsupported"))
            new_text = eng.build_identity_changes(cur.get("raw_text", ""),
                                                  new_sn=new_sn, new_mac=new_mac,
                                                  include_pool=include_pool)
            sn_raw = cfg_engine.Engine.normalize_sn(new_sn) if new_sn else ""
            mac_n = cfg_engine.Engine.normalize_mac(new_mac) if new_mac else ""
            objs = cfg_engine.Engine.parse_boardinfo(new_text)
            bundle = self.storage.save_identity_bundle(
                host, info.get("model") or self.current_model().get("base_model", ""),
                cur.get("sn") or "", cur.get("raw_text", ""),
                changes={"sn": sn_raw, "mac": mac_n, "pool": include_pool},
                info={"sw": info.get("sw", "")})
            self.log("💾 identity snapshot: {} (restorable from this window)".format(bundle.name))
            try:
                self._upload_backup_online(str(bundle), host,
                                           info.get("model") or "", serial=cur.get("sn") or "",
                                           note="identity")
            except Exception as ue:  # noqa: BLE001 — offline panel must not stop the change
                self.log("ℹ online identity snapshot skipped: {}".format(ue))
            self.set_progress(20)
            res = eng.write_identity(new_text, wp_ip=self._selected_wp_ip(),
                                     work_dir=str(self.storage.base / "tmp"), info=info)
            self.log("⚡ " + t("identity_written_fmt").format(md5=(res.get("md5") or "")[:12]))
            # v0.21.0 — the Custom Info box rides along (owner request): patch
            # the config tree too, then ONE reboot activates both files. A CI
            # failure must not waste the already-written identity — warn and
            # continue; the final report states what actually landed.
            ci_ok = None
            if new_ci:
                try:
                    res_ci = eng.set_custom_info(new_ci, wp_ip=self._selected_wp_ip(),
                                                 work_dir=str(self.storage.base / "tmp"))
                    if not res_ci.get("flash_content_ok"):
                        raise cfg_engine.EngineError(t("custominfo_content_failed"))
                    ci_ok = True
                    self.log("⚡ " + t("custominfo_written_fmt").format(
                        validate="on-flash content check OK"))
                except Exception as ce:  # noqa: BLE001 — identity continues
                    ci_ok = False
                    self.log("✗ " + t("custominfo_ride_failed_fmt").format(err=ce))
            self.set_progress(30)
            eng.flash()
            back = eng.wait_for_reboot(log_cb=self.log,
                                       progress_cb=lambda pct: self.set_progress(30 + pct * 55 // 100))
            if not back:
                raise cfg_engine.EngineError(t("no_reboot_back"))
            self.set_progress(90)
            ok, detail = eng.verify_identity({"sn": sn_raw, "mac": mac_n},
                                             work_dir=str(self.storage.base / "tmp"))
            ci_verified = None
            if ci_ok:
                try:
                    expected_ci = new_ci or cfg_engine.Engine.CUSTOM_INFO_DEFAULT
                    ci_verified, _d = eng.verify_custom_info(
                        expected_ci, work_dir=str(self.storage.base / "tmp"))
                except Exception as ce:  # noqa: BLE001
                    self.log("✗ " + t("custominfo_ride_failed_fmt").format(err=ce))
            self.set_progress(100)
            if not ok:
                self.log("✗ " + t("identity_verify_failed").format(
                    sn=detail.get("sn") or "?", mac=detail.get("mac") or "?"))
                self._play("apply_fail")
                return
            self.log("✔ " + t("identity_done_fmt").format(
                sn=cfg_engine.Engine.sn_vendor_form(detail.get("sn") or ""),
                mac=detail.get("mac") or "?"))
            if ci_ok is True and ci_verified:
                self.log("✔ " + t("custominfo_done_fmt").format(text=new_ci))
                self._idstate["ci"] = new_ci
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.set_progress(0)
            self.log("✗ {}: {}".format(t("failed"), e))
            self._play("apply_fail")

    def _custominfo_apply(self, dlg, new_text):
        """v0.20.0 — confirm, then change the Device Info custom text.
        v0.20.1 — requires the identity READ to have run (this window), NOT a
        readable current value: on native-format units the tree cannot be read
        back, but the write path (baseline fallback + on-flash content check)
        still works — the confirm then shows 'unknown' instead of blocking."""
        t = cfg_i18n.I18n.t
        if not self._idstate.get("cur"):
            messagebox.showwarning(t("custominfo_title"), t("custominfo_need_read"))
            return
        if self._idstate.get("reading"):
            messagebox.showinfo(t("custominfo_title"), t("identity_reading"))
            return
        ci_cur = self._idstate.get("ci")
        if len(new_text) > cfg_engine.Engine.CUSTOM_INFO_MAX:
            messagebox.showerror(t("custominfo_title"),
                                 t("custominfo_toolong_fmt").format(max=cfg_engine.Engine.CUSTOM_INFO_MAX))
            return
        new_disp = new_text if new_text else "{} (factory default)".format(cfg_engine.Engine.CUSTOM_INFO_DEFAULT)
        old_disp = ci_cur if ci_cur else t("custominfo_unknown")
        if not messagebox.askyesno(t("custominfo_title"), t("custominfo_confirm").format(
                old=old_disp, new=new_disp, host=self.host_entry.get().strip())):
            return
        self.run_threaded(lambda: self._custominfo_apply_worker(new_text))

    def _custominfo_apply_worker(self, new_text):
        """v0.20.0 — raw backups + patch + push (engine) → reboot ladder → verify."""
        t = cfg_i18n.I18n.t
        try:
            eng = self._identity_engine()
            self.set_progress(5)
            res = eng.set_custom_info(new_text, wp_ip=self._selected_wp_ip(),
                                      work_dir=str(self.storage.base / "tmp"))
            if not res.get("flash_content_ok"):
                raise cfg_engine.EngineError(
                    "on-flash content check failed — the custom info value did not land on the modem; not rebooting")
            vparts = ["on-flash validation OK" if res.get("flash_validated") else "validation unclear",
                      "content check OK" if res.get("flash_content_ok") else "content check unclear"]
            self.log("⚡ " + t("custominfo_written_fmt").format(validate=", ".join(vparts)))
            self.set_progress(30)
            eng.flash()
            back = eng.wait_for_reboot(log_cb=self.log,
                                       progress_cb=lambda pct: self.set_progress(30 + pct * 55 // 100))
            if not back:
                raise cfg_engine.EngineError(t("no_reboot_back"))
            self.set_progress(90)
            expected = res.get("text") or cfg_engine.Engine.CUSTOM_INFO_DEFAULT
            ok, detail = eng.verify_custom_info(expected, work_dir=str(self.storage.base / "tmp"))
            self.set_progress(100)
            if not ok:
                self.log("✗ " + t("custominfo_verify_failed").format(
                    got=(detail or {}).get("custom_info") or "?"))
                self._play("apply_fail")
                return
            self.log("✔ " + t("custominfo_done_fmt").format(text=expected))
            self._idstate["ci"] = expected
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.set_progress(0)
            self.log("✗ {}: {}".format(t("failed"), e))
            self._play("apply_fail")

    def _identity_restore_pick(self, parent):
        t = cfg_i18n.I18n.t
        bundles = self.storage.list_identity_bundles()
        if not bundles:
            messagebox.showinfo(t("identity_restore_pick"), t("identity_no_bundles"))
            return
        dlg = tk.Toplevel(parent)
        dlg.title(t("identity_restore_pick"))
        dlg.geometry("660x320")
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        tree = ttk.Treeview(frm, columns=("file", "serial", "created"), show="headings", height=9)
        for col, w in (("file", 330), ("serial", 150), ("created", 140)):
            tree.heading(col, text=col)
            tree.column(col, width=w)
        tree.pack(fill="both", expand=True)
        for b in bundles:
            tree.insert("", "end", iid=b["file"], values=(b["file"], b["serial"], b["created"]))

        def go():
            sel = tree.selection()
            if not sel:
                return
            fname = sel[0]
            if not messagebox.askyesno(t("identity_restore_pick"), t("identity_restore_confirm").format(
                    file=fname, host=self.host_entry.get().strip())):
                return
            dlg.destroy()
            self.run_threaded(lambda: self._identity_restore_worker(fname))

        ttk.Button(frm, text=t("identity_apply"), command=go).pack(anchor="w", pady=(8, 0))

    def _identity_restore_worker(self, fname):
        """Write the saved hw_boardinfo back (old SN/MAC) + reboot + verify."""
        t = cfg_i18n.I18n.t
        try:
            bundles = {b["file"]: b for b in self.storage.list_identity_bundles()}
            b = bundles.get(fname)
            if not b or not b.get("raw"):
                raise cfg_engine.EngineError("identity bundle unreadable: " + fname)
            eng = self._identity_engine()
            host = self.host_entry.get().strip()
            info = {}
            try:
                info = eng.detect()
            except Exception:  # noqa: BLE001
                pass
            self.set_progress(5)
            cur = eng.read_identity(work_dir=str(self.storage.base / "tmp"), info=info)
            if cur.get("mode") == "read-only":
                raise cfg_engine.EngineError(t("identity_unsupported"))
            objs = cfg_engine.Engine.parse_boardinfo(b["raw"])
            self.storage.save_identity_bundle(
                host, info.get("model") or "", cur.get("sn") or "",
                cur.get("raw_text", ""), changes={"restore_of": fname},
                info={"sw": info.get("sw", "")})
            self.set_progress(20)
            eng.write_identity(b["raw"], wp_ip=self._selected_wp_ip(),
                               work_dir=str(self.storage.base / "tmp"), info=info)
            self.set_progress(30)
            eng.flash()
            back = eng.wait_for_reboot(log_cb=self.log,
                                       progress_cb=lambda pct: self.set_progress(30 + pct * 55 // 100))
            if not back:
                raise cfg_engine.EngineError(t("no_reboot_back"))
            self.set_progress(90)
            ok, detail = eng.verify_identity({"sn": objs.get("0x00000002", ""),
                                              "mac": objs.get("0x0000000a", "")},
                                             work_dir=str(self.storage.base / "tmp"))
            self.set_progress(100)
            if not ok:
                self.log("✗ " + t("identity_verify_failed").format(
                    sn=detail.get("sn") or "?", mac=detail.get("mac") or "?"))
                self._play("apply_fail")
                return
            self.log("✔ " + t("identity_done_fmt").format(
                sn=cfg_engine.Engine.sn_vendor_form(detail.get("sn") or ""),
                mac=detail.get("mac") or "?"))
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.set_progress(0)
            self.log("✗ {}: {}".format(t("failed"), e))
            self._play("apply_fail")

    # ---------- actions ----------
    def refresh_db(self):
        self.run_threaded(self._refresh_db)

    def _refresh_db(self):
        try:
            client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"])
            self.log("⟳ " + cfg_i18n.I18n.t("refresh_db"))
            sync = client.sync()
            self.storage.save_db(sync)
            self.license.apply_policy(sync.get("license"))  # Principle 8 — successful sync = renewal
            for m in sync.get("models", []):
                if m.get("book_url"):
                    # v0.16.1 — a failed book download must not break the sync
                    # report: the db is already saved and models/profiles are
                    # fresh; the book is an offline extra.
                    try:
                        slug = m.get("slug") or m.get("base_model", "model").lower()
                        self.storage.save_book(slug, m["book_url"], client)
                    except Exception as be:  # noqa: BLE001
                        self.log("ℹ book {}: {}".format(m.get("base_model", "?"), be))
            self.log("✓ " + cfg_i18n.I18n.t("sync_done"))
            warn = client.transport_warning()  # v0.8.1 — SSL-tolerant
            if warn:
                self.log("⚠ " + warn)
            self.reload_models()
            self.set_status()
        except Exception as e:
            self.log("✗ {}".format(e))
            self.log("◎ " + cfg_i18n.I18n.t("offline_ready"))

    def reset_creds(self):
        self.storage.clear_creds()
        messagebox.showinfo("", cfg_i18n.I18n.t("reset_creds"))
        self.root.destroy()

    def _apply_bundle_model(self, model):
        """v0.21.0 — experimental config-bundle model (#آزمایشی): download the
        model's uploaded config XML, raw-backup the modem's current config,
        write the file onto the modem (restore-only) and reboot. The whole
        config becomes exactly the uploaded file's content."""
        t = cfg_i18n.I18n.t
        try:
            if not self.creds:
                raise RuntimeError(cfg_i18n.I18n.t("err_key"))
            host = self.host_entry.get().strip()
            name = model.get("display_name") or model.get("base_model") or "?"
            self.set_progress(5)
            self.log("⬇ " + t("bundle_downloading_fmt").format(name=name))
            client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"], timeout=30)
            # v0.22.0 — the file comes through the AUTHENTICATED API route
            # (the direct uploads .xml URL answers 403 from the web server on
            # hosts that block .xml under uploads — live finding on tpptc.ir;
            # a config backup should not be public anyway). The direct URL
            # stays as a fallback for older plugins / permissive hosts.
            data = None
            try:
                data = client.bundle(int(model.get("id") or 0))
            except Exception as e_api:  # noqa: BLE001
                url = (model.get("bundle_url") or "").strip()
                if not url:
                    raise RuntimeError(t("bundle_no_url"))
                self.log("ℹ API route failed ({}) — trying the direct file URL…".format(e_api))
                data = client.download(url, timeout=60)
            head = data[:400].lstrip()
            if b"<InternetGatewayDevice" not in head:
                raise RuntimeError(t("bundle_invalid"))
            work_dir = str(self.storage.base / "tmp")
            os.makedirs(work_dir, exist_ok=True)
            gz = os.path.join(work_dir, "bundle-{}.xml.gz".format(int(time.time() * 1000) % 100000000))
            with open(gz, "wb") as f:
                f.write(gzip.compress(data))
            self.set_progress(20)
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            # safety first: raw backup of the modem's CURRENT config files
            try:
                pulls = self.engine.backup_configs_raw(wp_ip=self._selected_wp_ip(),
                                                        work_dir=work_dir)
                self.log("💾 " + t("bundle_backup_fmt").format(
                    count=len(pulls),
                    paths=", ".join(os.path.basename(p) for _, p in pulls) or "—"))
            except Exception as be:  # noqa: BLE001 — a failed backup must not block a restore-style apply
                self.log("⚠ {}: {}".format(t("bundle_backup_failed"), be))
            self.set_progress(40)
            self.engine.restore_only(gz, self._selected_wp_ip())
            self.set_progress(60)
            self.engine.flash()
            back = self.engine.wait_for_reboot(
                deadline_s=420, poll_s=10,
                log_cb=lambda m: self.log(cfg_i18n.I18n.t("waiting_reboot_fmt").format(elapsed=m)),
                progress_cb=self.set_progress)
            if back is None:
                raise RuntimeError(cfg_i18n.I18n.t("no_reboot_back"))
            self.set_progress(100)
            self.log("✔ " + t("bundle_applied_fmt").format(name=name))
            self._play("apply_success")
        except Exception as e:  # noqa: BLE001
            self.set_progress(0)
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            self._play("apply_fail")

    def conn_test(self):
        host = self.host_entry.get().strip()
        import socket
        for port in (23, 80):
            try:
                s = socket.create_connection((host, port), timeout=3)
                s.close()
                self.log("✓ " + cfg_i18n.I18n.t("reachable"))
                self._play("detect_ok")
                return
            except OSError:
                continue
        self.log("✗ " + cfg_i18n.I18n.t("not_reachable"))
        self._play("detect_fail")

    def detect(self):
        self.run_threaded(self._detect)

    def _detect(self):
        try:
            self.engine = cfg_engine.Engine(self.host_entry.get().strip(), self.current_model(), log_cb=self.log)
            info = self.engine.detect()
            self.log("✓ {}: {} / {} {}".format(cfg_i18n.I18n.t("model_detected"), info["model"], info["hw"], info["sw"]))
            if info.get("serial"):
                self.log("ℹ " + cfg_i18n.I18n.t("serial_fmt").format(serial=info["serial"]))
            self._play("detect_ok")
        except Exception as e:
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            self._evidence("detect", e)
            self._play("detect_fail")

    def apply_profile(self):
        self.run_threaded(self._apply_profile)

    def _apply_profile(self):
        try:
            model = self.current_model()
            # v0.21.0 — experimental config-bundle models (#آزمایشی, uploaded
            # from the plugin admin): apply = write the model's OWN uploaded
            # config file onto the modem (whole-tree replace + reboot) — no
            # recipe/profile stage at all.
            if model and (model.get("engine") or "") == "huawei_config_bundle":
                self._apply_bundle_model(model)
                return
            profile = self.current_profile()
            batch_row = getattr(self, "_batch_row", None)
            if batch_row is not None:
                recipe, skip_note = self._batch_recipe_or_skip(model, batch_row)
                if recipe is None:
                    # nothing defined for THIS model → consume the row politely
                    self.log("⚠ " + cfg_i18n.I18n.t("batch_row_skip_fmt").format(
                        rowno=batch_row.get("__rowno"), note=skip_note))
                    self._batch.mark_skipped(batch_row, skip_note)
                    self._batch_row = None
                    self._batch_update_label()
                    return
                profile = profile or {"name": (batch_row.get("profile") or "batch row")}
            elif not model or not profile:
                self.log("✗ no model/profile")
                return
            if not self.creds:
                raise RuntimeError(cfg_i18n.I18n.t("err_key"))
            host = self.host_entry.get().strip()
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            if batch_row is None:
                recipe = cfg_engine.recipe_from_profile(model, profile.get("data") or {})
            recipe["fw_backup_enable"] = False
            work_dir = str(self.storage.base / "tmp")
            os.makedirs(work_dir, exist_ok=True)
            self.set_progress(5)
            self.log("▶ " + cfg_i18n.I18n.t("preparing"))
            # v0.7.4 — best-effort: open the Windows firewall for inbound TFTP
            # (UDP port <tftp_port>) BEFORE any transfer; the most common real-world
            # 'apply stops midway' cause is a silently dropped modem→PC UDP flow.
            fw = self.engine.ensure_firewall_rule()
            if fw == "denied":
                self.log("⚠ " + cfg_i18n.I18n.t("firewall_denied"))
            else:
                self.log("ℹ " + cfg_i18n.I18n.t("firewall_ok"))
            wp_ip = self._selected_wp_ip()
            if wp_ip:
                self.storage.set_setting("lan_ip", wp_ip)  # typed manual pick persists too
            if batch_row is not None:
                # v0.10.0 — empty rows mean 'keep the modem's own defaults';
                # when the recipe carries no TR-069 change and no WAN change
                # there is nothing to push — record and move on.
                has_acs = any(k in recipe for k in (
                    "acs_enable", "acs_url", "acs_user", "acs_pass", "cr_user", "cr_pass",
                    "inform_interval", "inform_time", "dscp"))
                if not has_acs and not (recipe.get("wans") or []) and not recipe.get("wifi_apply"):
                    self.log("ℹ batch row #{r}: no modem-touching fields — recording only".format(
                        r=batch_row.get("__rowno")))
                    info = {"serial": "", "hw": "", "sw": ""}
                    try:
                        d = self.engine.detect()
                        info.update({"serial": d.get("serial") or "", "hw": d.get("hw", ""), "sw": d.get("sw", "")})
                    except Exception:  # noqa: BLE001 — recording must not fail
                        pass
                    self._batch_after_apply(model.get("base_model", ""), info.get("serial"), info)
                    self.set_progress(100)
                    self._play("saved")
                    return
            result = self.engine.prepare(recipe, wp_ip, work_dir)
            self._play("apply_start")
            self.set_progress(45)
            for s in result["steps"]:
                self.log("  • " + s)
            if result.get("wifi"):
                for b in result["wifi"]:
                    self.log("  📶 SSID: {} | pass: {}".format(b["ssid"], b["pass"]))
            self.log("▶ " + cfg_i18n.I18n.t("flashing"))
            self.set_progress(55)
            self.engine.flash()
            if (result or {}).get("apply_mode") == "web-set":
                # v0.16.4 — web-set writes are LIVE and persisted without a
                # reboot (v0.15.1 field law); there is nothing to wait for.
                # The old unconditional wait just burned ~10s of dead polling.
                self.set_progress(88)
                self.log("ℹ " + cfg_i18n.I18n.t("webset_nowait"))
            else:
                self.set_progress(62)
                self.log("⏳ " + cfg_i18n.I18n.t("waiting"))
                # v0.7.4 — smarter reboot wait: TCP probe + live feedback + 420s budget.
                # The old loop (240s, silent 8s sleeps, full telnet login as the probe)
                # looked 'stuck midway' and timed out on slower GPON re-syncs.
                back = self.engine.wait_for_reboot(
                    deadline_s=420, poll_s=10,
                    log_cb=lambda m: self.log(cfg_i18n.I18n.t("waiting_reboot_fmt").format(elapsed=m)),
                    progress_cb=self.set_progress)
                if back is None:
                    raise RuntimeError(cfg_i18n.I18n.t("no_reboot_back"))
                self.log("✓ " + cfg_i18n.I18n.t("modem_back_fmt").format(elapsed=back))
                self._play("reboot_back")
            self.set_progress(92)
            self.log("▶ " + cfg_i18n.I18n.t("verifying"))
            ver = self.engine.verify(self._selected_wp_ip(), work_dir, recipe)
            self.log("✓ TR-069 URL: {}".format(ver.get("tr069", {}).get("URL", "—")))
            self.log("✓ WANs: {}".format(len(ver.get("wans", []))))
            # v0.16.4 — THE FALSE-SUCCESS FIX (field report: 'the app announces
            # success but nothing is applied'). The verify report is now
            # AUTHORITATIVE: every critical expectation (TR-069 URL, each
            # recipe WAN on the modem, the all-port binding, LAN Layer3, WiFi)
            # must be proven against the live modem, or the apply FAILS here.
            if not ver.get("ok"):
                for p in ver.get("problems") or []:
                    self.log("  ✗ " + p)
                raise RuntimeError(cfg_i18n.I18n.t("verify_failed_fmt").format(
                    n=len(ver.get("problems") or []),
                    first=(ver.get("problems") or ["verification failed"])[0]))
            for p in ver.get("problems") or []:
                self.log("  ⚠ " + p)
            if (ver.get("checks") or {}).get("binding"):
                b = ver["checks"]["binding"]
                self.log("✓ binding: {} → {}".format(
                    b.get("wan"), ", ".join(b.get("ports") or [])))
            # v0.22.0 — Custom Info از پروفایل (پیشفرض TPPTC): وریفایِ
            # best-effort بعد از ریبوت (شکستش اعمال را باطل نمی‌کند).
            _ci_r = str((recipe.get("device") or {}).get("custom_info") or "").strip()
            if _ci_r:
                try:
                    ok_ci, _d_ci = self.engine.verify_custom_info(
                        _ci_r, work_dir=str(self.storage.base / "tmp"))
                    if ok_ci:
                        self.log("✔ Custom Info (profile): {}".format(_ci_r))
                    else:
                        self.log("⚠ Custom Info (profile) not verified on the modem — got {!r}".format(
                            (_d_ci or {}).get("custom_info")))
                except Exception as e_ci:  # noqa: BLE001 — non-fatal
                    self.log("⚠ Custom Info (profile) verify skipped: {}".format(e_ci))
            self.set_progress(100)
            self.log("✔ " + cfg_i18n.I18n.t("done"))
            self._play("apply_success")
            # Principle 8 — local backup always (fully offline) + optional online upload when online
            info = result.get("info") or {}
            serial = (info.get("serial") or "").strip().upper()
            bundle = self._save_local_backup(model, result, serial=serial)
            self._upload_backup_online(bundle, host, model.get("base_model", ""), serial=serial)
            # v0.9.0 — remember the serial so the post-reboot watcher transition
            # does not re-trigger the auto-apply, then ask for the install address
            if serial and getattr(self, "_watcher", None):
                self._watcher.note_applied(serial)
            # v0.16.1 — persist the serial too: the auto-config must never
            # re-apply to this modem in ANY future session (field request).
            # v0.16.3 — together with the profile FINGERPRINT: an unchanged
            # re-plug is skipped, an operator profile edit re-provisions.
            if serial:
                try:
                    fp = self._profile_fp(
                        model,
                        profile if batch_row is None else {"name": "batch row", "data": recipe})
                    self.storage.remember_applied_serial(serial, fp)
                except Exception:  # noqa: BLE001 — never fail the apply for this
                    pass
            if (result or {}).get("apply_mode") == "web-set":
                # v0.16.3 — field law (V3R016): the warm reboot that follows a
                # web-set apply keeps the modem's dynamic web layer down until
                # the next COLD power-cycle. The settings persist and the
                # modem works; only the next web-based reconfigure needs the
                # power-cycle first. Say it once, clearly, at the right place.
                self.log("ℹ " + cfg_i18n.I18n.t("webset_cold_cycle_fmt"))
            if batch_row is not None:
                # v0.10.0 — consume the row (serial+model written INTO the Excel
                # file) and line up the next one; the address column, when the
                # operator filled it, lands in the install log automatically.
                self._batch_after_apply(model.get("base_model", ""), serial, info)
                return
            profile_name = profile.get("name") or ""
            self.root.after(0, lambda: self._ask_install_info(info, profile_name))
        except cfg_engine.WebLayerDownError as e:
            # v0.16.8 — dead-web FIELD MODE: evidence + recovery ladder + the
            # auto-completion loop (the apply finishes by itself on revival)
            self._webdown_field_mode(e)
        except Exception as e:
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
            # v0.16.7 — known fatal states get their Persian recovery mirror
            if cfg_engine.WEB_LAYER_DOWN_MSG in str(e):
                self.log(cfg_engine.WEB_LAYER_DOWN_FA)
            self._evidence("apply", e)
            self._play("apply_fail")
        # busy reset is centralized in run_threaded (v0.7.4)

    def _save_local_backup(self, model, result, serial=""):
        """Save the offline backup bundle (Principle 8 — local, no internet needed).
        v0.10.0 — the bundle file is keyed by the modem's SERIAL (falls back to
        the host) and carries it in the meta, so the Backups window can group
        and restore per device."""
        try:
            gz_bytes = None
            if result.get("config_gz_path"):
                with open(result["config_gz_path"], "rb") as f:
                    gz_bytes = f.read()
            board = None
            if result.get("boardinfo_path"):
                try:
                    with open(result["boardinfo_path"], "rb") as f:
                        board = f.read()
                except OSError:
                    board = None
            host = self.host_entry.get().strip()
            path = self.storage.save_backup_bundle(
                host, model.get("base_model", ""), result.get("config_xml"), gz_bytes,
                boardinfo=board, deviceinfo="{} / {}".format(
                    (result.get("info") or {}).get("hw", ""), (result.get("info") or {}).get("sw", "")),
                extra_files=[("raw-{}".format(n), rp)
                             for n, (_, rp) in enumerate(result.get("raw_backups") or [])],
                serial=serial, info=result.get("info") or {})
            self.log("💾 " + cfg_i18n.I18n.t("backup_local_fmt").format(path))
            return path
        except Exception as e:
            self.log("✗ backup: {}".format(e))
            return None

    def _upload_backup_online(self, bundle_path, host, model_name, serial="", note=""):
        """OPTIONAL online extra (Principle 8): copy the bundle to the site.
        Best-effort with a short timeout — offline failure is silent and harmless.
        v0.10.0 — carries the serial so the server files it per device."""
        if not bundle_path or not self.creds:
            return
        try:
            client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"], timeout=30)
            res = client.upload_backup(
                str(bundle_path), host=host, model=model_name,
                created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                serial=serial, note=note)
            self.license.record_check()  # every valid server-side call counts as a check-in
            self.log("☁ " + cfg_i18n.I18n.t("backup_online_fmt").format(res.get("file", "?")))
        except Exception:
            self.log("ℹ " + cfg_i18n.I18n.t("backup_online_skip"))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
