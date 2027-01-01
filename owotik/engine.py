"""OWO TIK for PC: the engine, the phone app's Tik.kt on a computer. yt-dlp fetches (TIK keeps its own fresh copy),
ffmpeg joins and converts, mark.py adds OWO's mark to videos. Saves run one after another; the page polls job().
Also here: the size preview, Lower, pictures, song search, playlists, the shelf + lab, and the queue for free Wi-Fi."""
import base64, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from datetime import datetime
from core import DATA, WIN, NOWIN, settings, save_setting, folder, where, package
import cut, love, mark, spread

EXE = "yt-dlp.exe" if WIN else "yt-dlp"
OWN = os.path.join(DATA, "engine", EXE)
LATEST = "https://github.com/yt-dlp/yt-dlp/releases/latest"
HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (OWO TIK for PC)"}
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
BEST = 9999                                    # "no limit": the best the site has
STEPS = [2160, 1440, 1080, 720, 480, 360]      # Lower walks down these
PL_MAX = 200
HITS = 18                                      # search results, as on the phone


def tool(name):
    """ffmpeg / ffprobe: the copy shipped beside the Windows app first, else the system's"""
    exe = name + (".exe" if WIN else "")
    for d in (getattr(sys, "_MEIPASS", None), os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else None, os.path.join(HERE, "..", "bin")):
        if d and os.path.isfile(os.path.join(d, exe)): return os.path.join(d, exe)
    return shutil.which(name)


def _ff_dir():
    """the folder where yt-dlp finds ffmpeg. Windows starts yt-dlp outside the Store package and lets nothing out there run what's packed inside,
    so a Store copy puts a second ffmpeg beside yt-dlp. shortcut: twice the disk space, start yt-dlp inside the package if that ever hurts"""
    if not package(): return os.path.dirname(tool("ffmpeg") or "")
    d = os.path.dirname(OWN); os.makedirs(d, exist_ok=True)
    for n in ("ffmpeg", "ffprobe"):
        a, b = tool(n), os.path.join(d, n + ".exe")
        if os.path.isfile(b) and os.path.getsize(b) == os.path.getsize(a): continue
        shutil.copyfile(a, b + ".part"); os.replace(b + ".part", b)
    return d


def ytdlp():
    return (_unpacked() or OWN) if os.path.isfile(OWN) else shutil.which("yt-dlp")


_unpack_lock = threading.Lock()
def _unpacked():
    """our yt-dlp is one zip file; Python can't keep its compiled pieces for a zip, so EVERY run paid ~3.7 s just to start.
    Unpacked once per version (beside it) it starts in ~1.4 s. Any trouble: None = the zip is used as before."""
    if WIN: return None                                            # the Windows engine is an .exe, not a zip
    import zipfile
    d, fast = OWN + ".d", OWN + "-fast"
    try:
        stamp = f"{os.path.getsize(OWN)}-{int(os.path.getmtime(OWN))}"
        mark_f = os.path.join(d, ".from")
        if os.path.isfile(fast) and os.path.isfile(mark_f) and open(mark_f).read() == stamp: return fast
        with _unpack_lock:
            if not zipfile.is_zipfile(OWN): return None
            tmp = d + ".part"; shutil.rmtree(tmp, ignore_errors=True)
            zipfile.ZipFile(OWN).extractall(tmp)
            if not os.path.isfile(os.path.join(tmp, "yt_dlp", "__init__.py")): shutil.rmtree(tmp, ignore_errors=True); return None
            with open(os.path.join(tmp, ".from"), "w") as f: f.write(stamp)
            shutil.rmtree(d, ignore_errors=True); os.replace(tmp, d)
            with open(fast + ".part", "w") as f:
                f.write("#!/usr/bin/env python3\n# OWO TIK: runs the unpacked yt-dlp beside this file (made by engine.py, remade per version)\n"
                        "import os, sys\nsys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), %r))\n"
                        "import yt_dlp\nsys.exit(yt_dlp.main())\n" % os.path.basename(d))
            os.chmod(fast + ".part", 0o755); os.replace(fast + ".part", fast)
        return fast
    except Exception as e:
        print("engine unpack:", repr(e)); return None


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN, **kw)


# ------------------------------------------------------------ keeping yt-dlp fresh (sites change; old copies break first)
_eng = threading.Lock()
engine = {"busy": False}

def _latest_tag():
    r = urllib.request.Request(LATEST, headers=UA, method="HEAD")
    with urllib.request.urlopen(r, timeout=15) as a: return a.geturl().rstrip("/").rsplit("/", 1)[-1]


def refresh(force=False):
    """our own copy: fetched on first use, then checked daily (every 10 days on a hotspot), and right away after a failed save"""
    if not _eng.acquire(blocking=False): return
    engine["busy"] = True
    try:
        s = settings(); age = time.time() - s.get("engine_at", 0)
        if not force and os.path.isfile(OWN):
            if age < 86400: return
            import updater
            if updater.metered() and age < 10 * 86400: return
        try: tag = _latest_tag()
        except Exception as e:
            print("engine version:", repr(e))
            if os.path.isfile(OWN): return                         # offline: the copy we have carries on
            tag = ""                                               # none yet: fetching it doesn't need the number
        if os.path.isfile(OWN) and tag == s.get("engine_ver"): save_setting("engine_at", time.time()); return
        os.makedirs(os.path.dirname(OWN), exist_ok=True)
        part = OWN + ".part"
        with urllib.request.urlopen(urllib.request.Request(f"{LATEST}/download/{EXE}", headers=UA), timeout=60) as a, open(part, "wb") as f:
            shutil.copyfileobj(a, f)
        os.chmod(part, os.stat(part).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if run([part, "--version"], timeout=60).returncode != 0: os.remove(part); return     # a broken download never replaces a working copy
        os.replace(part, OWN)
        save_setting("engine_ver", tag); save_setting("engine_at", time.time())
    except Exception as e: print("engine refresh:", e)
    finally: engine["busy"] = False; _eng.release()


# ------------------------------------------------------------ plain words for what went wrong (same codes as the phone app)
def site_name(url):
    h = re.sub(r"^(www|m|mobile|vm|vt)\.", "", (re.findall(r"https?://([^/]+)", url or "") or [""])[0].lower())
    return {"youtu.be": "YouTube", "x.com": "X"}.get(h, h.split(".")[0].capitalize() if h else "This site")


def why(raw, url):
    err = [l for l in (raw or "").splitlines() if "ERROR:" in l]
    m = (err[-1] if err else raw or "").lower(); ig = "instagram" in m or "instagram.com" in (url or "")
    if ig and "no video formats" in m: return "photos", "This post is photos, not a video 📸 Pick Picture to save it."
    if ig and ("isn't available to everyone" in m or "not available to everyone" in m or "age-restricted" in m):
        return "age", "Instagram only shows this one to signed-in adults in its own app 🔞, so TIK can't reach it, sorry."
    if any(k in m for k in ("private video", "video is private", "account is private", "members-only", "members only")):
        return "private", "This one is private: only some people can see it, and TIK isn't one of them."
    if any(k in m for k in ("account authentication is required", "not a bot", "unable to access the reddit api", "403: blocked", "empty media response", "login", "cookies", "sign in")):
        return "gate", f"{site_name(url)} only shows this to people in a browser, not to downloaders. Click Open in TIK, press play, and TIK catches the video as you watch."
    if "unsupported url" in m or "[generic]" in m: return "unsupported", "TIK couldn't find a video on this page. If it's a site you use, tell STAR below and it may get added."
    if any(k in m for k in ("404", "not found", "unavailable", "removed", "does not exist")): return "gone", "This post is gone or unavailable. It may have been deleted."
    if any(k in m for k in ("429", "too many requests", "server said 503")): return "busy", "The site is busy and asked TIK to slow down. Try again in a minute."
    if "geo" in m or "your country" in m: return "geo", "The site doesn't allow this in your country."
    if ("unable to download webpage" in m and "http error" not in m) or any(k in m for k in ("timed out", "network is unreachable", "resolve", "no address associated", "connection refused", "connection reset", "getaddrinfo")):
        return "net", "Couldn't reach the site. Check your internet and try again."
    return "other", "The site didn't hand this one over. TIK is freshening its downloader; try again in a minute."




# ------------------------------------------------------------ ADD A SITE + OPEN IN TIK (Sites.kt / WatchActivity.kt)
# Sites yt-dlp doesn't know yet: OWO's sniffer opens the page in a hidden browser window, catches the media file the page
# itself plays (player src, HLS/DASH manifest, og:video) and hands THAT to yt-dlp, with the page as Referer + its cookies.
# OPEN IN TIK: a visible browser window for sites that only show a post to a real browser (Reddit, at times X/Facebook).
MEDIA = re.compile(r"\.(m3u8|mpd|mp4|m4v|webm|mov|mp3|m4a|aac|ogg|oga|opus|flac|wav)(\?|#|$)|[?&]format=mp4(&|$)", re.I)
AUDIO = re.compile(r"\.(mp3|m4a|aac|ogg|oga|opus|flac|wav)(\?|#|$)", re.I)
SNIFF = None                  # set by app.py: SNIFF(page, kind) -> (media, title, headers) or None (needs a browser window)
_found = {}                   # page -> (media, title, time)
_hdrs = {}                    # media -> ["Referer:...", "Cookie:..."]

def host(s):
    h = (s or "").strip().lower().split("://", 1)[-1].split("/")[0].split("?")[0].split(":")[0]
    for p in ("www.", "m.", "mobile."):
        if h.startswith(p): h = h[len(p):]
    return h

def sites(): return sorted(settings().get("sites") or [])
def add_site(s):
    h = host(s)
    if "." not in h or not 4 <= len(h) <= 80 or not re.match(r"^[a-z0-9.-]+$", h): return None
    save_setting("sites", sorted(set(sites()) | {h})); return h
def remove_site(h): save_setting("sites", [x for x in sites() if x != h])
def site_added(url):
    h = host(url); return any(h == x or h.endswith("." + x) for x in sites())

def remember(page, media, title, headers):
    _hdrs[media] = list(headers); _found[page] = (media, title, time.time())
def cached(page):
    f = _found.get(page); return f[0] if f and time.time() - f[2] < 600 else None
def title_for(page): f = _found.get(page); return f[1] if f and f[1] else None

def pick_media(player, meta, wire, kind):
    """the page's own player first (ads rarely sit there), then whole streams (HLS/DASH), then share tags, then any file seen"""
    def audio_first(l): return sorted(l, key=lambda u: 0 if AUDIO.search(u) else 1) if kind == "audio" else list(l)
    cands = audio_first(player) + [u for u in wire if "m3u8" in u.lower()] + [u for u in wire if ".mpd" in u.lower()] + \
        audio_first([u for u in meta if MEDIA.search(u)]) + audio_first(wire)
    return next((u for u in cands if u.startswith("http")), None)

def _sniffed(page, kind):
    """the media an added site's page plays: from the last 10 minutes, else sniff it now"""
    m = cached(page)
    if m or not SNIFF: return m
    r = SNIFF(page, kind)
    if not r: return None
    remember(page, *r); return r[0]

def _hdr_args(media): return [x for h in _hdrs.get(media, []) for x in ("--add-header", h)]


# ------------------------------------------------------------ small helpers
LINK = re.compile(r"https?://\S+")
def find_link(s):
    m = LINK.search(s or ""); return m.group(0).rstrip(".,)\"'") if m else None


def is_youtube(u): return bool(re.match(r"^https?://([a-z0-9-]+\.)*(youtube\.com|youtu\.be|youtube-nocookie\.com)/", u or "", re.I))
def looks_like_playlist(u): return bool(re.search(r"[?&]list=|/playlist|/sets/|/album", u or "", re.I))


def url_key(url):
    """same video = same key, whatever link form was pasted (youtu.be, m.youtube, ?si= tracking bits)"""
    u = re.sub(r"^(www\.|m\.)", "", (url or "").split("://", 1)[-1])
    for r in (r"^youtu\.be/([A-Za-z0-9_-]+)", r"^youtube\.com/.*[?&]v=([A-Za-z0-9_-]+)", r"^youtube\.com/shorts/([A-Za-z0-9_-]+)"):
        m = re.search(r, u)
        if m: return "youtube:" + m.group(1)
    return u.split("?")[0].split("#")[0].rstrip("/")


def _get(url, limit, headers=None, data=None, timeout=10):
    r = urllib.request.Request(url, data=data, headers=headers or BROWSER, method="POST" if data else "GET")
    with urllib.request.urlopen(r, timeout=timeout) as a: return a.read(limit).decode("utf-8", "replace")


def _yt(y, url, js=False, fast=False):
    """the options every yt-dlp call gets: one item only (a &list= link would otherwise fetch the WHOLE playlist).
    js=True: the RETRY lets YouTube's puzzles be solved by a JavaScript runtime (12 s slower, so never the first try).
    fast=True: YouTube's quick door (about 2 s sooner, same qualities, as on the phone); it is shut at times, then ask the usual way"""
    return [y, "--no-playlist", "--playlist-items", "1", "--no-warnings", "--socket-timeout", "20"] + (_js() if js else []) + \
        (["--extractor-args", "youtube:player_client=visionos;skip=hls"] if fast and is_youtube(url) else [])


# a question to the site that can be called off (a preview closed early): job -> its process, or None once stopped
_asks, _asklock, _shut = {}, threading.Lock(), [0.0]
def stopped(job): return job is not None and job in _asks and _asks[job] is None
def stop_ask(job):
    with _asklock:
        p = _asks.get(job); _asks[job] = None
        for k in list(_asks)[:-200]: _asks.pop(k)
    if p and p.poll() is None:
        try:
            if WIN: run(["taskkill", "/F", "/T", "/PID", str(p.pid)], timeout=10)      # the .exe starts a second process of its own
            else: p.kill()
        except Exception: pass


def _ask(args, job=None, timeout=150):
    if job is None: return run(args, timeout=timeout)
    with _asklock:
        if stopped(job): return subprocess.CompletedProcess(args, 1, "", "stopped")
        p = _asks[job] = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    try: out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired: p.kill(); p.communicate(); raise
    with _asklock:
        if not stopped(job): _asks.pop(job, None)
    return subprocess.CompletedProcess(args, p.returncode, out, err)


def _js():
    """a JavaScript runtime already on this computer (Deno, Node, Bun or QuickJS); the solver scripts ship inside yt-dlp"""
    for name, exe in (("deno", "deno"), ("node", "node"), ("bun", "bun"), ("quickjs", "qjs")):
        p = shutil.which(exe + (".exe" if WIN else "")) or (shutil.which(exe) if WIN else None)
        if not p and name == "node":                                   # nvm keeps node out of PATH for apps started from the menu
            import glob
            found = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")))
            p = found[-1] if found else None
        if p: return ["--js-runtimes", f"{name}:{p}"]
    return []


def video_format(h):
    """highest picture allowed first; at that size H.264 + AAC so it plays everywhere; AV1 only when nothing else exists.
    "res" counts the SHORT side: with height, a tall video's "480p" came out as 240 x 426 (wide ones pick the same as before)"""
    return ["-f", "bestvideo[vcodec!^=av01]+bestaudio/bestvideo+bestaudio/best", "-S", f"res:{h},vcodec:h264,acodec:m4a"]


def _need_engine():
    y = ytdlp()
    if not y: refresh(force=True); y = ytdlp()
    return y


# ------------------------------------------------------------ DATA PREVIEW: what it WOULD download (nothing is downloaded)
INFO = os.path.join(DATA, "cache", "info")
def _info_file(url): return os.path.join(INFO, hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
def _fresh_info(url):
    f = _info_file(url)
    return f if os.path.isfile(f) and time.time() - os.path.getmtime(f) < 20 * 60 else None


def _both(url):
    """YouTube's answer lists the picture AND the sound, so whoever checked one kind already has the other: a copy of it with the old
    choice wiped out, for yt-dlp to pick from again (no internet). The caller deletes it. None = nothing fresh to reuse"""
    f = _fresh_info(url)
    if not f or not is_youtube(url): return None
    try:
        with open(f, encoding="utf-8") as s: d = json.load(s)
        for k in {k for x in d["formats"] for k in x} | {"requested_formats", "requested_downloads", "format", "format_id"}: d.pop(k, None)
        b = f"{f}.{threading.get_ident()}.both"
        with open(b, "w", encoding="utf-8") as s: json.dump(d, s)
        return b
    except (OSError, ValueError, KeyError, TypeError) as e: print("both kinds:", repr(e)); return None
def _drop(f):
    try: os.remove(f)
    except OSError: pass


def quick_look(url):
    """a first look in a second or two while yt-dlp works: title + picture from the site's oEmbed or share-preview tags"""
    try:
        enc = urllib.parse.quote(url, safe="")
        o = f"https://www.youtube.com/oembed?format=json&url={enc}" if is_youtube(url) else \
            f"https://www.tiktok.com/oembed?url={enc}" if re.search(r"^https?://([a-z0-9-]+\.)*tiktok\.com/", url, re.I) else None
        if o:
            try:
                j = json.loads(_get(o, 200_000, timeout=6))
                if j.get("title") or j.get("thumbnail_url"): return {"title": j.get("title"), "thumb": j.get("thumbnail_url")}
            except Exception: pass
        html = _get(url, 400_000, timeout=6)
        def meta(k):
            for t in re.findall(r"<meta\b[^>]*>", html, re.I):
                if re.search(rf"(?:property|name)\s*=\s*[\"']{k}[\"']", t, re.I):
                    m = re.search(r"content\s*=\s*[\"']([^\"']*)[\"']", t, re.I)
                    if m and m.group(1).strip(): return m.group(1).replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
        return {"title": meta("og:title") or meta("twitter:title"), "thumb": meta("og:image") or meta("twitter:image")}
    except Exception: return None


def _in_parts(d):
    """can this one come in pieces, so a part costs only its own data?"""
    return all(".googlevideo.com/" in (f.get("url") or "") and f.get("protocol") == "https" and f.get("filesize") for f in d.get("requested_formats") or [d])


def probe(kind, h, url, job=None, reuse=False, ask=True):
    """{bytes, secs, height, key, title, thumb, by} or {error, code}: the size of exactly what a save would fetch.
    reuse = a preview switched between video and audio: answer from the details fetched a moment ago when they have both.
    ask=False = only from those details: never goes to the site, leaves the saved details alone"""
    url = (url or "").strip()
    y = _need_engine()
    if not y: return {"error": "TIK is still fetching its downloader. Check the internet and try again in a moment.", "code": "engine"}
    fmt = video_format(h) if kind == "video" else ["-f", "bestaudio/best"]
    page, media = url, cached(url)
    if media: url = media
    quick = is_youtube(url) and time.time() - _shut[0] > 600
    r, had, at = None, _both(url) if reuse and not media else None, 0
    if had:
        try: at = os.path.getmtime(_info_file(url))
        except OSError: pass
        r = _ask([y, "--no-warnings", "-j"] + fmt + ["--load-info-json", had], job); _drop(had)
        if not stopped(job) and (r.returncode != 0 or not (r.stdout or "").lstrip().startswith("{")): r = had = None      # no use: ask the site
    if not ask and (r is None or r.returncode != 0 or stopped(job)): return {"error": "", "code": "stopped"}
    if r is None: r = _ask(_yt(y, url, fast=quick) + ["-j"] + fmt + _hdr_args(url) + [url], job)
    if r.returncode != 0 and quick and not stopped(job):          # quick door shut: the usual, slower way, and no more knocking for 10 minutes
        if why(r.stderr or r.stdout, url)[0] == "gate": _shut[0] = time.time()
        print("quick door shut:", (r.stderr or "")[-300:].strip()); r = _ask(_yt(y, url) + ["-j"] + fmt + _hdr_args(url) + [url], job)
    if stopped(job): return {"error": "", "code": "stopped"}
    if r.returncode != 0 and not media and site_added(page) and why(r.stderr or r.stdout, page)[0] in ("unsupported", "gate", "other"):
        media = _sniffed(page, kind)                              # an added site: catch the file the page plays
        if media: url = media; r = run(_yt(y, url) + ["-j"] + fmt + _hdr_args(url) + [url], timeout=150)
    if r.returncode != 0 and not media and is_youtube(url) and _js():      # YouTube said no: try again with the JavaScript helper
        r2 = _ask(_yt(y, url, js=True) + ["-j"] + fmt + [url], job)
        if r2.returncode == 0: r = r2
    line = next((l for l in (r.stdout or "").splitlines() if l.lstrip().startswith("{")), None)
    if r.returncode != 0 or not line:
        code, msg = why(r.stderr or r.stdout, url)
        if code in ("other", "busy") and time.time() - settings().get("engine_at", 0) > 6 * 3600: threading.Thread(target=refresh, args=(True,), daemon=True).start()
        return {"error": msg, "code": code, "raw": (r.stderr or "")[-600:]}
    try: d = json.loads(line)
    except ValueError: return {"error": "The site sent something odd. Try again.", "code": "other"}
    if media: d["title"] = title_for(page) or d.get("title") or host(page); url = page
    try:
        os.makedirs(INFO, exist_ok=True)
        if ask:
            with open(_info_file(url), "w", encoding="utf-8") as f: f.write(json.dumps(d) if media else line)      # the save that follows starts at once, no second scan
        if ask and had and at: os.utime(_info_file(url), (at, at))        # its links are as old as the first check
    except OSError: pass
    dur = d.get("duration") or 0
    tot, ok = 0, True
    for f in d.get("requested_formats") or [d]:
        s = f.get("filesize") or f.get("filesize_approx") or ((f.get("tbr") or 0) * 125 * dur if dur and f.get("tbr") else 0)
        if s: tot += s
        else: ok = False
    ex = (d.get("extractor_key") or d.get("extractor") or "").lower()
    title = (d.get("title") or "?").replace("\n", " ").strip()
    by = (d.get("uploader") or d.get("channel") or "").strip()
    sides = [int(x) for x in (d.get("width"), d.get("height")) if x]          # 1080 x 1920 is 1080p to people
    return {"bytes": int(tot) if ok and tot else None, "secs": int(dur), "height": min(sides) if d.get("height") else None, "parts": bool(ok and tot and _in_parts(d)),
            "key": url_key(page) if media else f"{ex}:{d['id']}" if d.get("id") else url_key(url), "title": title, "by": by,
            "thumb": d.get("thumbnail") or "", "site": site_name(url),
            "mp3": int(dur * 245000 / 8) if dur else None}


# ------------------------------------------------------------ PICTURES (highest quality)
def upgrade_img(u):
    """known image hosts serve a small copy by default; ask for the original instead"""
    if "pbs.twimg.com/" in u:
        u = re.sub(r":(thumb|small|medium|large)$", ":orig", u)
        if "name=" in u: u = re.sub(r"name=[a-z0-9]+", "name=orig", u)
        elif "/media/" in u and not u.endswith(":orig"): u += ("&" if "?" in u else "?") + "name=orig"
    elif "i.pinimg.com/" in u: u = re.sub(r"i\.pinimg\.com/[0-9]+x[0-9]*/", "i.pinimg.com/originals/", u)
    elif "googleusercontent.com/" in u: u = re.sub(r"=[swh][0-9][^/?#]*$", "=s0", u)
    return u


def head_info(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER, method="HEAD"), timeout=15) as a:
            n = a.headers.get("Content-Length"); return a.headers.get("Content-Type") or "", int(n) if n and n.isdigit() and int(n) > 0 else None
    except Exception: return "", None


def og_image(url):
    try:
        html = _get(url, 1 << 20, timeout=15)
        m = re.search(r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)(?::url)?[\"'][^>]*>", html, re.I)
        c = m and re.search(r"content=[\"']([^\"']+)[\"']", m.group(0))
        return c.group(1).replace("&amp;", "&") if c else None
    except Exception: return None


def picture_check(url):
    """{url, ctype, bytes, upgraded}; url None = fall back to the largest cover picture yt-dlp can find"""
    k = url_key(url)
    if k.startswith("youtube:"):                                   # YouTube: the cover picture, largest size first
        for size in ("maxresdefault", "sddefault", "hqdefault"):
            u = f"https://i.ytimg.com/vi/{k[8:]}/{size}.jpg"; ct, n = head_info(u)
            if ct.startswith("image/"): return {"url": u, "ctype": ct.split(";")[0], "bytes": n, "upgraded": size == "maxresdefault"}
    ct, _ = head_info(url)
    target = url if ct.startswith("image/") else og_image(url)
    if not target: return {"url": None, "ctype": "", "bytes": None, "upgraded": False}
    up, upgraded = upgrade_img(target), False
    if up != target and head_info(up)[0].startswith("image/"): target, upgraded = up, True
    ct2, n = head_info(target)
    return {"url": target, "ctype": (ct2 or "image").split(";")[0], "bytes": n, "upgraded": upgraded}


# ------------------------------------------------------------ SONG SEARCH: type a name, get the song (YouTube's own search, a few KB)
def search(q):
    """top matches as [{url, title, who, secs, thumb}]; None if it couldn't search"""
    q = (q or "").strip()[:120]
    try:
        body = json.dumps({"context": {"client": {"clientName": "WEB", "clientVersion": "2.20251201.01.00", "hl": "en"}},
                           "query": q, "params": "EgIQAQ%3D%3D"}).encode()
        d = json.loads(_get("https://www.youtube.com/youtubei/v1/search?prettyPrint=false", 3 << 20,
                            dict(BROWSER, **{"Content-Type": "application/json"}), body, timeout=15))
        out = []
        def walk(o):
            if len(out) >= HITS: return
            if isinstance(o, dict):
                v = o.get("videoRenderer")
                if isinstance(v, dict):
                    vid = v.get("videoId", ""); ln = (v.get("lengthText") or {}).get("simpleText", "")
                    secs = 0
                    for p in ln.split(":"):
                        if p.isdigit(): secs = secs * 60 + int(p)
                    t = ((v.get("title") or {}).get("runs") or [{}])[0].get("text", "")
                    who = ((v.get("ownerText") or {}).get("runs") or [{}])[0].get("text", "")
                    if 6 <= len(vid) <= 20 and secs > 0 and t.strip():
                        out.append({"url": f"https://www.youtube.com/watch?v={vid}", "title": t.replace("\n", " "), "who": who, "secs": secs,
                                    "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"})
                    return
                for x in o.values(): walk(x)
            elif isinstance(o, list):
                for x in o: walk(x)
        walk(d)
        if out: return out
    except Exception as e: print("quick search:", e)
    y = _need_engine()                                           # the slower way: yt-dlp's own search
    if not y: return None
    r = run([y, f"ytsearch{HITS}:" + q, "--flat-playlist", "-J", "--no-warnings", "--socket-timeout", "20"], timeout=60)
    try: d = json.loads(r.stdout)
    except ValueError: return None
    return [{"url": f"https://www.youtube.com/watch?v={e['id']}", "title": (e.get("title") or "").replace("\n", " "),
             "who": e.get("channel") or e.get("uploader") or "", "secs": int(e.get("duration") or 0), "thumb": f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg"}
            for e in d.get("entries") or [] if e and e.get("id") and (e.get("duration") or 0) > 0]


# ------------------------------------------------------------ playlists: list what's in it (titles only, tiny data)
def playlist(url):
    y = _need_engine()
    if not y: return None
    r = run([y, "--flat-playlist", "--yes-playlist", "-J", "--no-warnings", "--playlist-end", str(PL_MAX), url], timeout=120)
    try: d = json.loads(r.stdout)
    except ValueError: return None
    if d.get("_type") != "playlist": return None
    items = []
    for i, e in enumerate(d.get("entries") or []):
        if not e: continue
        u = next((x for x in (e.get("url"), e.get("webpage_url")) if x and str(x).startswith("http")), None)
        if not u and (e.get("ie_key") or "").lower() == "youtube" and e.get("id"): u = f"https://www.youtube.com/watch?v={e['id']}"
        t = e.get("title") or f"Item {i + 1}"
        if not u or t in ("[Private video]", "[Deleted video]"): continue
        ex = (e.get("ie_key") or "").lower()
        items.append({"url": u, "title": t.replace("\n", " ").replace("\t", " "), "secs": int(e.get("duration") or 0),
                      "key": f"{ex}:{e['id']}" if ex and e.get("id") else url_key(u)})
    if len(items) < 2: return None
    return {"title": (d.get("title") or "Playlist").replace("\t", " "), "items": items}


# ------------------------------------------------------------ the shelf + your lab (what this computer saved with TIK)
HIST = os.path.join(DATA, "history.tsv")     # date \t kind \t key \t title \t path \t playlist
THUMBS = os.path.join(DATA, "thumbs")
_hlock = threading.Lock()

def history():
    with _hlock:
        try:
            with open(HIST, encoding="utf-8") as f: return [l.rstrip("\n").split("\t") for l in f if l.count("\t") >= 3]
        except OSError: return []


def _add_history(kind, key, title, path, group=""):
    with _hlock:
        os.makedirs(DATA, exist_ok=True)
        with open(HIST, "a", encoding="utf-8") as f:
            f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in (datetime.now().strftime("%Y-%m-%d %H:%M"), kind, key or "", title or "", path or "", group or "")) + "\n")


def already(kind, key):
    """'3 Dec' if this one was saved before (and the file is still there)"""
    if not key: return None
    for r in reversed(history()):
        if r[1] == kind and r[2] == key and len(r) > 4 and os.path.isfile(r[4]):
            try: return datetime.strptime(r[0], "%Y-%m-%d %H:%M").strftime("%-d %b %Y" if not WIN else "%d %b %Y")
            except ValueError: return r[0]
    return None


def _thumb_path(path): return os.path.join(THUMBS, hashlib.sha256(path.encode()).hexdigest()[:24] + ".jpg")


def make_thumb(path, kind):
    """a small picture for the shelf: a frame of the video, the song's cover, the picture itself"""
    out = _thumb_path(path)
    if os.path.isfile(out): return out
    os.makedirs(THUMBS, exist_ok=True)
    part = out[:-4] + "-%d.part.jpg" % threading.get_ident()       # two askers at once never see half a picture
    try:
        if kind == "picture":
            from PIL import Image
            with Image.open(path) as im:
                im.thumbnail((360, 360)); im.convert("RGB").save(part, "JPEG", quality=82)
        else:
            ff = tool("ffmpeg")
            for ss in (["-ss", "1"], []) if kind == "video" else ([],):
                r = run([ff, "-y", "-v", "error"] + ss + ["-i", path, "-an", "-frames:v", "1", "-vf", "scale=360:-2", part], timeout=30)
                if r.returncode == 0 and os.path.isfile(part) and os.path.getsize(part) > 0: break
        if os.path.isfile(part) and os.path.getsize(part) > 0: os.replace(part, out)
    except Exception as e: print("thumb:", e)
    try: os.remove(part)
    except OSError: pass
    return out if os.path.isfile(out) else None


def thumb_data(path, kind):
    """the shelf picture as a data: link the page can show"""
    t = make_thumb(path, kind)
    if not t: return None
    with open(t, "rb") as f: return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def kept():
    """newest first: everything saved whose file is still there. Deleted and saved again under the same name = one"""
    out, seen = [], set()
    for r in reversed(history()):
        if len(r) < 5 or not r[4] or r[4] in seen or not os.path.isfile(r[4]): continue
        seen.add(r[4]); out.append(r + [""] * (6 - len(r)))
    return out


def shelf():
    """the whole shelf, newest first; the page asks for the pictures as they come near. A playlist shows as one stack."""
    rows, stacks = [], {}
    for r in kept():
        g = r[5]
        if g in stacks: stacks[g]["count"] += 1; continue
        rows.append({"date": r[0], "kind": r[1], "title": r[3], "path": r[4], "group": g})
        if g: stacks[g] = rows[-1]; rows[-1]["count"] = 1
    q = [{"kind": k, "title": "Waiting for Wi-Fi", "queued": True, "url": u} for k, u, _ in queue()]
    return q + rows


def stack(group):
    return [{"title": r[3], "path": r[4], "kind": r[1]} for r in kept() if r[5] == group]


def lab():
    """counts + sizes of what's still on this computer"""
    out = {k: {"n": 0, "bytes": 0} for k in ("video", "audio", "picture")}
    for r in kept():
        if r[1] in out:
            out[r[1]]["n"] += 1
            try: out[r[1]]["bytes"] += os.path.getsize(r[4])
            except OSError: pass
    out["waited"] = {"n": int(settings().get("waited", 0)), "bytes": int(settings().get("waited_bytes", 0))}
    return out


def known_path(p):
    """only files TIK saved (in the history) may be opened from the page"""
    return any(len(r) > 4 and r[4] == p for r in history())


# ------------------------------------------------------------ QUEUE: waits for free Wi-Fi (a hotspot or metered line costs data)
QFILE = os.path.join(DATA, "queue.tsv")      # kind \t url \t playlist
def queue():
    try:
        with open(QFILE, encoding="utf-8") as f: return [tuple((l.rstrip("\n").split("\t") + ["", ""])[:3]) for l in f if "\t" in l]
    except OSError: return []


def enqueue(kind, url, group=""):
    with _hlock:
        os.makedirs(DATA, exist_ok=True)
        with open(QFILE, "a", encoding="utf-8") as f: f.write(f"{kind}\t{url}\t{group}\n")


def _dequeue(item):
    with _hlock:
        rest = [q for q in queue() if q != item]
        with open(QFILE, "w", encoding="utf-8") as f: f.writelines(f"{k}\t{u}\t{g}\n" for k, u, g in rest)


def queue_tick():
    """called every minute: on free Wi-Fi, hand the waiting ones to the saver"""
    import updater
    q = queue()
    if not q or updater.metered() or _busy(): return
    for item in q:
        _dequeue(item); k, u, g = item
        save(k if k != "auto" else "video", u, BEST if k in ("video", "auto") else 0, "", "", g, queued=True)


# ------------------------------------------------------------ saving: one after another (a playlist lines up)
_job = {"state": "idle", "pct": 0, "kind": None, "title": "", "thumb": "", "file": None, "msg": "", "code": "", "where": "", "waiting": 0}
_proc = [None]
_line = []                 # waiting saves
_qlock = threading.Lock()
_worker = [None]
_seq = [0]                 # +1 each time a save ends (done, failed or stopped)

def job(): return dict(_job, waiting=len(_line), seq=_seq[0])
def _busy(): return _worker[0] is not None and _worker[0].is_alive()


def cancel():
    """stops this save and the ones waiting behind it"""
    with _qlock: _line.clear()
    _job["cancel"] = True
    p = _proc[0]
    if p and p.poll() is None:
        try: p.kill()
        except Exception: pass


def save(kind, url, h=BEST, title="", key="", group="", thumb="", queued=False, part=None):
    """kind = video | audio | picture; part = a cut.Part when they want just a piece. Lines up behind any save already running"""
    if kind == "picture": part = None
    if part: title, key = (title or site_name(url)) + f" ({part.said})", (key or url_key(url)) + part.key
    with _qlock:
        _line.append(dict(kind=kind, url=url, h=h or BEST, title=title, key=key, group=group, thumb=thumb, queued=queued, part=part))
        if not _busy():
            _worker[0] = threading.Thread(target=_work, daemon=True); _worker[0].start()
    return True


def _work():
    while True:
        with _qlock:
            if not _line: return
            it = _line.pop(0)
        _job.clear(); _job.update(state="work", pct=-1, kind=it["kind"], title=it["title"] or it["url"], thumb=it["thumb"],
                                  file=None, msg="", code="", where=where(it["kind"]), cancel=False, url=it["url"])
        try: _save(it)
        except Exception as e:
            import traceback; traceback.print_exc()
            love.py_crash(type(e), e, e.__traceback__, "save")
            _fail("other", "Something went wrong while saving. Try again in a moment.")
        finally: _proc[0] = None
        _seq[0] += 1
        if _job.get("cancel"):
            with _qlock: _line.clear()
        while _line and _job["state"] in ("done", "fail"): time.sleep(1.2); break     # the page sees each result before the next starts


def _pct(p): _job["pct"] = max(_job["pct"], int(p))
_speed = [0.0, 0.0]


def _run_ytdlp(args, top, expect=0):
    """runs yt-dlp, maps its progress to 0..top; returns (ok, saved path, last lines)"""
    _speed[0] = _speed[1] = 0; _job.pop("bps", None)
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN, bufsize=1)
    _proc[0] = p
    parts, tail, path = {}, [], None
    for line in p.stdout:
        line = line.rstrip("\n"); tail = (tail + [line])[-40:]
        if line.startswith("TIKP "):
            b = line.split(" ")
            try:
                done = float(b[1]); tot = float(b[2]) if b[2] not in ("NA", "None") else float(b[3]) if b[3] not in ("NA", "None") else 0
                parts[b[4] if len(b) > 4 else "?"] = (done, tot)
                d = sum(a for a, _ in parts.values()); t = max(sum(x for _, x in parts.values()), expect or 0)
                now = time.time(); sp = _speed
                if now - sp[0] >= 1:                                    # bytes a second, over the last second or more
                    if sp[0]: _job["bps"] = max(0, int((d - sp[1]) / (now - sp[0])))
                    sp[0], sp[1] = now, d
                if t: _pct(min(top, d / t * top))
            except (ValueError, IndexError): pass
        elif line.startswith("TIKF "): path = line[5:].strip()
    p.wait(); _proc[0] = None
    return p.returncode == 0 and path and os.path.isfile(path), path, "\n".join(tail)


def tidy_name(name):
    """'Pharrell Williams - Pharrell Williams - Happy' -> 'Pharrell Williams - Happy'"""
    if name.startswith("NA - "): return name[5:]
    i = name.find(" - ")
    if i <= 0: return name
    who, rest = name[:i].strip(), name[i + 3:].lstrip()
    return rest if rest.lower().startswith(who.lower()) else name


# the file's name tells whoever receives it where it came from (the same line as on the phone): "Title - Download more with OWO TIK.mp4"
NAME_TAG = " - Download more with OWO TIK"
# yt-dlp's names while it works: 80 letters of title as always, but never past the 255 bytes a file name can have
O_SONG, O_VIDEO = "%(title.:80).200B.%(ext)s", "%(uploader,channel&{:.40} - |)s%(title.:80).115B.%(ext)s"
def _cut(name, n=200): return name.encode("utf-8", "ignore")[:n].decode("utf-8", "ignore").strip()
def tagged(out, name, piece=""):
    """a free path in out for this name. A long title gives way, never the line: 255 bytes is the most a name can have (some alphabets
    need 3-4 per letter), and Windows wants the whole path under 260 letters"""
    stem, ext = os.path.splitext(name); stem = stem[:-len(NAME_TAG)] if stem.endswith(NAME_TAG) else stem; n = 1
    while True:
        end = piece + (f" ({n})" if n > 1 else "") + NAME_TAG + ext; s = stem.strip()
        while s and (len((s + end).encode("utf-8", "replace")) > 240 or WIN and len(os.path.join(out, s + end)) > 250): s = s[:-1]
        dst = os.path.join(out, (s.rstrip(" .") or "OWO") + end)
        if not os.path.exists(dst): return dst
        n += 1
def _nest(kind):
    """downloads grow up in here, so a half-done one never touches a file that was saved earlier; the finished one moves out"""
    d = os.path.join(folder(kind), ".owo-part"); os.makedirs(d, exist_ok=True); return d


# ------------------------------------------------------------ JUST A PART of it (cut.py)
def _piece(it, out, top):
    """only the piece's own bytes are fetched, from sites that send files in pieces. A path, or None: the whole thing comes instead and is cut here"""
    kind, url, p = it["kind"], it["url"], it["part"]; stop = lambda: _job.get("cancel")
    for fresh in (False, True):
        if fresh: _drop(_info_file(url))
        r = probe(kind, it["h"], url, reuse=True)                             # picks this kind and size again, from the details that are here already
        if stop() or not r.get("parts"): return None
        with open(_info_file(url), encoding="utf-8") as f: d = json.load(f)
        ask = d.get("requested_formats") or [d]; size = sum(f["filesize"] for f in ask)
        want = max(1, min(size, size * (p.secs + 5) / max(1, d.get("duration") or 1))); got, lock, far = [0, time.time(), 0], threading.Lock(), [0]
        def add(n):
            with lock:
                got[0] += n; now = time.time()
                if now - got[1] >= 1: _job["bps"] = int((got[0] - got[2]) / (now - got[1])); got[1], got[2] = now, got[0]
            _pct(min(1, got[0] / want) * top * .9)
        tmp = tempfile.mkdtemp(prefix="cut-", dir=out); doors = []
        try:
            for f in ask: doors.append(cut.Door(f["url"], f.get("http_headers") or {}, int(f["filesize"]), stop, add))
            if kind == "audio":
                dst = os.path.join(tmp, "s.mp3"); done = cut.song(doors[0].url, p, dst, stop)
                if done: dst = _dress(d, dst, tmp)
            else: dst = os.path.join(tmp, "v.mp4"); done = cut.video(doors[0].url, doors[-1].url, p, tmp, dst, stop, lambda f: _pct(top * (.9 + f / 10)))
            if done:
                who = (d.get("uploader") or d.get("channel") or "").strip() if kind == "video" else ""
                name = _cut(re.sub(r'[%/\\:*?"<>|\n]', " ", (_cut(who, 57) + " - " if who else "") + _cut(d.get("title") or kind, 120)), 200) or kind
                end = os.path.join(out, name + (".mp3" if kind == "audio" else ".mp4")); os.replace(dst, end); return end
        finally:
            for x in doors: x.close()
            shutil.rmtree(tmp, ignore_errors=True)
        if stop(): return None
        print("piece: no luck", [x.refused for x in doors], flush=True)          # a dead link: once more with new ones
    return None


def _dress(d, song, tmp):
    """the cover and the names, as a whole song gets them. Trouble with the cover = the song without it"""
    tags = [x for k, v in (("title", d.get("track") or d.get("title")), ("artist", d.get("artist") or d.get("uploader") or d.get("channel")), ("album", d.get("album")),
                           ("date", d.get("upload_date")), ("comment", spread.SONG_NOTE + (" · " + d["webpage_url"] if d.get("webpage_url") else ""))) if v for x in ("-metadata", f"{k}={v}")]
    pic, dst, no = os.path.join(tmp, "c"), os.path.join(tmp, "d.mp3"), lambda: _job.get("cancel")
    try:
        with urllib.request.urlopen(urllib.request.Request(d["thumbnail"], headers=BROWSER), timeout=15) as a, open(pic, "wb") as f: f.write(a.read(8 << 20))
        if cut.run(no, "-i", song, "-i", pic, "-map", "0:a", "-map", "1:v", "-c:a", "copy", "-c:v", "mjpeg", "-disposition:v", "attached_pic", "-id3v2_version", "3", *tags, dst): return dst
    except (KeyError, OSError, ValueError) as e: print("piece cover:", repr(e))
    return dst if cut.run(no, "-i", song, "-c", "copy", "-id3v2_version", "3", *tags, dst) else song


def _cut_here(it, path):
    """the whole file is here (a site that can't send just a piece): cut the piece out of it"""
    stop, tmp = lambda: _job.get("cancel"), tempfile.mkdtemp(prefix="cut-", dir=os.path.dirname(path))
    try:
        dst = os.path.join(tmp, "o" + (".mp3" if it["kind"] == "audio" else ".mp4"))
        if not (cut.mp3(path, it["part"], dst, stop) if it["kind"] == "audio" else cut.video(path, path, it["part"], tmp, dst, stop)): return None
        end = os.path.splitext(path)[0] + os.path.splitext(dst)[1]; _drop(path); os.replace(dst, end); return end
    finally: shutil.rmtree(tmp, ignore_errors=True)


def _real_kind(path):
    """some sites call their silent clips ".gif", but they are MP4s: go by what's inside, or no player opens them"""
    b, e = os.path.splitext(path)
    if e.lower() not in (".gif", ".bin", ".unknown_video"): return path
    try:
        with open(path, "rb") as f: head = f.read(8)
        if head[4:8] == b"ftyp": os.replace(path, b + ".mp4"); return b + ".mp4"
    except OSError: pass
    return path


def _save(it, again=True):
    kind, url, h = it["kind"], it["url"], it["h"]
    out = _nest(kind)
    if kind == "picture": return _save_picture(it, out)
    marking = kind == "video" and mark.on()
    top = 60 if marking else 92 if kind == "audio" else 97         # the download's share of the bar; the rest = converting / OWO's mark
    y = _need_engine()
    if not y: return _fail("engine", "TIK is still fetching its downloader. Check the internet and try again in a moment.")
    ff = tool("ffmpeg")
    if not ff: return _fail("ffmpeg", "TIK needs ffmpeg to save this. On Linux: sudo apt install ffmpeg")
    common = ["--newline", "--progress", "--windows-filenames", "--no-mtime", "--ffmpeg-location", _ff_dir(),
              "--progress-template", "download:TIKP %(progress.downloaded_bytes)s %(progress.total_bytes)s %(progress.total_bytes_estimate)s %(info.format_id)s",
              "--print", "after_move:TIKF %(filepath)s", "-P", out]
    if it.get("part") and again:
        path = _piece(it, out, top)
        if _job.get("cancel"): return _done_cancel()
        if path: return _marked(it, path, top) if marking else _finish(it, path)
    if kind == "audio": spec = ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0", "--embed-metadata", "--parse-metadata", spread.SONG_NOTE + ":%(meta_comment)s", "--embed-thumbnail",
                               "--convert-thumbnails", "jpg", "-o", O_SONG]
    else: spec = video_format(h) + ["--merge-output-format", "mp4", "--embed-metadata", "-o", O_VIDEO]
    media = cached(url) or (_sniffed(url, kind) if site_added(url) and not _fresh_info(url) else None)   # caught by Open in TIK / an added site
    if media:                                                       # name it after the page, not the stream file
        name = re.sub(r'[%/\\:*?"<>|\n]', " ", title_for(url) or it["title"] or host(url)).strip()[:80] or host(url); name = _cut(name)
        spec = [x if x not in (O_SONG, O_VIDEO) else name.replace("%", "%%") + ".%(ext)s" for x in spec]
    both = None if media else _both(url)                            # the last look may have been at the other kind (video <-> audio)
    info = both or _fresh_info(url)
    target = media or url
    src = ["--load-info-json", info] if info else [target]
    js = not again                                                  # the quiet retry also brings the JavaScript helper
    ok, path, raw = _run_ytdlp(_yt(y, target, js and not info) + common + spec + _hdr_args(target) + src, top)
    if both: _drop(both)
    if not ok and info and not _job.get("cancel"):                 # the preview's links went stale: scan the link again
        ok, path, raw = _run_ytdlp(_yt(y, target, js) + common + spec + _hdr_args(target) + [target], top)
    if _job.get("cancel"): return _done_cancel()
    if not ok:
        code, msg = why(raw, url)
        if again and code in ("other", "busy", "net"):                     # sites hiccup (YouTube's odd 403): one quiet retry,
            if time.time() - settings().get("engine_at", 0) > 6 * 3600: refresh(force=True)   # with a fresh downloader if ours is old
            try: os.remove(_info_file(url))
            except OSError: pass
            time.sleep(2); return _save(it, again=False)
        print("save failed:", raw[-2000:])
        return _fail(code, msg)
    _pct(top); path = _real_kind(path)
    if it.get("part"):
        path = _cut_here(it, path)
        if _job.get("cancel"): return _done_cancel()
        if not path: return _fail("other", "TIK couldn't cut that part out. The whole thing should still work.")
    if marking: return _marked(it, path, top)
    _finish(it, path)


def _marked(it, path, top):
    path = mark.apply(path, lambda f: _pct(top + f * (99 - top)), lambda: _job.get("cancel"))
    if _job.get("cancel"): return _done_cancel()
    _finish(it, path)


def _save_picture(it, out):
    url = it["url"]
    p = picture_check(url)
    path = None
    if p["url"]:
        nice = None
        if url_key(url).startswith("youtube:"):                    # a YouTube cover is named after its video, not "maxresdefault"
            nice = ((quick_look(url) or {}).get("title") or "").strip() or None
        try: path = _fetch(p["url"], p["ctype"], out, nice)
        except Exception as e:
            if _job.get("cancel"): return _done_cancel()
            print("picture fetch:", e)
    if not path and not _job.get("cancel"):                       # the site refused a plain fetch / no picture: yt-dlp, then the biggest cover picture
        y = _need_engine()
        if y:
            base = ["--windows-filenames", "--print", "after_move:TIKF %(filepath)s", "-P", out, "-o", O_SONG]
            if p["url"]: ok, path, raw = _run_ytdlp(_yt(y, p["url"]) + base + [p["url"]], 97)
            else:
                before = set(os.listdir(out))                      # the biggest cover picture yt-dlp can find
                r = run(_yt(y, url) + ["--skip-download", "--write-thumbnail", "--convert-thumbnails", "jpg", "--ffmpeg-location", _ff_dir(), "--windows-filenames", "-P", out, "-o", O_SONG, url], timeout=120)
                new = [os.path.join(out, f) for f in set(os.listdir(out)) - before if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
                path = max(new, key=os.path.getsize) if new else None; raw = r.stderr
            if not path:
                code, msg = why(raw, url)
                return _fail(code, msg if code != "other" else "No picture TIK could save on this page.")
    if _job.get("cancel"): return _done_cancel()
    _finish(it, path)


def _fetch(url, ctype, out, name=None):
    name = name or urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1].split(":")[0]) or "picture"
    name = re.sub(r'[%/\\:*?"<>|\n]', " ", name).strip()[:80] or "picture"; name = _cut(name)
    ext = "." + (ctype.replace("image/", "").replace("jpeg", "jpg") or "jpg")
    if not re.search(r"\.(jpe?g|png|webp|gif|avif|bmp)$", name, re.I): name += ext
    dst = os.path.join(out, name); b, e = os.path.splitext(dst); n = 1
    while os.path.exists(dst): n += 1; dst = f"{b} ({n}){e}"
    for tries in range(3):
        try:
            a = urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER), timeout=60); break
        except urllib.error.HTTPError as x:
            if x.code in (429, 503) and tries < 2: time.sleep(min(10, int(x.headers.get("Retry-After") or 3 * (tries + 1)))); continue
            raise
    tot = int(a.headers.get("Content-Length") or 0); got = 0
    with a, open(dst + ".part", "wb") as f:
        while True:
            if _job.get("cancel"): raise RuntimeError("cancelled")
            c = a.read(65536)
            if not c: break
            f.write(c); got += len(c)
            if tot: _pct(got * 97 / tot)
    os.replace(dst + ".part", dst)
    return dst


def _finish(it, path):
    name = os.path.basename(path) if it["kind"] == "picture" else tidy_name(os.path.basename(path))
    title = os.path.splitext(name)[0] if it["kind"] == "picture" or not it["title"] else it["title"]          # TIK itself shows the plain title
    dst = tagged(folder(it["kind"]), name, it["part"].filed if it.get("part") else ""); os.replace(path, dst); path = dst
    try: os.rmdir(_nest(it["kind"]))                               # goes only when empty: a cancelled one can still carry on later
    except OSError: pass
    _add_history(it["kind"], it["key"] or url_key(it["url"]), title, path, it["group"])
    try: os.remove(_info_file(it["url"]))
    except OSError: pass
    threading.Thread(target=make_thumb, args=(path, it["kind"]), daemon=True).start()
    _job.update(state="done", pct=100, file=path, title=title, msg=os.path.basename(path))
    if it.get("queued"):
        try: save_setting("waited", int(settings().get("waited", 0)) + 1); save_setting("waited_bytes", int(settings().get("waited_bytes", 0)) + os.path.getsize(path))
        except OSError: pass
    love.saved(); happy()


# ------------------------------------------------------------ TIP JAR + BRAG CARDS + WHAT'S NEW (TipJar.kt, Brag.kt, WhatsNew.kt)
DAY = 86400
def happy(strong=False):
    """OWO just did its job well (a save, or the person shared a brag card: strong counts as proof enough)"""
    s = settings(); n = int(s.get("tip_happies", 0)) + 1
    save_setting("tip_happies", max(n, 5) if strong else n); save_setting("tip_happy_at", time.time())
    if not s.get("tip_since"): save_setting("tip_since", time.time())

def tip_due():
    """once it proved itself (3+ days, 5+ happy moments), right after a happy moment (6 h), at most once a month"""
    s = settings(); now = time.time()
    return int(s.get("tip_happies", 0)) >= 5 and now - s.get("tip_since", now) >= 3 * DAY and \
        now - s.get("tip_happy_at", 0) <= 6 * 3600 and now >= s.get("tip_next", 0)

def tip_answered(tipped): save_setting("tip_next", time.time() + (90 if tipped else 30) * DAY)

MILESTONES = (10, 25, 50, 100, 250, 500, 1000, 2500)
def brag_due():
    """the newest saves milestone reached and not answered yet, else 0"""
    n = len(history()); m = max([x for x in MILESTONES if n >= x], default=0)
    return m if m > int(settings().get("brag_milestone", 0)) else 0
def brag_answered(m): save_setting("brag_milestone", int(m))
DATA_MARKS, YEAR_MIN = (1, 5, 10, 25, 50, 100, 250, 500), 10
def data_due():
    """the newest "kept off mobile data" mark reached and not shown yet, in GB, else 0"""
    n = int(settings().get("waited_bytes", 0)); m = max([x for x in DATA_MARKS if n >= x << 30], default=0)
    return m if m > int(settings().get("data_mark", 0)) else 0
def data_answered(gb): save_setting("data_mark", int(gb))
def year(now=None):
    """the year in saves, worked out from TIK's own list. Until mid January it's still the one that just ended"""
    now = now or datetime.now(); y = now.year - (now.month == 1 and now.day <= 15); n = {"video": 0, "audio": 0, "picture": 0}; months, parts = {}, {}
    for r in history():
        if len(r) < 2 or not r[0].startswith(f"{y}-"): continue
        n[r[1] if r[1] in n else "video"] += 1
        try: t = datetime.strptime(r[0], "%Y-%m-%d %H:%M")
        except ValueError: continue
        p = 0 if t.hour < 5 else 1 if t.hour < 12 else 2 if t.hour < 17 else 3 if t.hour < 21 else 4
        months[t.month] = months.get(t.month, 0) + 1; parts[p] = parts.get(p, 0) + 1
    top = lambda d: max(d, key=d.get) if d else None
    return {"year": y, "all": sum(n.values()), **n, "month": ("January February March April May June July August September October November December".split()[top(months) - 1] if months else ""),
            "mood": ("Mostly after midnight. No regrets.", "Mostly in the morning. Who are you?", "Mostly in the afternoon. Busy, clearly.", "Mostly in the evening. Classic.", "Mostly at night. Sleep can wait.")[top(parts)] if parts else ""}
def year_due(now=None):
    """offered by itself once a year, 26 December to 15 January"""
    now = now or datetime.now()
    if not (now.month == 12 and now.day >= 26 or now.month == 1 and now.day <= 15): return None
    y = year(now); return y if y["all"] >= YEAR_MIN and int(settings().get("year_shown", 0)) < y["year"] else None
def year_answered(y): save_setting("year_shown", int(y))
def brag_kinds():
    k = {"video": 0, "audio": 0, "picture": 0}
    for r in history():
        if len(r) > 1 and r[1] in k: k[r[1]] += 1
    return k

# (title, line) for each update: at most 5, at most 2 jokes; empty = no sheet
WHATS_NEW = [("Phones and computers, one count", "The love tracker in the i menu now adds everyone together."),
             ("Made for your Status", "Click the little plane on a video or song. TIK finds the best 40 seconds, and OWO dances along."),
             ("Share in one paste", "Click the plane, pick what to send, then press Ctrl + V in any chat."),
             ("Bring a friend", "Share now has a code to scan. Friend sitting next to you? No excuses left."),
             ("Your year in TIK", "Ten saves or more this year? Your lab has a card for you, ready to share.")]
def whats_new(version):
    """after an update only (never on a first install): the new version's notes, once"""
    s = settings(); seen = s.get("whatsnew_seen")
    save_setting("whatsnew_seen", version)
    return WHATS_NEW if WHATS_NEW and seen and seen != version else []


def _fail(code, msg): _job.update(state="fail", code=code, msg=msg)
def _done_cancel(): _job.update(state="idle", pct=0, msg="")
