"""OWO TIK for PC: settings, folders, version. Shared by every other module (love.py and updater.py import from here)."""
import json, os, shutil, subprocess, sys, threading, time

VERSION = "1.4.1"
APPNAME = "owo-tik-pc"
WIN = sys.platform.startswith("win")


def package():
    """the Microsoft Store copy's package name, None for every other copy"""
    if not WIN or "\\WindowsApps\\" not in os.path.abspath(__file__): return None
    import ctypes
    n = ctypes.c_uint32(256); b = ctypes.create_unicode_buffer(n.value)
    return b.value if ctypes.windll.kernel32.GetCurrentPackageFamilyName(ctypes.byref(n), b) == 0 else None


def _data():
    d = os.path.join(os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), APPNAME)
    pfn = package()
    if not pfn: return d
    # Windows shows a Store app a private %APPDATA%. Its real address, because yt-dlp runs outside the package and can't see that private view
    real = os.path.join(os.environ["LOCALAPPDATA"], "Packages", pfn, "LocalCache", "Roaming", APPNAME)
    try:
        os.makedirs(real, exist_ok=True)
        for f in ("history.tsv", "settings.json"):                 # coming from the setup.exe copy: OWO remembers you
            a, b = os.path.join(d, f), os.path.join(real, f)
            if os.path.isfile(a) and not os.path.exists(b): shutil.copyfile(a, b)
    except OSError as e: print("store folder:", e)
    return real


DATA = _data()
CONF = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000 if WIN else 0          # CREATE_NO_WINDOW: helpers never flash a black box on Windows
KINDS = ("video", "audio", "picture")
_conf_lock = threading.Lock()


def _patient(job):
    """Windows refuses a file that another part of TIK (or an antivirus) has open right now: a moment later it's free"""
    for i in range(80):
        try: return job()
        except PermissionError:
            if not WIN or i == 79: raise
            time.sleep(.025)


def _read():
    try:
        with _patient(lambda: open(CONF, encoding="utf-8")) as f: return json.load(f)
    except (FileNotFoundError, ValueError): return {}


def settings():
    try: return _read()
    except OSError: return {}


def save_setting(k, v):
    """settings.json holds the anonymous sign-in, so only this user can read it. v None = forget the setting"""
    with _conf_lock:
        s = _read()                         # can't be read = stop here, never save over everything else
        if v is None: s.pop(k, None)
        else: s[k] = v
        os.makedirs(DATA, exist_ok=True)
        part = "%s.%d.part" % (CONF, os.getpid())          # the window and the helper each have their own
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(s, f)
        _patient(lambda: os.replace(part, CONF))


def main_exe():
    """the installed program. The Store package also carries it as "OWO TIK helper.exe" (starts with Windows), which must not open itself again"""
    return os.path.join(os.path.dirname(sys.executable), "OWO TIK.exe") if is_helper_exe() else sys.executable


def is_helper_exe(): return os.path.basename(sys.executable).lower() == "owo tik helper.exe"


def _user_dir(xdg, fallback):
    d = None
    if sys.platform.startswith("linux"):
        try: d = subprocess.run(["xdg-user-dir", xdg], capture_output=True, text=True, timeout=3).stdout.strip()
        except Exception: d = None
        if d and os.path.abspath(d) == os.path.expanduser("~"): d = None     # xdg says "home" when the folder isn't set up
    return d or os.path.join(os.path.expanduser("~"), fallback)


def default_folder(kind):
    """Videos › OWO TIK, Music › OWO TIK, Pictures › OWO TIK (the phone's Movies / Music / Pictures)"""
    base = {"audio": ("MUSIC", "Music"), "picture": ("PICTURES", "Pictures")}.get(kind, ("VIDEOS", "Videos"))
    return os.path.join(_user_dir(*base), "OWO TIK")


def folder(kind):
    """where saves of this kind land: the folder picked in About, else the default"""
    kind = kind if kind in KINDS else "video"
    f = settings().get("folder_" + kind)
    return f if f and os.path.isabs(f) else default_folder(kind)


def set_folder(kind, path):
    """path None = back to the default folder"""
    if kind in KINDS: save_setting("folder_" + kind, os.path.abspath(path) if path else None)


def where(kind):
    """the folder in words, for the page: Videos › OWO TIK"""
    f = folder(kind); return os.path.basename(os.path.dirname(f)) + " › " + os.path.basename(f)


def free_port():
    """a free local port for the page server: the main window and the helper each get their own (pywebview's fixed 42001 would clash)"""
    import socket
    with socket.socket() as k: k.bind(("127.0.0.1", 0)); return k.getsockname()[1]


def room(w, h, least=(520, 520)):
    """how a window opens: small laptops are 768 points high and the bottom buttons must show, so it is never bigger than the screen without its
    panels, and on Windows it is put in the middle of that (Windows itself would let it hang below the taskbar)"""
    fits = lambda aw, ah: (max(least[0], int(min(w, aw))), max(least[1], int(min(h, ah))))
    try:
        if sys.platform == "win32":
            import ctypes; from ctypes import wintypes
            u = ctypes.windll.user32; r = wintypes.RECT(); u.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)
            try: k = u.GetDpiForSystem() / 96
            except AttributeError: k = 1                                     # Windows before 10
            aw, ah = (r.right - r.left) / k, (r.bottom - r.top) / k; w, h = fits(aw, ah)
            return {"width": w, "height": h, "x": int(r.left / k + max(0, aw - w) / 2), "y": int(r.top / k + max(0, ah - h) / 2)}
        import gi; gi.require_version("Gdk", "3.0"); from gi.repository import Gdk
        d = Gdk.Display.get_default(); a = (d.get_primary_monitor() or d.get_monitor(0)).get_workarea(); w, h = fits(a.width, a.height - 40)      # 40 = the title bar
    except Exception: pass
    return {"width": w, "height": h}
