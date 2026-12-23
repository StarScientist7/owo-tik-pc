"""Windows check of the real work, no window: fetch the downloader, then save a video (with OWO's mark),
an MP3 and a picture with the bundled ffmpeg, and search for a song. Run: python tools/wintest.py"""
import os, sys, time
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
LINKS = [u for u in (os.environ.get("TESTURL"), "https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://vimeo.com/76979871") if u]
url = None
for u in LINKS:
    p = engine.probe("video", engine.BEST, u); print("probe", u, {k: p.get(k) for k in ("bytes", "height", "title", "error")})
    if "error" not in p: url = u; break
check("data preview", url is not None)
if url:                                                              # the preview: picture + sound joined into one stream, from the start and after a jump
    import json, peek, urllib.request
    r = peek.look("video", url, "test") or {}; b = r.get("base")
    for t in (0, 5):
        try:
            at = json.load(urllib.request.urlopen(f"{b}jump?t={t}", timeout=40))["from"]
            with urllib.request.urlopen(f"{b}play?from={at}", timeout=40) as u: n = len(u.read(60000))
        except Exception as e: n = 0; print(repr(e))
        check(f"preview from {t} s", n > 20000, f"{n} bytes")
    if b: peek.close(b)
def save(kind):
    engine.save(kind, url, engine.BEST if kind == "video" else 0); time.sleep(1); t = time.time()
    while engine.job()["state"] == "work" and time.time() - t < 600: time.sleep(1)
    j = engine.job(); f = j.get("file")
    check(f"save {kind}", j["state"] == "done" and f and os.path.getsize(f) > 1000, f"{j.get('msg')} {os.path.getsize(f) if f and os.path.exists(f) else ''} {time.time()-t:.0f}s")
if url:
    save("video"); print("mark used:", engine.settings().get("mark_enc"))
    save("audio"); save("picture")
    check("shelf", len(engine.shelf()) >= 3, str(engine.lab()))
print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
