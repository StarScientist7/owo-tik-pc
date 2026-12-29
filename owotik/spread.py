"""How TIK gets around (the phone's Spread.kt): links carry this computer's invite code, and Share puts the file itself on the clipboard,
so it goes into any chat with Ctrl+V. Nothing is ever sent by itself."""
import os, re, subprocess, sys, time
if __name__ != "__main__": from core import settings, save_setting, WIN          # the little clipboard holder below runs alone

HOME = "https://starscientist7.github.io/owo/"
SONG_NOTE = "Saved with OWO TIK, free at starscientist7.github.io/owo"          # kept inside every song, where music apps show its details
IN_LINK = re.compile(r"starscientist7\.github\.io/owo/?\?i=([2-9A-HJ-NP-Z]{5})(?![0-9A-Za-z])")
HOUR, DAY = 3600, 86400


def link():
    c = settings().get("love_code"); return HOME + (f"?i={c}" if c else "") + "#tik"
def caption(): return f"Saved with OWO TIK 🎧 Free, no ads: {link()}"
def ours(u): return "starscientist7.github.io/owo" in (u or "").lower()          # OWO's own page is never something to download


# ------------------------------------------------------------ a friend's code, out of the link they sent
def keep_code(text):
    """an invite link waits on the clipboard: its code is kept for the question on the second start"""
    m = IN_LINK.search(text or ""); s = settings()
    if m and m.group(1) != s.get("love_code") and not s.get("love_invited") and s.get("friend_code") != m.group(1): save_setting("friend_code", m.group(1))
def friend_code():
    s = settings(); c = s.get("friend_code"); return c if c and c != s.get("love_code") else None


# ------------------------------------------------------------ questions and cards: at most one a day, whichever comes first
def quiet(): return 0 <= time.time() - settings().get("spread_last", 0) < DAY
def shown(): save_setting("spread_last", time.time())

_sent = [0.0]                                                                   # a file was just copied for a chat
def ask_too_due():
    """back from sending a file: offer to send TIK along, every 10 days at most, and never again after two "no"s in a row"""
    at, _sent[0] = _sent[0], 0.0; s = settings()
    if not 0 <= time.time() - at < 600: return False
    return not quiet() and int(s.get("too_no", 0)) < 2 and not 0 <= time.time() - s.get("too_at", 0) < 10 * DAY
def asked_too(): save_setting("too_at", time.time()); shown()
def said_too(yes): save_setting("too_no", 0 if yes else int(settings().get("too_no", 0)) + 1)


# ------------------------------------------------------------ the file itself on the clipboard, like Copy in a file manager
def copy_file(path, sending=True):
    """sending = a save for a friend (then TIK may offer itself too); a card already carries the invite"""
    path = os.path.abspath(path)
    try: ok = _copy_win(path) if WIN else _copy_linux(path)
    except Exception as e: print("copy file:", repr(e)); ok = False
    if ok and sending: _sent[0] = time.time()
    return ok


def _copy_win(path):
    import ctypes, struct
    from ctypes import wintypes as w
    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True); P = ctypes.c_void_p
    k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [w.UINT, ctypes.c_size_t], P
    for f in (k.GlobalLock, k.GlobalFree): f.argtypes, f.restype = [P], P
    k.GlobalUnlock.argtypes = [P]; u.OpenClipboard.argtypes = [P]; u.SetClipboardData.argtypes, u.SetClipboardData.restype = [w.UINT, P], P
    u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [P] * 4; u.CreateWindowExW.restype = P; u.DestroyWindow.argtypes = [P]
    data = struct.pack("<IiiII", 20, 0, 0, 0, 1) + (path + "\0\0").encode("utf-16-le")              # DROPFILES: the list starts at byte 20, in Unicode
    me = u.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, P(-3), None, None, None)              # the clipboard wants an owner: a window nobody sees
    try:
        for i in range(20):                                                                        # another program may be holding it for a moment
            if u.OpenClipboard(me): break
            time.sleep(.05)
        else: return False
        try:
            u.EmptyClipboard(); h = k.GlobalAlloc(2, len(data)); p = k.GlobalLock(h) if h else None
            if not p: return False
            ctypes.memmove(p, data, len(data)); k.GlobalUnlock(h)
            if u.SetClipboardData(15, h): return True                                              # CF_HDROP; it belongs to Windows now
            k.GlobalFree(h); return False
        finally: u.CloseClipboard()
    finally: u.DestroyWindow(me)


def _copy_linux(path):
    """a small helper holds the file until something else is copied, so it can still be pasted after TIK is closed"""
    p = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--hold", path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    import select
    ok = bool(select.select([p.stdout], [], [], 6)[0]) and p.stdout.readline().strip() == b"ready"
    if not ok: p.kill()
    p.stdout.close()
    import threading; threading.Thread(target=p.wait, daemon=True).start()                          # no zombie left when it goes
    return ok


def _hold(path):
    import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
    from gi.repository import Gtk, Gdk, GLib
    uri = GLib.filename_to_uri(path, None); w = Gtk.Invisible(); w.realize(); C = Gdk.SELECTION_CLIPBOARD
    w.connect("selection-get", lambda w, d, info, t: d.set(d.get_target(), 8, (uri + "\r\n" if info == 1 else "copy\n" + uri).encode()))
    w.connect("selection-clear-event", lambda *a: Gtk.main_quit())
    if not Gtk.selection_owner_set(w, C, Gdk.CURRENT_TIME): return
    for i, t in ((1, "text/uri-list"), (2, "x-special/gnome-copied-files")): Gtk.selection_add_target(w, C, Gdk.Atom.intern(t, False), i)
    w.get_display().sync(); os.write(1, b"ready\n"); os.close(1); Gtk.main()


if __name__ == "__main__" and sys.argv[1:2] == ["--hold"]:
    _hold(sys.argv[2])
