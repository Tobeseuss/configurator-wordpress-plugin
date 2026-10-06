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
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

from cfglib import api as cfg_api
from cfglib import engine as cfg_engine
from cfglib import i18n as cfg_i18n
from cfglib import __version__ as APP_VERSION
from cfglib.lanip import is_ipv4, list_local_ips
from cfglib.license import License
from cfglib.storage import Storage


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
    def __init__(self):
        self.storage = Storage()
        self.creds = self.storage.load_creds()
        self.db = self.storage.load_db()
        self.engine = None
        self.busy = False
        self.license = License(self.storage)

        self.root = tk.Tk()
        self.root.title("{}  ·  v{}".format(cfg_i18n.I18n.t("app_title"), APP_VERSION))
        self.root.geometry("880x640")
        enable_clipboard(self.root)

        if not self.creds:
            self.show_connect_dialog()
        if self.creds and self.license.is_blocked():
            # اصل ۸ — بازه تمدید گذشته؛ فقط پنجره تمدید باز می‌شود (اینترنت یک‌بار لازم است)
            self.show_license_window()
            return
        self.build_ui()
        self.set_status()
        self.notify_license_state()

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
            """Step-by-step connection diagnosis — v0.7.2 (پاسخ به باگ‌ریپورت اتصال)."""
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
            self.license.apply_policy(hs.get("license"))  # اصل ۸ — اتصال موفق = تمدید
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
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text=cfg_i18n.I18n.t("refresh_db"), command=self.refresh_db).pack(side="left")
        self.status_lbl = ttk.Label(top, text="")
        self.status_lbl.pack(side="left", padx=12)
        menubar = tk.Menu(self.root)
        m = tk.Menu(menubar, tearoff=0)
        m.add_command(label=cfg_i18n.I18n.t("reset_creds"), command=self.reset_creds)
        m.add_command(label=cfg_i18n.I18n.t("lang_menu"), command=self.toggle_lang)
        m.add_separator()
        m.add_command(label=cfg_i18n.I18n.t("exit"), command=self.root.destroy)
        menubar.add_cascade(label="⚙", menu=m)
        self.root.config(menu=menubar)

        mid = ttk.Frame(self.root, padding=8)
        mid.pack(fill="both", expand=True)
        ttk.Label(mid, text=cfg_i18n.I18n.t("models")).grid(row=0, column=0, sticky="w")
        self.model_box = ttk.Combobox(mid, state="readonly", width=34)
        self.model_box.grid(row=1, column=0, sticky="we", pady=3)
        self.model_box.bind("<<ComboboxSelected>>", lambda e: self.load_profiles())

        ttk.Label(mid, text=cfg_i18n.I18n.t("profiles")).grid(row=2, column=0, sticky="w")
        self.profile_box = ttk.Combobox(mid, state="readonly", width=34)
        self.profile_box.grid(row=3, column=0, sticky="we", pady=3)

        ttk.Label(mid, text=cfg_i18n.I18n.t("host")).grid(row=0, column=1, sticky="w", padx=(16, 0))
        self.host_entry = ttk.Entry(mid, width=18)
        self.host_entry.insert(0, "192.168.100.1")
        self.host_entry.grid(row=1, column=1, sticky="w", padx=(16, 0))
        ttk.Button(mid, text=cfg_i18n.I18n.t("conn_test"), command=self.conn_test).grid(row=2, column=1, sticky="w", padx=(16, 0))
        ttk.Button(mid, text=cfg_i18n.I18n.t("detect"), command=self.detect).grid(row=3, column=1, sticky="w", padx=(16, 0))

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

        ttk.Button(mid, text=cfg_i18n.I18n.t("apply"), command=self.apply_profile).grid(
            row=4, column=0, rowspan=2, sticky="we", pady=8)

        mid.columnconfigure(0, weight=1)

        ttk.Label(self.root, text=cfg_i18n.I18n.t("log"), padding=(8, 0)).pack(anchor="w")
        self.log_box = scrolledtext.ScrolledText(self.root, height=16, font=("Consolas", 9))
        self.log_box.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        self.progress = ttk.Progressbar(self.root, mode="determinate")
        self.progress.pack(fill="x", padx=8, pady=(0, 8))

        attach_context_menu(self.host_entry, cfg_i18n.I18n.t)
        attach_context_menu(self.lan_ip_box, cfg_i18n.I18n.t)
        attach_context_menu(self.log_box, cfg_i18n.I18n.t)

        self.refresh_lan_ips()
        self.reload_models()

    # ---------- LAN IP (v0.8.2) ----------
    def refresh_lan_ips(self, keep=None):
        """(Re)list local IPv4s — modem-routed interface first. Keeps the
        current selection when still valid, else falls back to the saved pick
        or 'auto'."""
        host = self.host_entry.get().strip()
        ips = [ip for ip in list_local_ips(host) if ip != "127.0.0.1"] or ["127.0.0.1"]
        values = ["auto"] + ips
        self.lan_ip_box["values"] = values
        cur = (self.lan_ip_box.get() or "").strip() if hasattr(self, "lan_ip_box") else ""
        saved = (self.storage.get_setting("lan_ip") or "").strip()
        pick = "auto"
        for cand in (keep, cur, saved):
            cand = (cand or "").strip()
            if cand == "auto" or cand in ips:
                pick = cand
                break
            if is_ipv4(cand):  # manually typed address not present in the probe list
                pick = cand
                break
        self.lan_ip_box.set(pick)

    def _on_lan_ip_pick(self, _event=None):
        val = (self.lan_ip_box.get() or "auto").strip()
        self.storage.set_setting("lan_ip", None if val == "auto" else val)

    def _selected_wp_ip(self):
        """None → Engine auto-resolves via the modem route (v0.8.2)."""
        val = (self.lan_ip_box.get() if hasattr(self, "lan_ip_box") else "auto") or "auto"
        val = val.strip()
        return val if (val and val != "auto" and is_ipv4(val)) else None

    # ---------- helpers ----------
    def log(self, text):
        def append():
            self.log_box.insert("end", "{}\n".format(text))
            self.log_box.see("end")
        self.root.after(0, append)

    def set_progress(self, pct):
        self.root.after(0, lambda: self.progress.configure(value=max(0, min(100, pct))))

    def reload_models(self):
        self.db = self.storage.load_db()
        models = (self.db or {}).get("models", [])
        names = ["{} ({})".format(m.get("display_name") or m.get("base_model"), m.get("sw_hint") or "?") for m in models]
        self.model_box["values"] = names
        if names:
            self.model_box.current(0)
            self.load_profiles()

    def current_model(self):
        db = self.storage.load_db() or {}
        models = db.get("models", [])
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

    # ---------- actions ----------
    def refresh_db(self):
        self.run_threaded(self._refresh_db)

    def _refresh_db(self):
        try:
            client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"])
            self.log("⟳ " + cfg_i18n.I18n.t("refresh_db"))
            sync = client.sync()
            self.storage.save_db(sync)
            self.license.apply_policy(sync.get("license"))  # اصل ۸ — سینک موفق = تمدید
            for m in sync.get("models", []):
                if m.get("book_url"):
                    slug = m.get("slug") or m.get("base_model", "model").lower()
                    self.storage.save_book(slug, m["book_url"], client)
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

    def toggle_lang(self):
        cfg_i18n.I18n.lang = "en" if cfg_i18n.I18n.lang == "fa" else "fa"
        self.root.destroy()
        App()

    def conn_test(self):
        host = self.host_entry.get().strip()
        import socket
        for port in (23, 80):
            try:
                s = socket.create_connection((host, port), timeout=3)
                s.close()
                self.log("✓ " + cfg_i18n.I18n.t("reachable"))
                return
            except OSError:
                continue
        self.log("✗ " + cfg_i18n.I18n.t("not_reachable"))

    def detect(self):
        self.run_threaded(self._detect)

    def _detect(self):
        try:
            self.engine = cfg_engine.Engine(self.host_entry.get().strip(), self.current_model(), log_cb=self.log)
            info = self.engine.detect()
            self.log("✓ {}: {} / {} {}".format(cfg_i18n.I18n.t("model_detected"), info["model"], info["hw"], info["sw"]))
        except Exception as e:
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))

    def apply_profile(self):
        self.run_threaded(self._apply_profile)

    def _apply_profile(self):
        try:
            model = self.current_model()
            profile = self.current_profile()
            if not model or not profile:
                self.log("✗ no model/profile")
                return
            if not self.creds:
                raise RuntimeError(cfg_i18n.I18n.t("err_key"))
            host = self.host_entry.get().strip()
            self.engine = cfg_engine.Engine(host, model, log_cb=self.log)
            recipe = cfg_engine.recipe_from_profile(model, profile.get("data") or {})
            recipe["fw_backup_enable"] = False
            work_dir = str(self.storage.base / "tmp")
            import os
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
            result = self.engine.prepare(recipe, wp_ip, work_dir)
            self.set_progress(45)
            for s in result["steps"]:
                self.log("  • " + s)
            if result.get("wifi"):
                for b in result["wifi"]:
                    self.log("  📶 SSID: {} | pass: {}".format(b["ssid"], b["pass"]))
            self.log("▶ " + cfg_i18n.I18n.t("flashing"))
            self.set_progress(55)
            self.engine.flash()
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
            self.set_progress(92)
            self.log("▶ " + cfg_i18n.I18n.t("verifying"))
            ver = self.engine.verify(self._selected_wp_ip(), work_dir, recipe)
            self.log("✓ TR-069 URL: {}".format(ver.get("tr069", {}).get("URL", "—")))
            self.log("✓ WANs: {}".format(len(ver.get("wans", []))))
            self.set_progress(100)
            self.log("✔ " + cfg_i18n.I18n.t("done"))
            # اصل ۸ — بکاپ محلی همیشه (آفلاین کامل) + آپلود اختیاری روی سایت اگر آنلاین باشد
            bundle = self._save_local_backup(model, result)
            self._upload_backup_online(bundle, host, model.get("base_model", ""))
        except Exception as e:
            self.log("✗ {}: {}".format(cfg_i18n.I18n.t("failed"), e))
        # busy reset is centralized in run_threaded (v0.7.4)

    def _save_local_backup(self, model, result):
        """Save the offline backup bundle (Principle 8 — local, no internet needed)."""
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
                             for n, (_, rp) in enumerate(result.get("raw_backups") or [])])
            self.log("💾 " + cfg_i18n.I18n.t("backup_local_fmt").format(path))
            return path
        except Exception as e:
            self.log("✗ backup: {}".format(e))
            return None

    def _upload_backup_online(self, bundle_path, host, model_name):
        """OPTIONAL online extra (Principle 8): copy the bundle to the site.
        Best-effort with a short timeout — offline failure is silent and harmless."""
        if not bundle_path or not self.creds:
            return
        try:
            client = cfg_api.ApiClient(self.creds["api_base"], self.creds["api_key"], timeout=30)
            res = client.upload_backup(
                str(bundle_path), host=host, model=model_name,
                created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            self.license.record_check()  # هر تماس معتبر سمت سرور شمرده می‌شود
            self.log("☁ " + cfg_i18n.I18n.t("backup_online_fmt").format(res.get("file", "?")))
        except Exception:
            self.log("ℹ " + cfg_i18n.I18n.t("backup_online_skip"))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
