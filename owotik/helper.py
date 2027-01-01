"""TIK's little helper: one quiet background process that starts with the computer (only while it has a job).
Jobs: the BUBBLE (the phone's floating ball: a small record on top of every window; copy a link, click it,
pick Video / Audio / Picture) and the DAILY HELLO (nudge.py). Both off = no helper, no autostart entry."""
import json, os, re, subprocess, sys, threading, time
import webview
from core import settings, save_setting, DATA, WIN, NOWIN, where, free_port, main_exe
import engine, love, nudge, spread, watch

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(DATA, "helper.lock")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "autostart", "owo-tik-pc-helper.desktop")


def bubble_on(): return settings().get("bubble", False) is True
def set_bubble(v): save_setting("bubble", bool(v)); ensure()
def wanted(): return bubble_on() or nudge.on()


def _cmd():
    if getattr(sys, "frozen", False): return [main_exe(), "--helper"]
    if HERE.startswith("/usr/share/"): return ["owo-tik-pc", "--helper"]
    return [sys.executable, os.path.join(HERE, "app.py"), "--helper"]


def _autostart(on):
    """start with the computer while there is a job; nothing left behind when there isn't"""
    if os.environ.get("OWO_NO_AUTOSTART") == "1": return
    if love._installed() == "store": return                        # the Store package starts "OWO TIK helper.exe" itself (AppxManifest.xml); it leaves at once when there is no job
    try:
        if WIN:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if on: winreg.SetValueEx(k, "OWO TIK helper", 0, winreg.REG_SZ, subprocess.list2cmdline(_cmd()))
                else:
                    try: winreg.DeleteValue(k, "OWO TIK helper")
                    except OSError: pass
            return
        if on:
            os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
            c = _cmd()
            with open(AUTOSTART, "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=OWO TIK helper\nComment=OWO TIK's floating record and daily hello\n"
                        f"Exec={' '.join(c)}\n" + (f"TryExec={c[0]}\n" if c[0] == "owo-tik-pc" else "") +
                        "Icon=owo-tik-pc\nTerminal=false\nNoDisplay=true\nX-GNOME-Autostart-enabled=true\n")
        elif os.path.exists(AUTOSTART): os.remove(AUTOSTART)
    except Exception as e: print("autostart:", e, flush=True)


def _running():
    """is a helper holding the lock?"""
    try:
        fd = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if WIN:
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1); msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(fd, fcntl.LOCK_UN)
            return False
        except OSError: return True
        finally: os.close(fd)
    except OSError: return False


def ensure():
    """called by the main window: autostart entry in step with the switches, and the helper running if it has a job"""
    _autostart(wanted())
    if wanted() and not _running() and os.environ.get("OWO_NO_HELPER") != "1":
        subprocess.Popen(_cmd(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         start_new_session=not WIN, creationflags=NOWIN, close_fds=True)


# ------------------------------------------------------------ the bubble window
SIZES = {"small": 0.75, "medium": 1.0, "large": 1.35}      # the record: 60, 80 or 108 px across
def size(): z = settings().get("bubble_size"); return z if z in SIZES else "medium"
def set_size(z):
    if z in SIZES: save_setting("bubble_size", z)
def dims():
    """(small window, window with the menu) for the chosen size"""
    r = round(80 * SIZES[size()]) + 12; return (r, r), (r + 420, r)

class BubbleApi:
    def __init__(self): self._win = None; self.url = ""; self.home = None
    def look(self):
        """the page is up"""
        if WIN: self._win.resize(*dims()[0])                          # Windows opens a small window wider and lower than asked, and the record was cut off. Not any earlier: it upsets the start
        return {"zoom": SIZES[size()], "cut": WIN}
    def shape(self, parts):
        """Windows can't show a see-through window here: it is cut to the record and its buttons instead. parts = [x, y, width, height, corner] in screen dots"""
        if not WIN: return
        try:
            import ctypes
            g, u, P = ctypes.windll.gdi32, ctypes.windll.user32, ctypes.c_void_p
            g.CreateRoundRectRgn.restype = P; g.CombineRgn.argtypes = [P, P, P, ctypes.c_int]; g.DeleteObject.argtypes = [P]; u.SetWindowRgn.argtypes = [P, P, ctypes.c_int]
            whole = None
            for x, y, w, h, r in parts:
                one = g.CreateRoundRectRgn(round(x), round(y), round(x + w) + 1, round(y + h) + 1, round(2 * r), round(2 * r))
                if whole is None: whole = one
                else: g.CombineRgn(whole, whole, one, 2); g.DeleteObject(one)
            if whole is not None: u.SetWindowRgn(self._win.native.Handle.ToInt64(), whole, 1)          # Windows owns the shape from here
        except Exception as e: print("bubble shape:", repr(e), flush=True)
    def tap(self):
        """the record was clicked: a copied link opens the menu"""
        from app import clipboard
        u = engine.find_link(clipboard()[:2000] or "")
        if spread.ours(u): u = None
        self._fit(*dims()[1])                                         # room for the menu, or for OWO's "copy one first"
        if not u: return None
        self.url = u; return u
    def move_to(self, x, y): self.home = None; self._win.move(int(x), int(y))
    def _fit(self, w, h):
        """the menu got bigger: all of it stays on the screen, so near an edge the record steps aside and goes back afterwards"""
        try:
            x, y = self._win.x, self._win.y
            if self.home is None: self.home = (x, y)
            x0, y0 = self.home; s = next((s for s in webview.screens if s.x <= x0 < s.x + s.width and s.y <= y0 < s.y + s.height), None)
            nx, ny = (max(s.x, min(x0, s.x + s.width - w)), max(s.y, min(y0, s.y + s.height - h - 8))) if s else (x0, y0)
            self._win.resize(w, h)
            if (nx, ny) != (x, y): self._win.move(nx, ny)
        except Exception as e: print("bubble menu:", repr(e), flush=True); self._win.resize(w, h)
    def grow(self, more): w, h = dims()[1]; self._fit(w, h + (int(more) if more else 0))
    def close_menu(self):
        self._win.resize(*dims()[0])
        if self.home and self.home != (self._win.x, self._win.y): self._win.move(*self.home)
        self.home = None
    def grab(self, kind, h=0):
        """the ball skips the preview (like the phone's): straight to the save, at the best quality or the one picked from its list"""
        self.close_menu()
        if not self.url: return
        engine.save(kind, self.url, int(h) or engine.BEST if kind == "video" else 0)
        threading.Thread(target=self._watch, daemon=True).start()
    def job(self): return engine.job()
    def hide(self):
        """right-click on the record: it goes away and STAYS away until switched on again in About"""
        _stay_off()
    def moved(self):
        try: save_setting("bubble_xy", [self._win.x, self._win.y])
        except Exception: pass
    def _watch(self):
        seq = engine.job()["seq"]; time.sleep(1)
        while True:
            j = engine.job()
            if j["seq"] != seq and j["state"] in ("done", "fail", "idle"): break
            time.sleep(1)
        if j["state"] == "done":
            path = j["file"]
            nudge.notify("Saved ✓  " + (j["title"] or "")[:80], f"In {j['where'] or where(j['kind'])}", ("Show it", lambda: _show(path)))
        elif j["state"] == "fail":
            nudge.notify("That link didn't work 😕", (j["msg"] or "")[:200] + " Open TIK to tell STAR about it.", ("Open TIK", nudge.open_tik))


def _show(path):
    if WIN: subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else: subprocess.Popen(["xdg-open", os.path.dirname(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _stay_off():
    """the user sent the record away (right-click or closed its window): remember it, so it never comes back by itself"""
    if not bubble_on(): return
    save_setting("bubble", False)
    nudge.notify("Bubble hidden 👋", "It stays off. Want it back? OWO TIK → About → BUBBLE.", ("Open TIK", nudge.open_tik))


def _respawn():
    """the jobs changed shape (bubble on/off): a fresh helper takes over in the right mode"""
    time.sleep(0.5)
    if wanted(): subprocess.Popen(_cmd(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                  start_new_session=not WIN, creationflags=NOWIN, close_fds=True)


def run():
    """the helper process: holds the lock, keeps the bubble and the daily hello going while either is wanted.
    Hello only = a plain loop (no browser engine in memory); bubble on = the record window too."""
    os.makedirs(DATA, exist_ok=True)
    lf = open(LOCK, "a+")
    try:
        if WIN:
            import msvcrt; lf.seek(0); msvcrt.locking(lf.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl; fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return                                         # one helper is enough
    if not wanted(): _autostart(False); return
    print("helper up:", "bubble" if bubble_on() else "hello only", flush=True)
    threading.Thread(target=nudge.loop, daemon=True).start()
    if not bubble_on():
        while True:
            time.sleep(3)
            if bubble_on(): lf.close(); return _respawn()          # the record was switched on: come back with a window
            if not wanted(): return
    engine.SNIFF = watch.sniff
    api = BubbleApi()
    xy = settings().get("bubble_xy") or [None, None]
    win = webview.create_window("OWO TIK bubble", os.path.join(HERE, "ui", "bubble.html"), js_api=api, width=dims()[0][0], height=dims()[0][1],
                                x=xy[0], y=xy[1], frameless=True, easy_drag=False, on_top=True, transparent=True, resizable=True, focus=False, min_size=(60, 60))
    api._win = win
    def keep():
        z = size()
        while bubble_on():
            time.sleep(1)
            if size() != z:                                        # a new size picked in About: change it live
                z = size()
                try: win.resize(*dims()[0]); win.evaluate_js(f"setZoom({SIZES[z]})")
                except Exception as e: print("bubble size:", repr(e), flush=True)
        win.destroy()                                              # the record was switched off
    if sys.platform.startswith("linux"):
        try:
            from gi.repository import GLib; GLib.set_prgname("owo-tik-pc-helper")
        except Exception: pass
    webview.start(keep, private_mode=False, http_port=free_port(), storage_path=os.path.join(DATA, "web"))
    time.sleep(3)                                                  # a shutdown/log-out kills us before this: that's not the user
    _stay_off()                                                    # window closed while still "on" = the user closed it: stay off
    lf.close(); _respawn()
    os._exit(0)                                                    # leftover browser-engine threads kept old helpers alive: leave for real                                         # hello still on: carry on without the window
