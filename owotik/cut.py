"""JUST A PART (the phone app's Cut.kt): cuts exactly where they asked, without re-making the whole piece.
A video can only be copied from a key frame, and those sit up to 5 seconds apart. So the bit from the asked start up to the next key
frame is made fresh, everything after it is copied untouched, and the two are joined. A source is a file, or a Door to a file that is
still on the internet: then only the piece's own bytes travel."""
import http.client, http.server, math, os, re, secrets, socket, subprocess, threading, time, urllib.error, urllib.request
from core import NOWIN

TICKS = "90000"
def _s(x): return f"{x:.6f}"
def _clock(s): s = int(s); return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


class Part:
    """a piece, in seconds; last = it runs to the very end (sites round the length, so take whatever is left)"""
    def __init__(self, start, stop, last=False):
        self.start, self.stop, self.last = max(0.0, round(float(start), 1)), round(float(stop), 1), bool(last)
        if not self.stop - self.start >= 0.5: raise ValueError("not a part")
    @property
    def secs(self): return self.stop - self.start + (1.5 if self.last else 0)
    @property
    def said(self): return _clock(self.start) + "–" + _clock(self.stop)                 # "1:20–2:05", for people
    @property
    def filed(self): return " (" + self.said.replace(":", ".").replace("–", "-") + ")"   # for a file name, where ":" isn't allowed
    @property
    def key(self): return f"#{round(self.start * 1000)}-{round(self.stop * 1000)}"       # so a piece is never taken for the whole thing on the shelf


def _ff():
    from engine import tool
    return tool("ffmpeg")


def run(stop, *a, keep=None):
    """one ffmpeg job; True = it worked. keep = a list that gets its plain output, line by line"""
    p = subprocess.Popen([_ff(), "-y", "-nostdin", "-v", "error", *a], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if keep is not None else subprocess.DEVNULL,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    over = threading.Event()
    def watch():
        while not over.wait(.2):
            if stop():
                try: p.kill()
                except OSError: pass
                return
    threading.Thread(target=watch, daemon=True).start()
    try: out, err = p.communicate()
    finally: over.set()
    if keep is not None: keep += (out or "").splitlines()
    if p.returncode != 0 and not stop(): print("cut, ffmpeg:", (err or "")[-400:].strip(), flush=True)
    return p.returncode == 0 and not stop()


def _big(f, n=256): return os.path.isfile(f) and os.path.getsize(f) > n


def sound(a, at, length, out, stop):
    """the piece of a sound as it is; steps are 20-odd ms long"""
    return run(stop, "-ss", _s(at), "-t", _s(length), "-i", a, "-map", "0:a:0", "-vn", "-c", "copy", out) and _big(out)


def song(a, p, out, stop):
    """straight to MP3, starting on the exact spot: some sound files can only be COPIED from a point up to 5 s earlier"""
    return run(stop, "-ss", _s(p.start), "-t", _s(p.secs), "-i", a, "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-c:a", "libmp3lame", "-q:a", "0", out) and _big(out, 2048)


def mp3(f, p, out, stop):
    """a finished MP3, cut with its cover and tags kept"""
    return run(stop, "-ss", _s(p.start), "-t", _s(p.secs), "-i", f, "-map", "0", "-c", "copy", "-id3v2_version", "3", out) and _big(out)


def _fresh(raw, length, out, rate, stop):
    """sized from the original: free of a limit, a small clip came out seven times bigger. rate = the original's bits a second"""
    import mark
    k = int(min(40000, max(1200, rate / 1000)))
    return run(stop, *(["-t", _s(length)] if length is not None else []), "-i", raw, "-map", "0:v:0", "-an", "-c:v", "libx264", "-preset", "superfast",
               "-b:v", f"{k}k", "-maxrate", f"{k * 3 // 2}k", "-bufsize", f"{k * 2}k", "-pix_fmt", "yuv420p", "-enc_time_base", "1:" + TICKS, *mark._as_is(_ff()),
               "-bsf:v", "h264_mp4toannexb,dump_extra=freq=keyframe", "-video_track_timescale", TICKS, out)


def _look(raw, stop):
    """(is it H.264, pixels, seconds from the asked start to the first clean key frame or None, how long before the start the copy begins)"""
    rows = []
    if not run(stop, "-i", raw, "-map", "0:v:0", "-c", "copy", "-f", "framecrc", "-", keep=rows): return None
    h264, pixels, tb, first, key, leans, n = False, 0, float(TICKS), None, None, False, 0
    for l in rows:
        if l.startswith("#"):
            w = l.partition(": ")[2].strip()
            if l.startswith("#tb"): x, y = w.split("/"); tb = float(y) / float(x)
            elif l.startswith("#codec_id"): h264 = w == "h264"
            elif l.startswith("#dimensions"): x, y = w.split("x"); pixels = int(x) * int(y)
            continue
        c = [x.strip() for x in l.split(",")]
        if len(c) < 6 or not re.match(r"-?\d+$", c[2]): continue
        pts = int(c[2]); n += 1
        flags = next((int(x[4:], 16) for x in c if x.startswith("F=0x")), None)
        if first is None: first = pts
        if key is None:
            if (flags is None or flags & 1) and pts >= -tb * .0005: key = pts
        elif pts < key: leans = True                                       # frames that lean on what came before: not a clean start
    if not n: return None
    return h264, pixels, None if key is None or leans else math.ceil(max(0, key) * 1e6 / tb) / 1e6, max(0.0, -(first or 0) / tb)


def video(v, a, p, d, out, stop, progress=lambda f: None):
    """picture v + sound a (the same source is fine) -> out (.mp4); d = a folder of its own for the pieces. False = it couldn't be cut"""
    import mark
    at, length, f, ok = p.start, p.secs, lambda n: os.path.join(d, n), {}
    raw, snd = f("cut-v.mp4"), f("cut-a.mp4")
    def pic_(): ok["v"] = run(stop, "-ss", _s(at), "-t", _s(length), "-i", v, "-map", "0:v:0", "-c", "copy", "-video_track_timescale", TICKS, raw)
    def snd_(): ok["a"] = sound(a, at, length, snd, stop)
    jobs = [threading.Thread(target=t, daemon=True) for t in (pic_, snd_)]
    for j in jobs: j.start()
    for j in jobs: j.join()
    progress(.6)
    if not ok.get("v") or stop(): return False
    if not ok.get("a") and a != v: return False                             # the sound was there, so don't save a silent video
    m = _look(raw, stop)
    if not m: return False
    h264, pixels, key, early = m; t0 = time.time(); how = "copied"
    bits = os.path.getsize(raw) * 8 / max(.5, length + early)
    if not h264 and pixels > 1920 * 1088:
        # 4K in another format would take minutes to make afresh: keep it untouched and start at the key frame, a moment early
        pic = f("cut-e.mp4"); how = f"kept whole, {early:.2f} s early"
        if not run(stop, "-ignore_editlist", "1", "-i", raw, "-map", "0:v:0", "-c", "copy", "-avoid_negative_ts", "make_zero", "-video_track_timescale", TICKS, pic): return False
        if ok["a"] and early > .01: ok["a"] = sound(a, max(0.0, at - early), length + early, snd, stop)
    elif key is None or not h264 or (mark._info(raw) or {}).get("rot"):      # a "turn me" tag: a joined file can't carry two kinds
        pic = f("cut-w.mp4"); how = "made afresh"
        if not _fresh(raw, None, pic, bits * (1.5 if h264 else 2), stop): return False
    else:
        rows = ["ffconcat version 1.0"]
        if key > .002:
            if not _fresh(raw, key - .002, f("cut-1.mp4"), bits * 1.5, stop): return False
            rows += ["file cut-1.mp4", "duration " + _s(key)]
        if not run(stop, "-ss", _s(key + .000001), "-i", raw, "-map", "0:v:0", "-c", "copy", "-bsf:v", "h264_mp4toannexb,dump_extra=freq=keyframe",
                   "-video_track_timescale", TICKS, f("cut-2.mp4")): return False
        with open(f("cut.txt"), "w") as l: l.write("\n".join(rows + ["file cut-2.mp4"]) + "\n")
        pic = f("cut-j.mp4")
        if not run(stop, "-f", "concat", "-safe", "0", "-i", f("cut.txt"), "-map", "0:v:0", "-c", "copy", "-video_track_timescale", TICKS, pic): return False
    progress(.9)
    done = run(stop, "-i", pic, *(["-i", snd, "-map", "0:v:0", "-map", "1:a:0"] if ok["a"] else []), "-c", "copy", "-movflags", "+faststart", out)
    print(f"cut {p.said}: key at {key}, h264 {h264}, {how}, sound {ok['a']}, {time.time() - t0:.1f} s, ok {done}", flush=True)
    return done and _big(out, 1024)


class Door:
    """a door on this computer only (127.0.0.1, with a secret in its address) to one file on the internet. ffmpeg jumps around in it and
    TIK fetches just those bytes, half a MB at a time, with the site's own headers"""
    def __init__(self, link, headers, size, stop, got=lambda n: None):
        self.link, self.size, self.stop, self.got = link, size, stop, got
        self.headers = {k: v for k, v in headers.items() if k.lower() not in ("range", "accept-encoding", "host")}
        self.refused, self.sum, self.shut = 0, 0, False                      # refused: what the site said (403 = a dead link)
        door, word = self, secrets.token_urlsafe(16)
        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def do_GET(self):
                self.close_connection = True
                if self.path != "/" + word: return self.send_error(404)
                try: door._serve(self)
                except OSError: pass                                          # ffmpeg jumped somewhere else
        class S(http.server.ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, *a): pass
        self.srv = S(("127.0.0.1", 0), H); self.url = f"http://127.0.0.1:{self.srv.server_port}/{word}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def _open(self, at, to, step):
        """the site's answer for the next bytes, or None once it refuses. The Wi-Fi blinked = wait a little and ask again"""
        tries = 0
        while True:
            try:
                r = urllib.request.urlopen(urllib.request.Request(self.link, headers=dict(self.headers, Range=f"bytes={at}-{min(at + step, to + 1) - 1}")), timeout=20)
                if r.status == 206 or r.status == 200 and at == 0: return r
                self.refused = r.status; r.close(); return None
            except urllib.error.HTTPError as e: self.refused = e.code; return None
            except (OSError, http.client.HTTPException):
                tries += 1
                if self.stop() or self.shut or tries > 12: raise OSError("no internet")
                time.sleep(min(5, .4 * (tries + 1)))

    def _serve(self, h):
        h.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 16 * 1024)      # or the computer buys far ahead of what ffmpeg reads
        m = re.match(r"bytes=(\d+)-(\d*)", h.headers.get("Range") or ""); a, z = int(m[1]) if m else 0, min(self.size - 1, int(m[2])) if m and m[2] else self.size - 1
        def head(code, *more):
            h.send_response(code)
            for k, v in (("Content-Type", "application/octet-stream"), ("Accept-Ranges", "bytes"), ("Connection", "close"), *more): h.send_header(k, v)
            h.end_headers()
        if a > z: return head(416, ("Content-Range", f"bytes */{self.size}"), ("Content-Length", "0"))
        r = self._open(a, z, 128 << 10)                                      # ffmpeg often only looks at the start of a file, then jumps: small first
        if not r: return                                                     # refused before a byte went out: ffmpeg sees a closed door
        head(206 if m else 200, ("Content-Length", str(z - a + 1)), *([("Content-Range", f"bytes {a}-{z}/{self.size}")] if m else []))
        pos, bad = a, 0
        while True:
            was, lost = pos, False
            with r:
                while pos <= z:
                    if self.stop() or self.shut: return
                    try: c = r.read(min(32 << 10, z - pos + 1))
                    except (OSError, http.client.HTTPException): lost = True; break
                    if not c: break
                    self.got(len(c)); self.sum += len(c); h.wfile.write(c); pos += len(c)
            if pos > z: return
            # the Wi-Fi went half way: ffmpeg just waits at the door, and the piece carries on from the same byte
            if lost:
                bad = 0 if pos > was else bad + 1
                if bad > 4: return
            elif pos == was: return
            r = self._open(pos, z, 512 << 10)
            if not r: return

    def close(self):
        self.shut = True; print(f"door: {self.sum // 1024} KB of {self.size // 1024}", flush=True)
        try: self.srv.shutdown(); self.srv.server_close()
        except OSError: pass
