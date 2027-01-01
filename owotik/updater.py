"""OWO updater v2, PC edition (the same rules as every OWO phone app):
- the newest tag comes from github.com/<owner>/<repo>/releases/latest (a redirect: no API, so no 60-an-hour limit);
  release notes from the API are a nice extra (a failure just means no notes)
- the installer has a fixed name in every release: owo-tik-pc.deb (Linux), owo-tik-pc-setup.exe (Windows)
- checked on every open, at most every 6 h; on an unmetered connection it is downloaded quietly first, so
  "Install now" takes seconds; on a hotspot (metered) it downloads only when asked
- "Later" hides the big box for 24 h; a small "ready" strip stays on the main screen
Environment for tests: OWO_UPDATE_BASE (instead of https://github.com/StarScientist7/owo-tik-pc), OWO_UPDATE_KIND=deb
"""
import json, os, platform, re, shutil, subprocess, sys, threading, time, urllib.request
from core import settings, save_setting, VERSION
import love

OWNER, REPO = "StarScientist7", "owo-tik-pc"
BASE = os.environ.get("OWO_UPDATE_BASE", f"https://github.com/{OWNER}/{REPO}").rstrip("/") + "/releases"
EVERY, SNOOZE = 6 * 3600, 24 * 3600
ASSET = {"deb": "owo-tik-pc.deb", "windows": "owo-tik-pc-setup.exe"}
state = {"release": None, "status": "", "busy": False}   # release = {version, notes, url, size}


def kind():
    k = os.environ.get("OWO_UPDATE_KIND") or love._installed()
    return k if k in ASSET else ""          # a copy run from source never updates itself


def newer(a, b):
    n = lambda v: [int(x) for x in re.findall(r"\d+", v)] or [0]
    a, b = n(a), n(b); L = max(len(a), len(b))
    return a + [0] * (L - len(a)) > b + [0] * (L - len(b))


_met = [0.0, True]
def metered():
    if time.time() - _met[0] < 60: return _met[1]
    _met[0], _met[1] = time.time(), _metered()
    return _met[1]


_way = [None]
def _route():
    """the way out to the internet right now ("" = none). Cheap to read, so the label can follow the network as it changes"""
    if platform.system() == "Linux":
        try:
            with open("/proc/net/route") as f: out = [l.split()[0] + l.split()[2] for l in f if l.split()[1:2] == ["00000000"]]
            if not out:
                with open("/proc/net/ipv6_route") as f: out = [l.split()[-1] for l in f if l.startswith("0" * 32 + " 00") and l.split()[-1] != "lo"]
            return " ".join(out)
        except OSError: return "?"
    if platform.system() == "Windows":
        try:
            import ctypes
            return "?" if ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(ctypes.c_ulong()), 0) else ""
        except Exception: pass
    return "?"


def net():
    """for the label at the top; another network = look again at once whether it costs data"""
    way = _route()
    if way != _way[0]: _way[0] = way; _met[0] = 0
    return {"metered": metered(), "offline": not way}


def _metered():
    """True on a phone hotspot or anything the computer calls metered (then: download only when asked)"""
    if platform.system() == "Linux" and shutil.which("nmcli"):
        try:
            out = subprocess.run(["nmcli", "-t", "-f", "DEVICE,STATE", "dev"], capture_output=True, text=True, timeout=4).stdout
            for line in out.splitlines():
                dev, _, st = line.partition(":")
                if st == "connected":
                    m = subprocess.run(["nmcli", "-g", "GENERAL.METERED", "dev", "show", dev], capture_output=True, text=True, timeout=4).stdout
                    return m.strip().startswith("yes")
        except Exception: pass
        return True
    return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None


def _head(url, follow=True):
    r = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "OWO-app"})
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
    try: return opener.open(r, timeout=8)
    except urllib.error.HTTPError as e: return e


def _find():
    k = kind()
    if not k: return None
    loc = _head(f"{BASE}/latest", follow=False).headers.get("Location") or ""
    tag = loc.rsplit("/tag/", 1)[-1] if "/tag/" in loc else ""
    if not tag or not newer(tag, VERSION): return None
    url = f"{BASE}/download/{tag}/{ASSET[k]}"
    a = _head(url)
    if getattr(a, "status", getattr(a, "code", 0)) != 200: return None
    return {"version": tag.lstrip("vV"), "notes": _notes(tag), "url": url, "size": int(a.headers.get("Content-Length") or 0)}


def _notes(tag):
    try:
        api = BASE.replace("https://github.com/", "https://api.github.com/repos/")
        with urllib.request.urlopen(urllib.request.Request(f"{api}/tags/{tag}", headers={"User-Agent": "OWO-app", "Accept": "application/vnd.github+json"}), timeout=5) as r:
            body = json.load(r).get("body") or ""
        paras = body.replace("\r", "").split("\n\n")
        return "\n\n".join(p for p in paras if not ("below" in p.lower() and ("download" in p.lower() or "pick" in p.lower()))).strip()[:1500]
    except Exception: return ""


def _dir():
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    d = os.path.join(base, "owo-tik-pc", "update"); os.makedirs(d, exist_ok=True); return d


def _file(r): return os.path.join(_dir(), f"{r['version']}{os.path.splitext(ASSET[kind()])[1]}")
def ready(r): f = _file(r); return os.path.exists(f) and (r["size"] <= 0 or os.path.getsize(f) == r["size"])


def _fetch(r, progress=None):
    f = _file(r); part = f + ".part"
    with urllib.request.urlopen(urllib.request.Request(r["url"], headers={"User-Agent": "OWO-app"}), timeout=20) as src, open(part, "wb") as out:
        got = 0
        while True:
            b = src.read(256 * 1024)
            if not b: break
            out.write(b); got += len(b)
            if progress and r["size"]: progress(f"Downloading… {got * 100 // r['size']}%")
    if r["size"] and os.path.getsize(part) != r["size"]: os.remove(part); raise IOError("short download")
    os.replace(part, f)


def tidy():
    """installed: old installers go"""
    try:
        for n in os.listdir(_dir()):
            if not newer(os.path.splitext(n)[0].replace(".part", ""), VERSION): os.remove(os.path.join(_dir(), n))
    except OSError: pass


def check(force=False):
    """in the background: find a newer release, and pre-download it when the connection is free"""
    if not force and time.time() - settings().get("upd_last", 0) < EVERY and state["release"] is None:
        r = settings().get("upd_release")
        if r and newer(r["version"], VERSION): state["release"] = r
        return
    def go():
        try:
            r = _find(); save_setting("upd_last", time.time()); save_setting("upd_release", r)
            state["release"] = r
            if r and not ready(r) and not metered(): _fetch(r)
        except Exception: pass
    threading.Thread(target=go, daemon=True).start()


def view():
    """what the page shows: the release, whether it's downloaded, and whether the big box should open"""
    r = state["release"]
    if not r or not newer(r["version"], VERSION): return {"release": None, "kind": kind(), "store": love._installed() == "store"}
    s = settings()
    snoozed = s.get("upd_later") == r["version"] and time.time() - s.get("upd_laterAt", 0) < SNOOZE
    return {"release": r, "ready": ready(r), "box": not snoozed, "status": state["status"], "busy": state["busy"], "metered": metered(), "kind": kind()}


def later():
    r = state["release"]
    if r: save_setting("upd_later", r["version"]); save_setting("upd_laterAt", time.time())


def install(quit_app):
    """download if needed, then install: Linux asks for the password (pkexec) and OWO TIK opens again by itself"""
    r = state["release"]
    if not r or state["busy"]: return
    state["busy"] = True
    def say(t): state["status"] = t
    def go():
        try:
            if not ready(r): say("Downloading…"); _fetch(r, say)
            f = _file(r); say("Installing… (your computer may ask for your password)")
            if kind() == "deb":
                ok = subprocess.run(["pkexec", "apt-get", "install", "-y", "--allow-downgrades", f], capture_output=True, timeout=600).returncode == 0
                if not ok: return say("The install was cancelled. Try again any time.")
                subprocess.Popen(["sh", "-c", "sleep 2; exec owo-tik-pc"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen([f, "/SILENT"], start_new_session=True)
            say("Done! Opening the new OWO TIK…"); time.sleep(0.6); quit_app()
        except Exception:
            say("The download didn't finish. Check the internet and try again.")
        finally: state["busy"] = False
    threading.Thread(target=go, daemon=True).start()
