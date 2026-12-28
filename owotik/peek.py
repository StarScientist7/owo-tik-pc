"""PREVIEW: hear the song / watch the video (about 480p, normal sound) before spending data on the whole thing.
A tiny server only this computer can reach. Its inner side (v, a) fetches from the site in small pieces and stays about 25 s ahead of
what is playing: whatever isn't watched isn't paid for. Its outer side (play) lets ffmpeg join picture and sound, untouched, into one
plain stream for the page; a jump is simply a new stream from that spot, so picture and sound can never drift apart."""
import http.client, http.server, json, os, re, secrets, select, socket, subprocess, threading, time, urllib.error, urllib.parse, urllib.request
import engine
from core import NOWIN

PIECE = 1 << 20                      # one endless request gets slowed down by YouTube
HEAD = 64 * 1024                     # always allowed: a file's own table of contents, wherever the player looks for it
AHEAD = 25                           # seconds
KEEP = 20 * 60                       # the links are good for longer, but the details behind them are kept this long
KEY = secrets.token_urlsafe(16)      # nobody else on this computer's browser can guess the address
OTHER = {"video": "audio", "audio": "video"}
_peeks, _open, _srv, _lock, _turns = {}, {}, [None], threading.Lock(), {}


# ------------------------------------------------------------ which links to play, out of the details a check already fetched
def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _cookies(raw):
    attrs = {"domain", "path", "expires", "max-age", "secure", "httponly", "samesite"}
    out = []
    for c in (raw or "").split(";"):
        k, eq, v = c.strip().partition("=")
        if eq and k.strip().lower() not in attrs: out.append(k.strip() + "=" + v.strip().strip('"'))
    return "; ".join(out)


def _stream(f):
    h = {str(k): str(v) for k, v in (f.get("http_headers") or {}).items() if k.lower() not in ("range", "accept-encoding", "host")}
    ck = _cookies(f.get("cookies"))
    if ck: h["Cookie"] = ck
    ext, song = (f.get("ext") or "mp4").lower(), not _has(f, "vcodec")
    kind = {"m4a": "audio/mp4", "mp3": "audio/mpeg", "webm": "audio/webm" if song else "video/webm", "ogg": "audio/ogg", "opus": "audio/ogg"}.get(ext, "video/mp4")
    return {"url": f["url"], "headers": h, "size": int(_num(f.get("filesize")) or -1), "type": kind, "head": b""}


def _has(f, w): return f.get(w) not in (None, "", "none")


def pick(d, kind):
    """(picture, sound); picture None for a song, sound None when one link carries both"""
    al = [f for f in d.get("formats") or [] if str(f.get("url", "")).startswith("https://") and f.get("protocol") == "https"]
    def side(f): return min(_num(f.get("height")) or 0, _num(f.get("width")) or 9999)       # a tall clip's 480p is its width
    def tbr(f, other): return _num(f.get("tbr")) or other
    songs = [f for f in al if _has(f, "acodec") and not _has(f, "vcodec")]
    fit = [f for f in songs if tbr(f, 999) <= 140]                                          # the best up to ~140 kbps, m4a first
    song = max(fit, key=lambda f: (tbr(f, 0) >= 90, f.get("ext") == "m4a", tbr(f, 0))) if fit else min(songs, key=lambda f: tbr(f, 9999)) if songs else None
    if kind == "audio":
        s = song or min((f for f in al if _has(f, "acodec")), key=side, default=None)
        return None, s and _stream(s)
    vids = [f for f in al if _has(f, "vcodec") and not str(f["vcodec"]).startswith("av01") and side(f) > 0 and (_has(f, "acodec") or song)]
    fit = [f for f in vids if side(f) <= 480]                                               # the biggest up to 480p, H.264 first
    v = max(fit, key=lambda f: (side(f), str(f["vcodec"]).startswith("avc"))) if fit else min(vids, key=side, default=None)
    if not v: return None, None
    return _stream(v), None if _has(v, "acodec") else _stream(song)


def look(kind, url, job, fresh=False):
    """one at a time per link: switched to Audio while Video was still loading? wait for that answer, it has both"""
    with _lock: turn = _turns.setdefault(url, threading.Lock())
    with turn: return None if engine.stopped(job) else _look(kind, url, job, fresh)


def _keep(kind, url, r, at):
    """remember the links of one kind. Video and Audio play the same sound: one record, so what was already fetched of it is used again"""
    with open(engine._info_file(url), encoding="utf-8") as f: pic, snd = pick(json.load(f), kind)
    o = _peeks.get((OTHER[kind], url)); s = o and o["snd"]
    if s and snd and s["url"] == snd["url"]: snd = s
    p = _peeks[(kind, url)] = {"at": at, "info": r, "pic": pic, "snd": snd}
    return p


def _ahead(kind, url, o):
    """while Video plays, get Audio's details ready (and the other way round), so switching starts at once. Costs no data: the site isn't asked"""
    try:
        if o["shut"].wait(2.5): return                                  # let this one start first
        with _lock: turn = _turns.setdefault(url, threading.Lock())
        with turn:
            p = _peeks.get((OTHER[kind], url)); mine = _peeks.get((kind, url))
            if not mine or o["shut"].is_set() or p and time.time() - p["at"] <= KEEP: return
            r = engine.probe(OTHER[kind], engine.BEST, url, reuse=True, ask=False)
            if "error" not in r: _keep(OTHER[kind], url, r, mine["at"])
    except Exception as e: print("preview, the other kind:", repr(e))   # then the switch asks for itself, as before


def _look(kind, url, job, fresh):
    """{base, picture, sound, + the details of the real download} or {error} ; None = closed while still asking"""
    k = (kind, url); p = _peeks.get(k)
    if fresh or not p or time.time() - p["at"] > KEEP or not engine._fresh_info(url):
        _peeks.pop(k, None)
        if fresh:
            _peeks.pop((OTHER[kind], url), None)                        # its links are the same dead ones
            try: os.remove(engine._info_file(url))
            except OSError: pass
        try: r = engine.probe(kind, engine.BEST, url, job=job, reuse=not fresh)
        except Exception as e: print("preview:", repr(e)); r = {"error": engine.why("timed out", url)[1], "code": "net"}
        if engine.stopped(job): return None
        if "error" in r: return r
        try: p = _keep(kind, url, r, time.time())
        except (OSError, ValueError, KeyError, TypeError) as e: print("preview:", repr(e)); p = _peeks[k] = {"at": time.time(), "info": r, "pic": None, "snd": None}
    out = dict(p["info"], picture=bool(p["pic"]), sound=bool(p["snd"]))
    if p["pic"] or p["snd"]:
        i = secrets.token_urlsafe(9)
        _open[i] = {"v": p["pic"], "a": p["snd"], "secs": p["info"].get("secs") or 0, "t": 0.0, "ahead": AHEAD, "bad": False,
                    "got": 0.0, "turn": 0, "ff": None, "lock": threading.Lock(), "shut": threading.Event()}
        out["base"] = f"http://127.0.0.1:{_port()}/{KEY}/{i}/"
        threading.Thread(target=_ahead, args=(kind, url, _open[i]), daemon=True).start()
    return out


def close(base):
    """this preview is over: nothing more is fetched for it"""
    o = _open.pop(str(base).rstrip("/").rsplit("/", 1)[-1], None)
    if o: o["shut"].set(); _hush(o)


def _hush(o, new=None):
    """one stream at a time per preview: the one before it stops"""
    with o["lock"]: old, o["ff"] = o["ff"], new
    if old and old.poll() is None:
        try: old.kill()
        except OSError: pass


def _inner(i, w): return f"http://127.0.0.1:{_port()}/{KEY}/{i}/{w}"


def _keyframe(o, i, t):
    """a picture can only start at certain moments: the last one before t"""
    if not o["v"] or t <= 0 or not engine.tool("ffprobe"): return t
    try:
        r = engine.run([engine.tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", f"{t}%+#1", "-show_entries", "packet=pts_time", "-of", "csv=p=0", _inner(i, "v")], timeout=25)
        k = float(r.stdout.split()[0].strip(","))
        return k if 0 <= t - k < 20 and not o["bad"] else t                 # further back than that = it couldn't really look
    except (subprocess.TimeoutExpired, ValueError, IndexError, OSError): return t


# ------------------------------------------------------------ passing it on
class _Left(Exception): pass


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _head(self, code, ctype="text/plain", length=0, extra=()):
        try:
            self.send_response(code)
            for k, v in (("Content-Type", ctype), ("Content-Length", str(length)), ("Access-Control-Allow-Origin", "*"), ("Cache-Control", "no-store"), *extra): self.send_header(k, v)
            self.end_headers()
        except OSError: raise _Left()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); b = u.path.strip("/").split("/")
        o = _open.get(b[1]) if len(b) == 3 and secrets.compare_digest(b[0].encode(), KEY.encode()) else None
        try:
            if not o: return self._head(404)
            if b[2] in ("at", "jump"): return self._at(o, b[1], b[2], urllib.parse.parse_qs(u.query))
            if b[2] == "play": return self._play(o, b[1], urllib.parse.parse_qs(u.query))
            s = o.get(b[2]) if b[2] in ("v", "a") else None
            return self._pass(o, s) if s else self._head(404)
        except (_Left, OSError): self.close_connection = True

    def _at(self, o, i, what, q):
        """the page says where it is, about once a second; the answer says how far it has got and whether the site stopped handing over.
        jump: where a stream for that spot will really start"""
        try: t = o["t"] = max(0.0, float(q.get("t", ["0"])[0]))
        except ValueError: t = o["t"]
        if "hungry" in q: o["ahead"] = min(o["secs"] or 600, int(o["ahead"] * 1.6))            # it ran dry: this one needs a longer run-up
        if what == "jump": _hush(o); o["turn"] += 1; o["got"] = t; t = t if "exact" in q else _keyframe(o, i, t)
        body = json.dumps({"bad": o["bad"], "got": round(o["got"], 1), "from": round(t, 3)}).encode()
        self._head(200, "application/json", len(body)); self.wfile.write(body)

    def _play(self, o, i, q):
        """picture + sound from one spot on, as one stream (nothing is re-made, only joined: next to no work for the computer)"""
        try: t = max(0.0, float(q.get("from", ["0"])[0]))
        except ValueError: t = 0.0
        ff, web = engine.tool("ffmpeg"), all(s["type"].endswith("/webm") for s in (o["v"], o["a"]) if s)
        if not ff: return self._head(501)
        exact = "exact" in q                                                # JUST A PART: they must hear and see the very spot it cuts at
        if exact: web = False
        args = [ff, "-v", "error", "-nostdin"]
        for w in ("v", "a"):
            if o[w]: args += (["-ss", f"{t + (.01 if w == 'v' and not exact else 0):.3f}"] if t > 0 else []) + ["-i", _inner(i, w)]
        args += (["-map", "0:v:0", "-map", "1:a:0"] if o["v"] and o["a"] else ["-map", "0:a:0"] if o["a"] else [])
        # a copied picture can only start at a key frame, up to 5 s early: this small one is made afresh from the spot itself
        args += ["-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-crf", "24", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k"] if exact else ["-c", "copy"]
        args += ["-map_metadata", "-1", "-flush_packets", "1"]
        args += ["-f", "webm"] if web else ["-movflags", "empty_moov+default_base_moof" + ("+frag_keyframe" if o["v"] else ""), "-frag_duration", "500000", "-f", "mp4"]
        p = subprocess.Popen(args + ["pipe:1"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
        _hush(o, p)
        if o["shut"].is_set(): _hush(o)
        self.close_connection = True                                        # no length: it ends when it ends
        try:
            self.send_response(200); self.send_header("Content-Type", ("video/" if o["v"] else "audio/") + ("webm" if web else "mp4"))
            self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Cache-Control", "no-store"); self.send_header("Accept-Ranges", "none"); self.send_header("Connection", "close"); self.end_headers()
            while True:
                c = p.stdout.read1(65536)
                if not c: break
                self.wfile.write(c)
        except OSError: pass
        finally:
            p.stdout.close()
            if p.poll() is None: p.kill()
            p.wait()

    def _gone(self):
        """has the page hung up (closed, or jumped somewhere else)?"""
        try: return bool(select.select([self.connection], [], [], 0)[0]) and not self.connection.recv(1, socket.MSG_PEEK)
        except (OSError, ValueError): return True

    def _pass(self, o, s):
        size, a, z = s["size"], 0, s["size"] - 1
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if size <= 0: return self._plain(o, s)
        if m and m.group(1): a = int(m.group(1)); z = min(z, int(m.group(2))) if m.group(2) else z
        elif m and m.group(2): a = max(0, size - int(m.group(2)))
        if a > z: return self._head(416, extra=(("Content-Range", f"bytes */{size}"),))
        pos, began, tries, turn = a, False, 0, o["turn"]
        rate = size / o["secs"] if o["secs"] else 0
        step = max(128 * 1024, int(rate * 5))
        def head():
            self._head(206 if m else 200, s["type"], z - a + 1, (("Accept-Ranges", "bytes"),) + ((("Content-Range", f"bytes {a}-{z}/{size}"),) if m else ()))
        if a < len(s["head"]):                                              # the opening part was fetched already: a jump needs it again
            head(); began = True; c = s["head"][a:z + 1]; self.wfile.write(c); pos += len(c)
            if o["t"] > 0: o["shut"].wait(.15)
            if self._gone(): return
        while pos <= z and not o["shut"].is_set():
            lim = int(rate * (o["t"] + o["ahead"])) + HEAD if rate else size
            if a > lim: lim = a + HEAD
            if lim - pos < min(step, z - pos + 1) and pos > a:                          # far enough ahead
                if self._gone(): return
                o["shut"].wait(.2); continue
            try:
                req = urllib.request.Request(s["url"], headers=dict(s["headers"], Range=f"bytes={pos}-{min(z, pos + PIECE - 1, lim)}"))
                with urllib.request.urlopen(req, timeout=7) as up:
                    if up.status != 206 and pos: raise OSError("no pieces from this site")
                    if not began: head(); began = True
                    while pos <= z and not o["shut"].is_set():
                        c = up.read(65536)
                        if not c: break
                        c = c[:z - pos + 1]
                        if pos == len(s["head"]) < 2 * HEAD: s["head"] += c
                        try: self.wfile.write(c)
                        except OSError: raise _Left()
                        pos += len(c); tries = 0
                        if rate and s is (o["a"] or o["v"]) and turn == o["turn"]: o["got"] = max(o["got"], min(o["secs"], pos / rate))
            except urllib.error.HTTPError as e:                             # the links stopped working: the page asks for new ones
                print("preview: the site said", e.code, "at", req.get_header("Range"), "of", size)
                if tries >= (3 if e.code >= 500 or e.code == 429 else 1): o["bad"] = True; break
                tries += 1; o["shut"].wait(1)
            except (OSError, http.client.HTTPException) as e:               # the Wi-Fi blinked: carry on from the same spot
                tries += 1
                if tries > 8: print("preview:", repr(e)); o["bad"] = True; break
                if self._gone(): return
                o["shut"].wait(min(4, tries))
        if pos <= z:
            self.close_connection = True
            if not began: self._head(502)

    def _plain(self, o, s):
        """size unknown: one plain request, handed over as it comes"""
        h = dict(s["headers"]); r = self.headers.get("Range")
        if r: h["Range"] = r
        try:
            with urllib.request.urlopen(urllib.request.Request(s["url"], headers=h), timeout=20) as up:
                n = up.headers.get("Content-Length"); cr = up.headers.get("Content-Range")
                if not n: self.close_connection = True
                self.send_response(up.status); self.send_header("Content-Type", s["type"]); self.send_header("Access-Control-Allow-Origin", "*")
                if n: self.send_header("Content-Length", n)
                if cr: self.send_header("Content-Range", cr); self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                while not o["shut"].is_set():
                    c = up.read(65536)
                    if not c: return
                    self.wfile.write(c)
                self.close_connection = True
        except (urllib.error.URLError, http.client.HTTPException) as e:
            print("preview:", repr(e)); o["bad"] = True; self.close_connection = True


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True; request_queue_size = 64
    def handle_error(self, request, client_address): pass


def _port():
    with _lock:
        if not _srv[0]:
            _srv[0] = _Server(("127.0.0.1", 0), _Handler)
            threading.Thread(target=_srv[0].serve_forever, daemon=True).start()
        return _srv[0].server_port
