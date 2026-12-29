"""STATUS CLIPS (the phone's SongCard.kt): the best 40 seconds of a saved video or song, with OWO dancing to its own beat. Made on this
computer, no internet. The page draws OWO (he lives there, ears and all) and hands his pictures over; ffmpeg lays them over the video,
or over a turning record for a song. The original file is never touched."""
import array, base64, http.server, json, operator, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.parse
from core import DATA, NOWIN, folder
import engine, mark

SECS, FPS, SR, LOOK = 40.0, 24, 11025, 600             # the first 10 minutes are enough to find the chorus
W, H = 720, 1280                                       # a song's card
DIR = os.path.join(DATA, "clips")
_live = {}
_lock = threading.Lock()


class Job:
    def __init__(self, path, kind):
        self.id, self.path, self.kind, self.stop, self.pct, self.left, self.out, self.procs = secrets.token_hex(8), path, kind, False, 0.0, {}, None, []; self.got, self.pack = 0, None
        self.dir = os.path.join(DIR, self.id); os.makedirs(self.dir)
    def at(self, *n): return os.path.join(self.dir, *n)


def _run(j, args, tick=None, raw=False):
    """runs ffmpeg inside the job's own folder; a cancel stops it at once. raw = give back what it prints"""
    with _lock:
        if j.stop: return None
        with open(j.at("said.txt"), "wb") as said: p = subprocess.Popen([engine.tool("ffmpeg"), "-y", "-v", "error", "-nostdin"] + ([] if raw else ["-nostats", "-progress", "pipe:1"]) + args, cwd=j.dir, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=said, creationflags=NOWIN)
        j.procs.append(p)
    if raw: out = p.stdout.read()
    else:
        out = True
        for line in p.stdout:
            if tick and line.startswith(b"out_time_us="):
                try: tick(int(line[12:]) / 1e6)
                except ValueError: pass
    p.stdout.close(); p.wait(); j.procs.remove(p)
    if j.stop or p.returncode:
        if not j.stop:
            with open(j.at("said.txt"), errors="replace") as said: print("clip:", said.read()[-600:])
        return None
    return out


def _probe(path):
    r = engine.run([engine.tool("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,avg_frame_rate:stream_disposition=attached_pic:format=duration:format_tags=artist", "-of", "json", path], timeout=60)
    try: d = json.loads(r.stdout)
    except ValueError: return None
    s = d.get("streams", []); fm = d.get("format", {}); v = [x for x in s if x.get("codec_type") == "video"]
    try: a, b = (v[0]["avg_frame_rate"].split("/") if v else (0, 1)); fps = int(a) / int(b)
    except (KeyError, ValueError, ZeroDivisionError): fps = 0
    try: secs = float(fm.get("duration") or 0)
    except ValueError: secs = 0
    return {"secs": secs, "sound": any(x.get("codec_type") == "audio" for x in s), "pic": bool(v), "fps": fps, "who": (fm.get("tags") or {}).get("artist", "")}


def can(path, kind):
    """long enough for a clip, and something to show or hear in it"""
    if kind not in ("video", "audio") or not engine.tool("ffmpeg") or not engine.tool("ffprobe"): return False
    i = _probe(path); return bool(i and i["secs"] >= 3 and (i["sound"] if kind == "audio" else i["pic"]))


def best(pcm, secs):
    """where the loudest secs seconds start (the first of equals), on a half second"""
    step = SR // 2; n, w = len(pcm) // step, int(secs * 2)
    if n <= w: return 0.0
    e = [sum(map(operator.mul, c, c)) for c in (pcm[i * step:(i + 1) * step] for i in range(n))]
    now = top = sum(e[:w]); at = 0
    for i in range(w, n):
        now += e[i] - e[i - w]
        if now > top * 1.001: top, at = now, i - w + 1
    return at / 2


def start(path, kind):
    """listens to it and picks the part. Gives the page what it needs to let OWO dance; None = this one can't be a clip"""
    for n in os.listdir(DIR) if os.path.isdir(DIR) else []:
        if n not in _live: shutil.rmtree(os.path.join(DIR, n), ignore_errors=True)                 # left behind when TIK was closed midway
    for o in list(_live.values()): stop(o.id)                                                       # one at a time
    j = Job(path, kind); _live[j.id] = j; r = None
    try: r = _start(j)
    except Exception as e: print("clip:", repr(e))
    if not r: stop(j.id)
    return r


def _start(j):
    i = _probe(j.path)
    if not i or i["secs"] < 3 or (j.kind == "audio" and not i["sound"]): return None
    pcm = array.array("h")
    if i["sound"]:
        raw = _run(j, ["-t", str(LOOK), "-i", j.path, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], raw=True)
        if j.stop: return None
        if raw: pcm.frombytes(raw[:len(raw) // 2 * 2])
        if sys.byteorder == "big": pcm.byteswap()
    loud = len(pcm) > SR and max(max(pcm), -min(pcm)) > 60; r = {"id": j.id, "kind": j.kind, "fps": FPS, "who": i["who"], "pcm": ""}
    if j.kind == "audio":
        j.secs = min(SECS, len(pcm) / SR)
        if j.secs < 3: return None
        j.at0 = best(pcm, j.secs)
        c = _run(j, ["-i", j.path, "-map", "0:v:0", "-frames:v", "1", "-vf", "scale='min(960,iw)':-2", "-c:v", "mjpeg", "-q:v", "3", "-f", "image2pipe", "-"], raw=True) if i["pic"] else None
        if c: r["cover"] = "data:image/jpeg;base64," + base64.b64encode(c).decode()
        r.update(w=W, h=H, cw=420, ch=556)
    else:
        m = mark._info(j.path)
        if not m or m["w"] < 64 or m["h"] < 64: return None
        z = min(1, 720 / min(m["w"], m["h"]), 1280 / max(m["w"], m["h"])); w, h = int(m["w"] * z / 2) * 2, int(m["h"] * z / 2) * 2
        dur = i["secs"]; j.secs = min(SECS, dur); clear = dur >= j.secs + 6.4                       # room to stay out of the 3 seconds at each end that already carry OWO's mark
        a = best(pcm, j.secs) if loud else (dur - j.secs) / 2
        j.at0 = min(max(a, 3.2), dur - j.secs - 3.2) if clear else min(max(a, 0), dur - j.secs)
        j.marked = mark.on() and (clear or dur > mark.MAX_SECS); j.w, j.h, j.fps, j.sound = w, h, i["fps"], i["sound"]
        body = min(w, h) * .066; floor = h * .84 if h > w * 1.6 else h - body * .3                  # tall ones fill the Status screen, and WhatsApp writes the caption over the bottom
        sh = min(h, int(body * 8.4) // 2 * 2); j.top = min(max(int(floor + body * .3 - sh), 0), h - sh) // 2 * 2; j.win = min(w, int(body * 6.4) // 2 * 2)
        r.update(w=w, h=h, body=body, floor=floor - j.top, cw=j.win, ch=sh)
    j.n = int(j.secs * FPS); r.update(secs=j.secs, at=j.at0, n=j.n)
    if loud:                                                                                       # OWO's ears warm up on the 12 seconds before, so he's on the beat from the first picture
        a = max(0, int((j.at0 - 12) * SR)); r["pcm"] = base64.b64encode(pcm[a:int((j.at0 + j.secs + 1) * SR)].tobytes()).decode(); r["pcm_at"] = a / SR
    j.cw, j.ch = r["cw"], r["ch"]; r["to"] = f"http://127.0.0.1:{_port()}/{j.id}"; j.pct = .06; return r


def _png(u):
    b = base64.b64decode(str(u).split(",", 1)[-1]); return b if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) < 8 << 20 else None


def put(id, name, pic):
    """the pieces of a song's card that the page draws once"""
    j = _live.get(id); b = _png(pic) if j and name in ("back", "label", "bar", "edge") else None
    if not b: return False
    with open(j.at(name + ".png"), "wb") as f: f.write(b)
    return True


def _frames(j, first, lefts, read, size):
    """OWO, some pictures of raw pixels straight from the page, packed by ffmpeg while he's still dancing"""
    one = j.cw * j.ch * 4; k = size // one
    if j.stop or not k or size % one or first != j.got or first + k > j.n or (lefts and len(lefts) != k): return False
    if not j.pack:
        with _lock:
            if j.stop: return False
            with open(j.at("pack.txt"), "wb") as said: j.pack = subprocess.Popen([engine.tool("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{j.cw}x{j.ch}", "-r", str(FPS), "-i", "pipe:0", "-c:v", "qtrle", "-pix_fmt", "argb", "owo.mov"],
                                                                                 cwd=j.dir, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=said, creationflags=NOWIN)
            j.procs.append(j.pack)
    while size > 0:
        b = read(min(size, 1 << 18))
        if not b: return False
        j.pack.stdin.write(b); size -= len(b)
    j.left.update((first + i, x) for i, x in enumerate(lefts)); j.got = first + k; j.pct = .06 + .44 * j.got / j.n; return True


def film(id):
    """puts it together; the address to watch it at, or None"""
    j = _live.get(id)
    if not j or j.stop or not j.pack or j.got != j.n: return None
    out = j.at("clip.mp4")
    try:
        j.pack.stdin.close()
        if j.pack.wait(60): return None
        ok = (_song if j.kind == "audio" else _video)(j, out) and not j.stop and os.path.getsize(out) > 10000
        if ok: j.out, j.pct = out, 1.0; return f"http://127.0.0.1:{_port()}/{j.id}"
    except Exception as e: print("clip:", repr(e))
    return None


def _tick(j): return lambda t: setattr(j, "pct", max(j.pct, min(.99, .5 + .5 * t / j.secs)))
X264 = ["-c:v", "libx264", "-preset", "superfast", "-crf", "23", "-maxrate", "3M", "-bufsize", "6M", "-pix_fmt", "yuv420p"]
def _end(j, soft, out): return ["-map_metadata", "-1", "-af", f"afade=t=in:d={soft / 3:.2f},afade=t=out:st={j.secs - soft:.3f}:d={soft}", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart", "-t", f"{j.secs:.3f}", out]


def _song(j, out):
    hold = lambda k, f: f"[{k}:v]format={f},loop=-1:1,setpts=N/{FPS}/TB"                           # read once, shown for as long as the song plays
    g = (f"{hold(0, 'yuv420p')}[k];{hold(1, 'rgba')},rotate=a=t*200*PI/180:c=none,format=yuva420p[l];"      # 33 turns a minute, like the real thing
         f"{hold(3, 'yuva420p')}[r];{hold(4, 'yuva420p')}[e];[k][l]overlay=360-w/2:430-h/2[a];[a][2:v]overlay=300:380:eof_action=repeat[b];"
         f"[b][r]overlay=x='60-w+w*t/{j.secs:.3f}':y=1096[c];[c][e]overlay=0:1090[v]")              # the line fills up from behind the edge
    return _run(j, ["-i", "back.png", "-i", "label.png", "-i", "owo.mov", "-i", "bar.png", "-i", "edge.png", "-ss", f"{j.at0:.3f}", "-t", f"{j.secs:.3f}", "-i", j.path,
                "-filter_complex", g, "-map", "[v]", "-map", "5:a:0"] + X264 + ["-r", str(FPS)] + _end(j, 1.2, out), _tick(j))


def _video(j, out):
    with open(j.at("walk.txt"), "w") as f:                                                         # where his little picture sits, whenever that changes
        was = None
        for n in range(j.n):
            x = j.left.get(n, was or 0)
            if x != was: f.write(f"{max(0, n / FPS - .002):.4f} overlay@owo x {x};\n"); was = x
    g = f"[0:v]{'fps=30,' if j.fps > 31 else ''}scale={j.w}:{j.h}:flags=bilinear,setsar=1,format=yuv420p,sendcmd=f=walk.txt[v];[v][1:v]overlay@owo=x={j.left.get(0, 0)}:y={j.top}:eof_action=repeat:format=yuv420[a]"; end = "[a]"
    pics = ["-i", "owo.mov"]
    if j.marked:
        os.makedirs(j.at("m"), exist_ok=True); late = mark.frames(j.w, j.at("m"), j.secs, mark._dark_for(engine.tool("ffmpeg"), j.path, j.secs, j.at0))[2]
        pics += ["-framerate", str(mark.FPS), "-i", "m/f%03d.png"]; corner = "overlay=main_w-overlay_w:0:eof_action=repeat:format=yuv420"
        if late is None: g += f";[a][2:v]{corner}[b]"; end = "[b]"
        else: pics += ["-framerate", str(mark.FPS), "-itsoffset", f"{late:.3f}", "-i", "m/o%03d.png"]; g += f";[a][2:v]{corner}:enable='lt(t,{late:.3f})'[b];[b][3:v]{corner}:enable='gte(t,{late:.3f})'[c]"; end = "[c]"
    return _run(j, ["-ss", f"{j.at0:.3f}", "-t", f"{j.secs:.3f}", "-i", j.path] + pics + ["-filter_complex", g, "-map", end] + (["-map", "0:a:0"] if j.sound else []) + X264 + _end(j, .8, out), _tick(j))


def pct(id): j = _live.get(id); return j.pct if j else 0


def keep(id):
    """they want it: into the Videos folder, under a name of its own; the path, or None"""
    j = _live.get(id)
    if not j or not j.out: return None
    d = folder("video"); os.makedirs(d, exist_ok=True); base = f"OWO-TIK-{'song' if j.kind == 'audio' else 'video'}-{time.strftime('%H%M%S')}"; n = 1
    while os.path.exists(to := os.path.join(d, base + (f"-{n}" if n > 1 else "") + ".mp4")): n += 1
    shutil.copyfile(j.out, to + ".owo-part"); os.replace(to + ".owo-part", to); return to


def stop(id):
    j = _live.get(id)
    if not j: return
    with _lock: j.stop = True; ps = list(j.procs)
    for p in ps: p.kill()
    def tidy():
        for p in ps:
            try: p.wait(5)
            except subprocess.TimeoutExpired: pass
        time.sleep(.2); shutil.rmtree(j.dir, ignore_errors=True); _live.pop(id, None)
    threading.Thread(target=tidy, daemon=True).start()


def close():
    """TIK is closing: nothing goes on working, nothing stays behind"""
    ps = []
    for j in list(_live.values()):
        with _lock: j.stop = True; ps += j.procs
    for p in ps: p.kill()
    for p in ps:
        try: p.wait(3)
        except subprocess.TimeoutExpired: pass
    for j in list(_live.values()): shutil.rmtree(j.dir, ignore_errors=True)


# ------------------------------------------------------------ the finished clip, for the page's own player (this computer only, and only with the job's secret name)
class _Show(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_POST(self):
        p, _, q = self.path.partition("?"); j = _live.get(p.strip("/")); ok = False
        try:
            a = urllib.parse.parse_qs(q); n = int(self.headers.get("Content-Length") or 0)
            ok = bool(j) and 0 < n < 64 << 20 and _frames(j, int(a["at"][0]), [int(x) for x in a["x"][0].split(",")] if "x" in a else [], self.rfile.read, n)
        except (OSError, ValueError, KeyError, IndexError): pass
        try: self.send_response(200 if ok else 409); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Content-Length", "0"); self.end_headers()
        except OSError: ok = False
        if not ok: self.close_connection = True
    def do_GET(self):
        j = _live.get(self.path.strip("/").split("?")[0])
        if not j or not j.out: self.send_error(404); return
        try:
            with open(j.out, "rb") as f:
                n = os.fstat(f.fileno()).st_size; m = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or ""); a = int(m[1]) if m else 0; b = min(n - 1, int(m[2]) if m and m[2] else n - 1)
                if a > b: self.send_error(416); return
                self.send_response(206 if m else 200); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(b - a + 1)); self.send_header("Cache-Control", "no-store")
                if m: self.send_header("Content-Range", f"bytes {a}-{b}/{n}")
                self.end_headers(); f.seek(a); left = b - a + 1
                while left > 0 and (d := f.read(min(left, 1 << 16))): self.wfile.write(d); left -= len(d)
        except OSError: self.close_connection = True
class _Quiet(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass
_srv = [None]
def _port():
    with _lock:
        if not _srv[0]: _srv[0] = _Quiet(("127.0.0.1", 0), _Show); threading.Thread(target=_srv[0].serve_forever, daemon=True).start()
        return _srv[0].server_port
