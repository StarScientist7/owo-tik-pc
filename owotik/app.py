"""OWO TIK for PC: the window. A web page in a native window (pywebview); the work lives in engine.py and mark.py."""
import os, re, subprocess, sys, threading
import webview
from core import settings, save_setting, folder, set_folder, where, WIN, VERSION, KINDS, free_port, room, is_helper_exe
import clip, cut, engine, peek, mark, love, updater, watch, nudge, helper, spread

HERE = os.path.dirname(os.path.abspath(__file__))


def clipboard():
    """the text on the clipboard (Linux: GTK's own clipboard, read on the window's thread; Windows: the system's)"""
    if WIN:
        import ctypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        u.GetClipboardData.restype = k.GlobalLock.restype = ctypes.c_void_p
        k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
        if not u.OpenClipboard(None): return ""
        try:
            h = u.GetClipboardData(13)                     # CF_UNICODETEXT
            if not h: return ""
            p = k.GlobalLock(h)
            try: return ctypes.c_wchar_p(p).value or ""
            finally: k.GlobalUnlock(h)
        finally: u.CloseClipboard()
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, Gdk, GLib
        got, done = [""], threading.Event()
        def read():
            try: got[0] = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ""
            finally: done.set()
            return False
        GLib.idle_add(read); done.wait(3); return got[0]
    except Exception: return ""


class Api:
    def __init__(self): self._win = None; self._cards = set()              # cards saved while TIK is open: only those may be copied
    # ------------------------------------------------ links, the preview, saving (the phone's MainActivity calls)
    def clip(self):
        t = clipboard()[:2000]; spread.keep_code(t)
        return "" if spread.ours(engine.find_link(t)) else t                    # OWO's own link is no download: a copied invite stays out of the box
    def find_link(self, s): return engine.find_link(s)
    def is_playlist(self, u): return engine.looks_like_playlist(u)
    def quick(self, url): return engine.quick_look(url)
    def probe(self, kind, h, url):
        if kind == "picture":
            p = engine.picture_check(url); host = re.sub(r"^www\.", "", url.split("://", 1)[-1].split("/")[0])
            return dict(p, title=host, key=engine.url_key(url), already=engine.already("picture", engine.url_key(url)))
        r = engine.probe(kind, int(h or engine.BEST), url)
        if "key" in r: r["already"] = engine.already(kind, r["key"])
        return r
    def steps(self): return {"best": engine.BEST, "steps": engine.STEPS}
    def search(self, q): return engine.search(q)
    # ------------------------------------------------ PREVIEW: hear / watch a search result before downloading it (Preview.kt)
    def look(self, kind, url, job, fresh=False):
        r = peek.look("video" if kind == "video" else "audio", url, str(job), bool(fresh))
        if r and "key" in r: r["already"] = engine.already(kind, r["key"])
        return r
    def had(self, kind, url, key="", part=None): return engine.already(kind, (key or engine.url_key(url)) + (cut.Part(*part).key if part else ""))
    def awake(self, on): stay_up(bool(on))
    def look_close(self, job, base=""):
        engine.stop_ask(str(job))
        if base: peek.close(base)
    def playlist(self, url):
        pl = engine.playlist(url)
        if pl:
            for it in pl["items"]: it["had"] = bool(engine.already("video", it["key"]) or engine.already("audio", it["key"]))
        return pl
    def save(self, kind, url, h=0, title="", key="", group="", thumb="", part=None):
        """part = [start s, end s, does it run to the very end] when they want just a piece"""
        return engine.save(kind, url, int(h or engine.BEST), title, key, group, thumb, part=cut.Part(*part) if part else None)
    def save_many(self, kind, items, group):
        for it in items: engine.save(kind, it["url"], engine.BEST if kind == "video" else 0, it.get("title", ""), it.get("key", ""), group)
        return True
    def enqueue(self, kind, url, group=""): engine.enqueue(kind, url, group); return len(engine.queue())
    def enqueue_many(self, kind, items, group):
        for it in items: engine.enqueue(kind, it["url"], group)
        return len(engine.queue())
    def job(self): return engine.job()
    def cancel(self): engine.cancel()
    def net(self): return updater.net()
    def shelf(self): return engine.shelf()
    def shelf_pic(self, path, kind): return engine.thumb_data(path, kind) if path and os.path.isfile(path) and engine.known_path(path) else None
    def set_shelf_az(self, on): save_setting("shelf_az", bool(on))
    def stack(self, group): return engine.stack(group)
    def lab(self): return engine.lab()
    def where(self): return {k: where(k) for k in KINDS}
    def open_file(self, path):
        if path and os.path.isfile(path) and engine.known_path(path): self._open(path); return True
        return False
    def show_file(self, path):
        if not (path and os.path.isfile(path) and engine.known_path(path)): return
        self._reveal(path)
    def _reveal(self, path):
        if WIN: subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])     # opens the folder with the file picked
        else: self._open(os.path.dirname(path))
    def share(self, path):
        """Share on a save: the file itself goes on the clipboard, ready for Ctrl+V in a chat"""
        return bool(path and os.path.isfile(path) and engine.known_path(path) and spread.copy_file(path))
    def share_card(self, path): return bool(path in self._cards and os.path.isfile(path) and spread.copy_file(path, sending=False))
    # a clip for Status: the page draws OWO, clip.py does the rest
    def clip_ok(self, path, kind): return bool(path and os.path.isfile(path) and engine.known_path(path) and clip.can(path, kind))
    def clip_start(self, path, kind): return clip.start(path, kind) if path and os.path.isfile(path) and engine.known_path(path) else None
    def clip_put(self, id, name, pic): return clip.put(id, name, pic)
    def clip_film(self, id): return clip.film(id)
    def clip_pct(self, id): return clip.pct(id)
    def clip_stop(self, id): clip.stop(id)
    def clip_keep(self, id):
        p = clip.keep(id)
        if p: self._cards.add(p); engine.happy(strong=True)
        return p
    def words(self): return {"link": spread.link(), "caption": spread.caption()}
    def ask_too(self): return spread.ask_too_due()
    def asked_too(self): spread.asked_too()
    def said_too(self, yes): spread.said_too(bool(yes))
    def friend_code(self): return spread.friend_code()
    def open_folder(self, kind):
        d = folder(kind); os.makedirs(d, exist_ok=True); self._open(d)
    # ------------------------------------------------ looks + folders
    def prefs(self):
        if not getattr(self, "_seen", False): self._seen = True; print("page ready", flush=True)   # the Windows check looks for this line
        s = settings()
        return {"theme": s.get("theme", "system"), "sound": s.get("sound", True), "shelf_az": bool(s.get("shelf_az")),
                "folders": {k: {"path": folder(k), "where": where(k), "custom": bool(s.get("folder_" + k))} for k in KINDS}}
    def set_theme(self, t): save_setting("theme", t if t in ("system", "light", "dark") else "system")
    def set_sound(self, on): save_setting("sound", bool(on))
    def pick_folder(self, kind):
        if kind not in KINDS: return None
        r = self._win.create_file_dialog(webview.FOLDER_DIALOG, directory=folder(kind) if os.path.isdir(folder(kind)) else os.path.expanduser("~"))
        p = r[0] if isinstance(r, (list, tuple)) and r else r if isinstance(r, str) else None
        if p and os.path.isdir(p):
            set_folder(kind, p); return self.prefs()
        return None
    def reset_folder(self, kind): set_folder(kind, None); return self.prefs()
    # ------------------------------------------------ the tour: welcome once, spotlight tour, "did you know?" tips (this computer only)
    def tour(self): return settings().get("tour") or {}
    def tour_set(self, k, v):
        t = dict(settings().get("tour") or {}); t[str(k)[:40]] = v; save_setting("tour", t)
    # ------------------------------------------------ OWO's mark (switch unlocks at the Silver Pin)
    def mark(self): return {"on": mark.on(), "unlocked": mark.unlocked(), "friends": love.friends(), "need": mark.FRIENDS_TO_UNLOCK}
    def set_mark(self, on): mark.set_on(bool(on)); return self.mark()
    # ------------------------------------------------ the usual OWO kit (counts, invites, letters, updates)
    def version(self): return VERSION
    def crash_js(self, error, where_, stack): love.crash(f"JS {error}", where_, stack)
    def crashed(self): return love.crashed_last_time()
    def beat(self): love.beat()
    def invite(self, free=True): love.refresh_invites(); return dict(love.invite_state(), new=love.new_keepsake() if free else 0)      # free = no other box is open
    def redeem(self, code):
        r = love.redeem(code); love.refresh_invites(force=True); return r
    def sharing(self): return love.sharing()
    def set_sharing(self, on): love.set_sharing(on)
    def share_nudge(self): return love.share_nudge()
    def letter(self, m, reach=""): return love.letter(m, reach)
    def replies(self): return love.replies()
    def reply_read(self, rid): love.reply_read(rid)
    def update(self): return updater.view()
    def update_check(self): updater.check(force=True)
    def update_later(self): updater.later()
    def update_install(self): updater.install(lambda: self._win.destroy())
    # ------------------------------------------------ ADD A SITE + OPEN IN TIK (Sites.kt, WatchActivity.kt)
    def sites(self): return engine.sites()
    def site_added(self, url): return engine.site_added(url)
    def add_site(self, s):
        h = engine.add_site(s)
        if h: love.want_site(h)
        return h
    def remove_site(self, h): engine.remove_site(h); return engine.sites()
    def host(self, url): return engine.host(url)
    def open_watch(self, url, kind):
        def done(page, k):
            import json
            self._win.evaluate_js(f"tikWatched({json.dumps(page)}, {json.dumps(k)})")
        watch.Watch(url, kind if kind in ("video", "audio") else "video", done)
    # ------------------------------------------------ the love card, cheers, brag cards, tip jar, what's new
    def love_count(self): return love.count()
    def new_friends(self): n = love.new_friends(); return {"new": n, "brought": love.brought()}
    def ask_invite(self): return love.should_ask_invite()
    def asked_invite(self): love.asked_invite()
    def brag_due(self): return 0 if spread.quiet() else engine.brag_due()
    def brag_shown(self): spread.shown()
    def brag_answered(self, m): engine.brag_answered(m)
    def brag_kinds(self): return engine.brag_kinds()
    def data_due(self): return 0 if spread.quiet() else engine.data_due()
    def data_answered(self, gb): engine.data_answered(gb)
    def data_costly(self): return love.data_costly()
    def year(self): return dict(engine.year(), least=engine.YEAR_MIN)
    def year_due(self): return None if spread.quiet() else engine.year_due()
    def year_answered(self, y): engine.year_answered(y)
    def save_card(self, data_url, name):
        """a brag/keepsake card (PNG from the page) into the Pictures folder; returns its path"""
        import base64
        name = re.sub(r"[^A-Za-z0-9 _-]", "", str(name))[:60] or "OWO-TIK-card"
        d = folder("picture"); os.makedirs(d, exist_ok=True)
        path = os.path.join(d, name + ".png")
        with open(path, "wb") as f: f.write(base64.b64decode(str(data_url).split(",", 1)[-1]))
        engine.happy(strong=True); self._cards.add(path)
        return path
    def show_card(self, path):
        if os.path.dirname(path) == folder("picture"): self._reveal(path)
    # ------------------------------------------------ the bubble + the daily hello (helper.py, nudge.py)
    def helpers(self): return {"bubble": helper.bubble_on(), "hello": nudge.on(), "size": helper.size()}
    def set_bubble_size(self, z): helper.set_size(z); return self.helpers()
    def set_bubble(self, on): helper.set_bubble(bool(on)); return self.helpers()
    def set_hello(self, on): nudge.set_on(bool(on)); helper.ensure(); return self.helpers()
    def tip_due(self): return not spread.quiet() and engine.tip_due()
    def tip_answered(self, tipped): spread.shown(); engine.tip_answered(bool(tipped))
    def whats_new(self): return engine.whats_new(VERSION)
    def open_link(self, url):
        url = str(url).strip()
        if url.startswith(("https://", "http://")) and " " not in url: self._open(url)
    def _open(self, p):
        if WIN: os.startfile(p)
        elif sys.platform == "darwin": subprocess.Popen(["open", p])
        else: subprocess.Popen(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_up = [None]
def stay_up(on):
    """a video preview is playing: the screen doesn't go dark or lock in the middle of it. It ends with the video, or with TIK"""
    try:
        if WIN: return                                                  # Windows' browser engine sees to it by itself
        from gi.repository import Gio, GLib
        if on and not _up[0]:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            for name, path, face, args in (("org.gnome.SessionManager", "/org/gnome/SessionManager", "org.gnome.SessionManager", GLib.Variant("(susu)", ("owo-tik-pc", 0, "Video preview", 8))),
                                           ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver", GLib.Variant("(ss)", ("OWO TIK", "Video preview")))):
                try:
                    c = bus.call_sync(name, path, face, "Inhibit", args, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()[0]
                    _up[0] = (bus, name, path, face, "Uninhibit" if "gnome" in name else "UnInhibit", c); break
                except GLib.Error: pass
        elif not on and _up[0]:
            bus, name, path, face, undo, c = _up[0]; _up[0] = None
            bus.call_sync(name, path, face, undo, GLib.Variant("(u)", (c,)), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None)
    except Exception as e: print("stay up:", repr(e))


def may_sound():
    """Linux: the browser engine only lets a page start sound within a second or so of a click. A preview is fetched first, so the click was
    too old by then: the engine said no and the song stood still. TIK's own page may start sound whenever; other sites keep the usual rule"""
    from webview.platforms import gtk
    W, usual = gtk.webkit, gtk.BrowserView.on_navigation
    if not hasattr(W.PolicyDecision, "use_with_policies"): return           # an old engine: the page says Play and waits for a click
    def nav(self, view, decision, kind):
        if isinstance(decision, W.NavigationPolicyDecision):
            act = decision.get_navigation_action()
            if act.get_frame_name() != "_blank" and (act.get_request().get_uri() or "").startswith("http://127.0.0.1:"):
                decision.use_with_policies(W.WebsitePolicies(autoplay=W.AutoplayPolicy.ALLOW)); return True
        return usual(self, view, decision, kind)
    gtk.BrowserView.on_navigation = nav


def main():
    if getattr(sys, "frozen", False):   # the Windows build has no console: keep what it says in a small log
        try:
            from core import DATA
            os.makedirs(DATA, exist_ok=True)
            sys.stdout = sys.stderr = open(os.path.join(DATA, "log.txt"), "w", encoding="utf-8", buffering=1)
            import faulthandler; faulthandler.enable(sys.stderr)
        except OSError: pass
    love.install_crash_catcher()
    if "--helper" in sys.argv or is_helper_exe(): return helper.run()                     # the quiet background helper: bubble + daily hello
    api = Api()
    if sys.platform.startswith("linux"):
        try:                                                     # the taskbar/dock matches the window to owo-tik-pc.desktop (TIK's icon, not a blank one)
            from gi.repository import GLib; GLib.set_prgname("owo-tik-pc"); GLib.set_application_name("OWO TIK")
            may_sound()
        except Exception: pass
    win = webview.create_window("OWO TIK", os.path.join(HERE, "ui", "index.html"), js_api=api, min_size=(760, 600), **room(1180, 800, (760, 600)))
    api._win = win
    love.opened(); nudge.opened(); helper.ensure()
    updater.tidy(); updater.check()
    threading.Thread(target=engine.refresh, daemon=True).start()           # fetch / freshen the downloader in the background
    def every_hour():
        import time
        n = 0
        while True:
            time.sleep(60); n += 1
            try: engine.queue_tick()                                   # waiting saves go when the computer is on free Wi-Fi
            except Exception as e: print("queue:", e)
            if n % 60 == 0: updater.check(); engine.refresh()
    threading.Thread(target=every_hour, daemon=True).start()
    icon = os.path.join(HERE, "ui", "icon.ico" if WIN else "icon.png")
    from core import DATA
    engine.SNIFF = watch.sniff                                          # ADD A SITE: the hidden-window sniffer
    # not private: OPEN IN TIK keeps a site's sign-in (in TIK's own browser storage, on this computer only)
    webview.start(private_mode=False, http_port=free_port(), storage_path=os.path.join(DATA, "web"), icon=icon if os.path.exists(icon) else None)
    clip.close()


if __name__ == "__main__":
    main()
