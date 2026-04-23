import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import subprocess
import threading
import json
import os
import ctypes
import time

# ── Win32 ─────────────────────────────────────────────────────────────────────
user32 = ctypes.windll.user32

class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT),
                ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

def force_display_refresh():
    """Force Windows to flush its display cache before we query monitors."""
    try:
        HWND_BROADCAST   = 0xFFFF
        WM_DISPLAYCHANGE = 0x007E
        SMTO_ABORTIFHUNG = 0x0002
        result = ctypes.c_ulong(0)
        user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_DISPLAYCHANGE, 0, 0,
            SMTO_ABORTIFHUNG, 1000, ctypes.byref(result))
    except Exception:
        pass
    try:
        ctypes.windll.user32.ChangeDisplaySettingsW(None, 0)
    except Exception:
        pass
    time.sleep(0.5)

def get_monitors():
    """Detect all currently connected monitors (always fresh)."""
    monitors = []
    def cb(hMon, hDC, lpRect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hMon, ctypes.byref(info))
        r = info.rcMonitor
        monitors.append({
            "x": r.left,  "y": r.top,
            "w": r.right  - r.left,
            "h": r.bottom - r.top,
            "primary": bool(info.dwFlags & 1)
        })
        return True
    Proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_ulong,
                               ctypes.c_ulong, ctypes.POINTER(RECT), ctypes.c_long)
    user32.EnumDisplayMonitors(None, None, Proc(cb), 0)
    return monitors

def wait_for_window(pid, timeout=15):
    Proc  = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_ulong, ctypes.c_long)
    found = [0]
    def cb(hwnd, _):
        wpid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid and user32.IsWindowVisible(hwnd):
            rect = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left > 10:
                found[0] = hwnd
                return False
        return True
    deadline = time.time() + timeout
    while time.time() < deadline:
        found[0] = 0
        user32.EnumWindows(Proc(cb), 0)
        if found[0]:
            return found[0]
        time.sleep(0.4)
    return None

def place_window(hwnd, mon):
    GWL_STYLE     = -16
    WS_CAPTION    = 0x00C00000
    WS_THICKFRAME = 0x00040000
    SW_RESTORE    = 9
    style = user32.GetWindowLongW(hwnd, GWL_STYLE)
    style &= ~(WS_CAPTION | WS_THICKFRAME)
    user32.SetWindowLongW(hwnd, GWL_STYLE, style)
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.MoveWindow(hwnd, mon["x"], mon["y"], mon["w"], mon["h"], True)
    user32.SetForegroundWindow(hwnd)

# ── Video library ─────────────────────────────────────────────────────────────
VIDEOS_DIR = os.path.join(os.path.expanduser("~"), "ScreenCastPro", "Videos")
os.makedirs(VIDEOS_DIR, exist_ok=True)

VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov", ".wmv",
              ".flv", ".webm", ".ts", ".m4v", ".mpeg"}

def get_library():
    try:
        return sorted([f for f in os.listdir(VIDEOS_DIR)
                       if os.path.splitext(f)[1].lower() in VIDEO_EXTS])
    except Exception:
        return []

def copy_to_library(src_path, progress_cb=None):
    filename = os.path.basename(src_path)
    dst_path = os.path.join(VIDEOS_DIR, filename)
    if os.path.exists(dst_path) and \
       os.path.getsize(dst_path) == os.path.getsize(src_path):
        return dst_path
    total = os.path.getsize(src_path)
    done  = 0
    CHUNK = 1024 * 1024
    with open(src_path, "rb") as src, open(dst_path, "wb") as dst:
        while True:
            chunk = src.read(CHUNK)
            if not chunk:
                break
            dst.write(chunk)
            done += len(chunk)
            if progress_cb:
                progress_cb(done, total)
    return dst_path

# ── Settings ──────────────────────────────────────────────────────────────────
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), "ScreenCastPro", "settings.json")

def load_settings():
    try:
        with open(SETTINGS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}

def save_settings(data):
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

# ── VLC ───────────────────────────────────────────────────────────────────────
VLC_PATHS = [
    r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
]

def find_vlc():
    for p in VLC_PATHS:
        if os.path.exists(p):
            return p
    return None

# ── Theme ─────────────────────────────────────────────────────────────────────
BG      = "#0f0f13"
CARD    = "#1a1a24"
CARD2   = "#22222e"
ACCENT  = "#ff6b35"
ACCENT2 = "#ff9a6c"
TEXT    = "#f0ede8"
MUTED   = "#6b6880"
SUCCESS = "#2ecc71"
DANGER  = "#e74c3c"
BORDER  = "#2a2a3a"
GREEN   = "#1e3a2a"

FT = ("Segoe UI", 20, "bold")
FL = ("Segoe UI", 10)
FB = ("Segoe UI", 10, "bold")
FS = ("Segoe UI", 9)
FH = ("Segoe UI", 12, "bold")

# ── App ───────────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        self.root     = root
        self.root.title("ScreenCast Pro")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

        self.monitors = get_monitors()
        self.vlc      = find_vlc()
        self.settings = load_settings()
        self.procs    = []
        self.slots    = []

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.update_idletasks()
        W  = self.root.winfo_width()
        H  = self.root.winfo_height()
        SW = self.root.winfo_screenwidth()
        SH = self.root.winfo_screenheight()
        self.root.geometry(f"+{(SW-W)//2}+{(SH-H)//2}")

    # ── Build UI ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        tk.Frame(self.root, bg=ACCENT, height=5).pack(fill="x")

        # ── Header ──
        top = tk.Frame(self.root, bg=BG, pady=18, padx=28)
        top.pack(fill="x")
        tk.Label(top, text="ScreenCast Pro", font=FT,
                 bg=BG, fg=TEXT).pack(side="left")

        vlc_ok = self.vlc is not None
        tk.Label(top,
                 text="VLC ready" if vlc_ok else "VLC not found",
                 font=FS,
                 bg=GREEN if vlc_ok else "#3a1e1e",
                 fg=SUCCESS if vlc_ok else DANGER,
                 padx=10, pady=4).pack(side="right", padx=4)

        # Screen count badge — live updated on refresh
        self.screen_badge_var = tk.StringVar(
            value=self._screen_badge_text())
        tk.Label(top, textvariable=self.screen_badge_var,
                 font=FS, bg="#1e2a3a", fg="#6ab0ff",
                 padx=10, pady=4).pack(side="right", padx=4)

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=28)

        # ── Video Library ──
        lib_hdr = tk.Frame(self.root, bg=BG, padx=28, pady=14)
        lib_hdr.pack(fill="x")
        tk.Label(lib_hdr, text="Video Library", font=FB,
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(lib_hdr, text=f"  {VIDEOS_DIR}",
                 font=FS, bg=BG, fg=MUTED).pack(side="left")

        tk.Button(lib_hdr, text="Open Folder",
                  font=FS, bg=CARD2, fg=MUTED,
                  relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
                  activebackground=BORDER, activeforeground=TEXT,
                  command=lambda: os.startfile(VIDEOS_DIR)).pack(side="right")
        tk.Button(lib_hdr, text="+ Add Video",
                  font=FS, bg=CARD2, fg=TEXT,
                  relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
                  activebackground=ACCENT, activeforeground="white",
                  command=self._import_video).pack(side="right", padx=4)

        lib_frame = tk.Frame(self.root, bg=BG, padx=28, pady=4)
        lib_frame.pack(fill="x")
        self.lib_listbox = tk.Listbox(
            lib_frame, height=3,
            bg=CARD2, fg=TEXT, font=FS,
            selectbackground=ACCENT, selectforeground="white",
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=ACCENT,
            activestyle="none"
        )
        self.lib_listbox.pack(fill="x", side="left", expand=True)
        sb = tk.Scrollbar(lib_frame, orient="vertical",
                          command=self.lib_listbox.yview)
        sb.pack(side="right", fill="y")
        self.lib_listbox.config(yscrollcommand=sb.set)
        self._refresh_library()

        # Progress bar (hidden until copy)
        self.prog_frame = tk.Frame(self.root, bg=BG, padx=28)
        self.prog_frame.pack(fill="x")
        self.prog_label = tk.Label(self.prog_frame, text="",
                                    font=FS, bg=BG, fg=MUTED)
        self.prog_label.pack(anchor="w")
        self.progress = ttk.Progressbar(self.prog_frame, length=400,
                                         mode="determinate")

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=28, pady=10)

        # ── Screen Slots header with Refresh ──
        slots_hdr = tk.Frame(self.root, bg=BG, padx=28, pady=6)
        slots_hdr.pack(fill="x")
        tk.Label(slots_hdr, text="Screen Assignment", font=FB,
                 bg=BG, fg=ACCENT).pack(side="left")

        # Refresh button — re-detects monitors and rebuilds slots
        tk.Button(slots_hdr, text="Refresh Screens",
                  font=FS, bg=CARD2, fg="#6ab0ff",
                  relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
                  activebackground=BORDER, activeforeground=TEXT,
                  command=self._refresh_screens).pack(side="right")

        # Scrollable slots area (handles 20+ screens gracefully)
        slots_outer = tk.Frame(self.root, bg=BG, padx=28)
        slots_outer.pack(fill="both", expand=True)

        self.slots_canvas = tk.Canvas(slots_outer, bg=BG,
                                       highlightthickness=0)
        slots_scroll = tk.Scrollbar(slots_outer, orient="vertical",
                                     command=self.slots_canvas.yview)
        self.slots_canvas.config(yscrollcommand=slots_scroll.set)

        self.slots_canvas.pack(side="left", fill="both", expand=True)
        slots_scroll.pack(side="right", fill="y")

        self.slots_frame = tk.Frame(self.slots_canvas, bg=BG)
        self.slots_canvas_window = self.slots_canvas.create_window(
            (0, 0), window=self.slots_frame, anchor="nw")

        self.slots_frame.bind("<Configure>", self._on_slots_resize)
        self.slots_canvas.bind("<Configure>", self._on_canvas_resize)

        # Mouse wheel scroll
        self.slots_canvas.bind_all("<MouseWheel>",
            lambda e: self.slots_canvas.yview_scroll(
                int(-1 * (e.delta / 120)), "units"))

        # Build one slot per connected monitor
        saved = self.settings.get("slots", [])
        for i, mon in enumerate(self.monitors):
            self._add_slot(saved[i] if i < len(saved) else {}, mon_idx=i)

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=28, pady=6)

        # ── Controls ──
        ctrl = tk.Frame(self.root, bg=BG, padx=28, pady=14)
        ctrl.pack(fill="x")

        self.loop_var = tk.BooleanVar(value=self.settings.get("loop", True))
        tk.Checkbutton(ctrl, text="Loop", variable=self.loop_var,
                       font=FL, bg=BG, fg=TEXT, selectcolor=CARD,
                       activebackground=BG, activeforeground=TEXT
                       ).pack(side="left")

        self.fs_var = tk.BooleanVar(value=self.settings.get("fullscreen", True))
        tk.Checkbutton(ctrl, text="Fullscreen", variable=self.fs_var,
                       font=FL, bg=BG, fg=TEXT, selectcolor=CARD,
                       activebackground=BG, activeforeground=TEXT
                       ).pack(side="left", padx=12)

        self.audio_var = tk.BooleanVar(value=self.settings.get("audio", False))
        tk.Checkbutton(ctrl, text="Audio", variable=self.audio_var,
                       font=FL, bg=BG, fg=TEXT, selectcolor=CARD,
                       activebackground=BG, activeforeground=TEXT
                       ).pack(side="left")

        self.stop_btn = tk.Button(ctrl, text="Stop All",
                                   font=FB, bg=CARD, fg=DANGER,
                                   relief="flat", cursor="hand2", bd=0,
                                   padx=18, pady=10,
                                   activebackground=BORDER,
                                   activeforeground=DANGER,
                                   command=self._stop_all, state="disabled")
        self.stop_btn.pack(side="right", padx=8)

        self.start_btn = tk.Button(ctrl, text="Start Playing",
                                    font=FH, bg=ACCENT, fg="white",
                                    relief="flat", cursor="hand2", bd=0,
                                    padx=26, pady=11,
                                    activebackground=ACCENT2,
                                    activeforeground="white",
                                    command=self._start_all)
        self.start_btn.pack(side="right")

        # Status bar
        self.status_var = tk.StringVar(value="Ready.")
        tk.Label(self.root, textvariable=self.status_var,
                 font=FS, bg="#0a0a10", fg=MUTED,
                 anchor="w", padx=28, pady=5).pack(fill="x", side="bottom")

    def _screen_badge_text(self):
        n = len(self.monitors)
        return f"{n} screen{'s' if n != 1 else ''} connected"

    def _on_slots_resize(self, event):
        self.slots_canvas.config(scrollregion=self.slots_canvas.bbox("all"))

    def _on_canvas_resize(self, event):
        self.slots_canvas.itemconfig(self.slots_canvas_window, width=event.width)

    # ── Screen Refresh ────────────────────────────────────────────────────────
    def _refresh_screens(self):
        """Force Windows to re-query displays, then rebuild slots."""
        self.status_var.set("Detecting screens… please wait.")
        self.root.update_idletasks()

        def do_refresh():
            force_display_refresh()          # flush Windows display cache
            new_monitors = get_monitors()    # now get the real list

            def apply():
                saved = [s.serialize() for s in self.slots]
                for s in self.slots:
                    s.destroy()
                self.slots.clear()

                self.monitors = new_monitors
                self.screen_badge_var.set(self._screen_badge_text())

                for i, mon in enumerate(self.monitors):
                    prev = saved[i] if i < len(saved) else {}
                    self._add_slot(prev, mon_idx=i)

                n = len(self.monitors)
                self.status_var.set(
                    f"Refreshed — {n} screen{'s' if n!=1 else ''} detected.")

            self.root.after(0, apply)

        threading.Thread(target=do_refresh, daemon=True).start()

    # ── Library ───────────────────────────────────────────────────────────────
    def _refresh_library(self):
        self.lib_listbox.delete(0, tk.END)
        files = get_library()
        if files:
            for f in files:
                self.lib_listbox.insert(tk.END, f"  {f}")
        else:
            self.lib_listbox.insert(
                tk.END, "  No videos yet — click '+ Add Video'")
        for s in self.slots:
            s.refresh_videos()

    def _import_video(self):
        paths = filedialog.askopenfilenames(
            title="Select Video File(s) to Import",
            filetypes=[
                ("Video files",
                 "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.ts *.m4v *.mpeg"),
                ("All files", "*.*"),
            ]
        )
        if paths:
            threading.Thread(target=self._do_import,
                             args=(paths,), daemon=True).start()

    def _do_import(self, paths):
        self.root.after(0, lambda: self.progress.pack(fill="x", pady=4))
        for src in paths:
            name    = os.path.basename(src)
            size_mb = os.path.getsize(src) / (1024 * 1024)
            dst     = os.path.join(VIDEOS_DIR, name)
            if os.path.exists(dst) and \
               os.path.getsize(dst) == os.path.getsize(src):
                self.root.after(0, lambda n=name:
                    self.status_var.set(f"'{n}' already in library."))
                continue
            self.root.after(0, lambda n=name, s=size_mb:
                self.prog_label.config(
                    text=f"Copying: {n}  ({s:.1f} MB)"))

            def prog_cb(done, total, n=name):
                pct = int(done / total * 100)
                self.root.after(0, lambda: self.progress.config(value=pct))
                self.root.after(0, lambda p=pct:
                    self.status_var.set(f"Copying {n}… {p}%"))

            copy_to_library(src, prog_cb)
            self.root.after(0, lambda n=name:
                self.status_var.set(f"'{n}' added to library!"))

        self.root.after(0, lambda: self.progress.pack_forget())
        self.root.after(0, lambda: self.prog_label.config(text=""))
        self.root.after(0, self._refresh_library)

    # ── Slots ─────────────────────────────────────────────────────────────────
    def _add_slot(self, saved=None, mon_idx=None):
        if mon_idx is None:
            mon_idx = len(self.slots)
        # Don't allow more slots than connected monitors
        if mon_idx >= len(self.monitors):
            self.status_var.set(
                f"Only {len(self.monitors)} screen(s) connected.")
            return
        s = Slot(self.slots_frame, mon_idx,
                 self.monitors, saved or {}, self._remove_slot)
        s.pack(fill="x", pady=5, padx=4)
        self.slots.append(s)

    def _remove_slot(self, s):
        s.pack_forget()
        s.destroy()
        self.slots.remove(s)
        for i, sl in enumerate(self.slots):
            sl.set_index(i)

    # ── Playback ──────────────────────────────────────────────────────────────
    def _start_all(self):
        if not self.vlc:
            messagebox.showerror("VLC Not Found",
                "Please install VLC from https://www.videolan.org")
            return

        valid = [(s.get_video_path(), s.screen_idx())
                 for s in self.slots
                 if s.get_video_path() and s.screen_idx() is not None]
        if not valid:
            messagebox.showwarning("Nothing to play",
                "Please select a video for at least one slot.")
            return

        self._stop_all()
        self._save()

        loop  = self.loop_var.get()
        fs    = self.fs_var.get()
        audio = self.audio_var.get()
        vlc   = self.vlc
        mons  = self.monitors

        def launch():
            for video_path, mon_idx in valid:
                mon = mons[mon_idx]
                args = [vlc]
                if loop:
                    args += ["--loop", "--repeat"]
                if not audio:
                    args.append("--no-audio")
                args += [
                    "--no-video-title-show",
                    "--mouse-hide-timeout=500",
                    "--no-qt-fs-controller",
                    "--video-on-top",
                    "--qt-notification=0",
                    video_path,
                ]
                self.root.after(0, lambda i=mon_idx+1:
                    self.status_var.set(f"Launching screen {i}…"))
                try:
                    p = subprocess.Popen(args)
                    self.procs.append(p)
                except Exception as e:
                    self.root.after(0, lambda e=e:
                        messagebox.showerror("Launch Error", str(e)))
                    continue

                hwnd = wait_for_window(p.pid, timeout=15)
                if not hwnd:
                    self.root.after(0, lambda v=video_path:
                        messagebox.showwarning("Timeout",
                            f"VLC window did not appear for:\n"
                            f"{os.path.basename(v)}"))
                    continue

                time.sleep(1.5)
                place_window(hwnd, mon)
                time.sleep(0.4)

                if fs:
                    WM_KEYDOWN = 0x0100
                    VK_F = 0x46
                    user32.PostMessageW(hwnd, WM_KEYDOWN, VK_F, 0)

                time.sleep(2.0)

            self.root.after(0, self._on_started)

        threading.Thread(target=launch, daemon=True).start()
        self.start_btn.config(state="disabled", text="Starting…")
        self.status_var.set("Launching… please wait.")

    def _on_started(self):
        self.start_btn.config(state="disabled", text="Playing…", bg="#2a2a2a")
        self.stop_btn.config(state="normal")
        self.status_var.set(
            f"{len(self.procs)} video(s) playing. Press Stop All to end.")

    def _stop_all(self):
        for p in self.procs:
            try:
                p.terminate()
            except Exception:
                pass
        self.procs.clear()
        self.start_btn.config(state="normal", text="Start Playing", bg=ACCENT)
        self.stop_btn.config(state="disabled")
        self.status_var.set("Stopped.")

    def _save(self):
        save_settings({
            "loop":       self.loop_var.get(),
            "fullscreen": self.fs_var.get(),
            "audio":      self.audio_var.get(),
            "slots":      [s.serialize() for s in self.slots],
        })

    def _close(self):
        self._stop_all()
        self._save()
        self.root.destroy()


# ── Slot widget ───────────────────────────────────────────────────────────────
class Slot(tk.Frame):
    def __init__(self, parent, mon_idx, monitors, saved, on_remove):
        super().__init__(parent, bg=CARD, padx=14, pady=10,
                         highlightbackground=BORDER, highlightthickness=1)
        self.monitors  = monitors
        self.mon_idx   = mon_idx
        self.on_remove = on_remove

        top = tk.Frame(self, bg=CARD)
        top.pack(fill="x")

        mon = monitors[mon_idx]
        label = (f"Screen {mon_idx+1}  —  "
                 f"{mon['w']}x{mon['h']}"
                 f"{'  [Main Screen]' if mon['primary'] else ''}")
        self.lbl = tk.Label(top, text=label, font=FB, bg=CARD, fg=ACCENT)
        self.lbl.pack(side="left")

        tk.Button(top, text="x", font=FS, bg=CARD, fg=MUTED,
                  relief="flat", cursor="hand2", bd=0,
                  activebackground=CARD, activeforeground=DANGER,
                  command=lambda: on_remove(self)).pack(side="right")

        row = tk.Frame(self, bg=CARD)
        row.pack(fill="x", pady=8)

        tk.Label(row, text="Video:", font=FL, bg=CARD, fg=MUTED
                 ).pack(side="left")

        self.video_var = tk.StringVar()
        self.video_menu = tk.OptionMenu(row, self.video_var, "")
        self.video_menu.config(
            font=FL, bg=CARD2, fg=TEXT,
            activebackground=BORDER, activeforeground=TEXT,
            relief="flat", bd=0, highlightthickness=0,
            padx=10, pady=5, cursor="hand2", width=28)
        self.video_menu["menu"].config(
            bg=CARD2, fg=TEXT, font=FS,
            activebackground=ACCENT, activeforeground="white")
        self.video_menu.pack(side="left", padx=8)

        self.refresh_videos()

        # Restore saved video
        saved_vid = saved.get("video", "")
        if saved_vid:
            self.video_var.set(saved_vid)

    def set_index(self, i):
        self.mon_idx = i
        if i < len(self.monitors):
            mon = self.monitors[i]
            label = (f"Screen {i+1}  —  "
                     f"{mon['w']}x{mon['h']}"
                     f"{'  [Main Screen]' if mon['primary'] else ''}")
            self.lbl.config(text=label)

    def refresh_videos(self):
        files = get_library()
        menu  = self.video_menu["menu"]
        menu.delete(0, tk.END)
        if files:
            for f in files:
                menu.add_command(label=f,
                                 command=lambda v=f: self.video_var.set(v))
            if not self.video_var.get() or \
               self.video_var.get() not in files:
                self.video_var.set(files[0])
        else:
            menu.add_command(label="— add videos first —",
                             command=lambda: None)
            self.video_var.set("— add videos first —")

    def get_video_path(self):
        v = self.video_var.get()
        if not v or v.startswith("—"):
            return None
        path = os.path.join(VIDEOS_DIR, v)
        return path if os.path.exists(path) else None

    def screen_idx(self):
        return self.mon_idx

    def serialize(self):
        return {"video": self.video_var.get(), "screen": self.mon_idx}


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    root.minsize(660, 500)
    App(root)
    root.mainloop()
