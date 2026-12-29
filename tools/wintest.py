"""Windows check of the real work, no window: fetch the downloader, then save a video (with OWO's mark),
an MP3 and a picture with the bundled ffmpeg, and search for a song. Run: python tools/wintest.py"""
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")                 # Windows' own console can't print every sign
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owotik"))
os.environ.setdefault("OWO_LOVE_APP", "owo-test")
import engine, mark
fails = []
def check(name, ok, note=""):
    print(("PASS " if ok else "FAIL ") + name, note, flush=True)
    if not ok: fails.append(name)
engine.refresh(force=True); check("downloader", bool(engine.ytdlp()), engine.ytdlp())
check("ffmpeg", bool(engine.tool("ffmpeg")), engine.tool("ffmpeg"))
print("mark encoders:", mark.encoders())
hits = engine.search("the night we met lord huron"); check("song search", bool(hits), f"{len(hits or [])} results")
# video sites turn GitHub's machines away, so the last link is a clip made here and served from this computer
import functools, http.server, subprocess, tempfile, threading
clips = tempfile.mkdtemp()
subprocess.run([engine.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=30", "-f", "lavfi", "-i", "sine=f=440:d=30", "-c:v", "libx264", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-movflags", "+faststart", os.path.join(clips, "clip.mp4")], check=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):                                                # with byte ranges, like a real site
        f = os.path.join(clips, "clip.mp4"); n = os.path.getsize(f); a, b = 0, n - 1; h = self.headers.get("Range")
        if h: x, y = h.split("=")[1].split("-"); a = int(x); b = min(b, int(y)) if y else b
        self.send_response(206 if h else 200); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(b - a + 1))
        if h: self.send_header("Content-Range", f"bytes {a}-{b}/{n}")
        self.end_headers()
        with open(f, "rb") as s: s.seek(a); self.wfile.write(s.read(b - a + 1))
site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet); site.handle_error = lambda *a: None; threading.Thread(target=site.serve_forever, daemon=True).start()
clip = os.path.join(clips, "marked.mp4"); import shutil; shutil.copy(os.path.join(clips, "clip.mp4"), clip)
print("--- the next line must say 'ends':"); t = time.time(); mark.apply(clip)
check("mark on a clip", mark.TAG in mark._info(clip)["comment"] and len(mark._packets(clip)) == 900, f"{time.time()-t:.1f}s")
# JUST A PART: through the door (only the piece's bytes) and out of a whole file; the clip's key frames are 2 s apart, so 3.3 s needs a fresh start joined on
import cut
door = cut.Door(f"http://127.0.0.1:{site.server_port}/clip.mp4", {}, os.path.getsize(os.path.join(clips, "clip.mp4")), lambda: False); part, never = cut.Part(3.3, 9.8), lambda: False
for name, src in (("from the site", door.url), ("from a file", os.path.join(clips, "clip.mp4"))):
    d = tempfile.mkdtemp(); o = os.path.join(d, "o.mp4"); ok = cut.video(src, src, part, d, o, never); n = len(mark._packets(o)) if ok else 0
    check("a part " + name, ok and 193 <= n <= 198, f"{n} pictures")
    o = os.path.join(d, "o.mp3"); check("a part of the sound " + name, cut.song(src, part, o, never) and os.path.getsize(o) > 20000)
door.close()
LINKS = [u for u in (os.environ.get("TESTURL"), "https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://vimeo.com/76979871", f"http://127.0.0.1:{site.server_port}/clip.mp4") if u]
url = None
for u in LINKS:
    p = engine.probe("video", engine.BEST, u); print("probe", u, {k: p.get(k) for k in ("bytes", "height", "title", "error")})
    if "error" not in p: url = u; break
check("data preview", url is not None)
own = bool(url) and "127.0.0.1" in url                                # our own clip: no separate sound for a preview (tools/winlook.py plays those), no cover
if url and not own:                                                  # the preview: picture + sound joined into one stream, from the start and after a jump
    import json, peek, urllib.request
    r = peek.look("video", url, "test") or {}; b = r.get("base")
    for t in (0, 5):
        try:
            at = json.load(urllib.request.urlopen(f"{b}jump?t={t}", timeout=40))["from"]
            with urllib.request.urlopen(f"{b}play?from={at}", timeout=40) as u: n = len(u.read(60000))
        except Exception as e: n = 0; print(repr(e))
        check(f"preview from {t} s", n > 20000, f"{n} bytes")
    if b: peek.close(b)
def save(kind, part=None):
    engine.save(kind, url, engine.BEST if kind == "video" else 0, part=part); time.sleep(1); t = time.time()
    while engine.job()["state"] == "work" and time.time() - t < 600: time.sleep(1)
    j = engine.job(); f = j.get("file")
    check(f"save {kind}" + (" part" if part else ""), j["state"] == "done" and f and os.path.getsize(f) > 1000, f"{j.get('msg')} {os.path.getsize(f) if f and os.path.exists(f) else ''} {time.time()-t:.0f}s")
if url:
    save("video"); print("mark used:", engine.settings().get("mark_enc"))
    save("audio"); save("audio", cut.Part(2.2, 7.5)); save("video", cut.Part(2.2, 7.5))
    import spread
    for f in sorted(os.listdir(engine.folder("audio"))):                 # OWO's note rides inside every song, whole or a part
        if f.endswith(".mp3"): c = engine.run([engine.tool("ffprobe"), "-v", "error", "-show_entries", "format_tags=comment", "-of", "default=nw=1:nk=1", os.path.join(engine.folder("audio"), f)]).stdout; check("OWO's note in the song", spread.SONG_NOTE in c, ascii((f, c))[:200])
    if not own: save("picture")
    check("name without a maker is clean", all("[]" not in n for n in os.listdir(engine.folder("video"))), str(os.listdir(engine.folder("video"))))
    check("shelf", len(engine.shelf()) >= (2 if own else 3), str(engine.lab()))
    pics = [engine.thumb_data(r["path"], r["kind"]) for r in engine.shelf() if r["kind"] != "audio"]; check("shelf pictures", pics and all(pics), len(pics))
print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
