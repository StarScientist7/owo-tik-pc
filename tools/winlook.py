"""Opens the real window and plays a song and a video preview in it (a clip made here, served from this computer), jumps, pauses,
switches between Video, Audio and Picture, and checks OWO hears the song. For the Windows build machine. Run: python tools/winlook.py [folder for pictures]"""
import http.server, json, os, subprocess, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")                 # Windows' own console can't print every sign
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owotik"))
os.environ.setdefault("OWO_LOVE_APP", "owo-test")
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required --disable-audio-output")     # nobody clicks here, and the build machine has no sound card: a pretend one
import webview, app, engine, helper, love, nudge, peek, updater
from core import save_setting
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
love.opened = nudge.opened = helper.ensure = lambda *a, **k: None
updater.check = engine.refresh = lambda *a, **k: None
save_setting("tour", {"welcomed": True, "opens": 1})
d = tempfile.mkdtemp(); f = lambda n: os.path.join(d, n)
beat = "aevalsrc='0.6*sin(2*PI*60*t)*exp(-14*mod(t,0.5))+0.15*(random(0)-0.5)*exp(-30*mod(t+0.25,0.5))+0.08*sin(2*PI*330*t)':d=60:s=44100"
subprocess.run([engine.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=854x480:r=30:d=60", "-f", "lavfi", "-i", beat, "-map", "0:v", "-c:v", "libx264", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-g", "60", "-movflags", "+faststart", f("v.mp4"), "-map", "1:a", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f("a.m4a")], check=True)
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = f(self.path.strip("/")); n = os.path.getsize(p); x, y = (self.headers.get("Range") or "bytes=0-").split("=")[1].split("-"); a = int(x); b = min(n - 1, int(y)) if y else n - 1
        self.send_response(206); self.send_header("Content-Range", f"bytes {a}-{b}/{n}"); self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        with open(p, "rb") as s: s.seek(a); self.wfile.write(s.read(b - a + 1))
site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); site.handle_error = lambda *a: None
threading.Thread(target=site.serve_forever, daemon=True).start()
with open(f("info.json"), "w") as j: j.write("{}")
stream = lambda n, t: {"url": f"http://127.0.0.1:{site.server_port}/{n}", "headers": {}, "size": os.path.getsize(f(n)), "type": t, "head": b""}
engine._fresh_info = lambda u: "x"; engine._info_file = lambda u: f("info.json")
engine.probe = lambda kind, h, url, job=None, reuse=False, ask=True: {"bytes": 4000000, "secs": 60, "height": 480, "key": "t:1", "title": "Test song", "by": "x", "thumb": "", "site": "x", "mp3": 1, "parts": True}
peek.pick = lambda i, kind: (None if kind == "audio" else stream("v.mp4", "video/mp4"), stream("a.m4a", "audio/mp4"))
engine.picture_check = lambda u: {"url": "icon.png", "ctype": "image/png", "bytes": 200000, "upgraded": True}
fails = []; real = webview.start
if sys.platform == "win32" and os.environ.get("CI"):       # build machines have Windows' animations off, and then OWO rightly stands still: on, until it restarts
    import ctypes
    u = ctypes.windll.user32; on = ctypes.c_int(0); u.SystemParametersInfoW(0x1043, 0, ctypes.c_void_p(1), 2)
    u.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0); print("Windows animations:", on.value, flush=True)


def check(n, ok, note=""):
    print(("PASS " if ok else "FAIL ") + n, note, flush=True)
    if not ok: fails.append(n)
def go():
    w = webview.windows[0]; js = w.evaluate_js
    def wait(c, t=20):
        e = time.time() + t
        while time.time() < e:
            if js(c): return True
            time.sleep(.1)
        return False
    def shot(n):
        if sys.platform.startswith("win"):
            from PIL import ImageGrab; ImageGrab.grab().save(os.path.join(OUT, n + ".png"))
    now = lambda: js("$('#lkNow').textContent")
    try:
        time.sleep(4); js("window.ERR=[];addEventListener('unhandledrejection',e=>ERR.push('rej '+e.reason));addEventListener('error',e=>ERR.push('err '+e.message));window.SAID=[];const L=console.log;console.log=(...a)=>{SAID.push(a.join(` `));L(...a)};window.ACS=[];const A0=window.AudioContext||window.webkitAudioContext;window.AudioContext=class extends A0{constructor(...a){super(...a);ACS.push(this)}};window.M0=makeOwo;makeOwo=D=>{const o=M0(D);if(D)window.DD=o;return o};0")
        for kind in ("audio", "video"):
            t = time.time()
            js("openLook({url:'https://www.youtube.com/watch?v=x',title:'Test song',who:'The Testers',secs:60,thumb:'icon.png'},'" + kind + "',true,()=>{});0")
            check(kind + " preview plays", wait("$('#lkNow').textContent!='0:00'"), f"after {time.time() - t:.1f}s, note: {js('$(`#lkNote`).textContent')!r}")
            time.sleep(6); a = now(); check(kind + " keeps playing", a not in ("0:00", "0:01"), a)
            if kind == "audio": time.sleep(6); h = js("JSON.stringify(DD.feels())"); check("animations are on", js("MOVING") is True); check("OWO hears the beat", json.loads(h).get("dance", 0) > 0, h + " " + str(js("JSON.stringify([ACS.map(x=>x.state+` `+x.sampleRate+` `+x.currentTime.toFixed(1)),SAID])")))
            shot("look-" + kind)
            js("window.B=$('#lkBar');B.value=600;B.oninput();B.onchange();0"); ok = wait("/^0:3[6-9]|^0:4/.test($('#lkNow').textContent)&&$('#lkNote').textContent!='loading…'"); time.sleep(2)
            check(kind + " jumps", ok and now() >= "0:36", now())
            js("$('#lkPlay').click();0"); time.sleep(.6); a = now(); time.sleep(1.5); check(kind + " pauses", now() == a, a)
            # JUST A PART: from the handles' start, stops at their end
            js("$('#lkCut').click();{const b=[...document.querySelectorAll('#tmRow button')];for(let i=0;i<60;i++)b[2].click();for(let i=0;i<8;i++)b[3].click();b[1].click()};0"); a = js("$('#tmRow').textContent")
            check(kind + " part plays", wait("$('#lkPlay').textContent=='Pause'&&$('#lkNote').textContent!='loading…'"), a); check(kind + " part stops at its end", wait("$('#lkNote').textContent.includes('your part')", 15), now()); shot("part-" + kind)
            js("LOOK.close();0"); time.sleep(.6); check(kind + " closes", not peek._open)
        # VIDEO | AUDIO | PICTURE inside the preview: same sheet, same spot; the last click wins; the red button gets what is showing
        js("sheet('<div id=hits></div>');window.GOT=[];peekAt({url:'https://www.youtube.com/watch?v=x',title:'Test song',who:'The Testers',secs:60,thumb:'icon.png'},'video',new Set(),(k,p)=>GOT.push(k+' '+!!p));0")
        secs = lambda: int((now() or "0:0").split(":")[1]); on = lambda: js("$('#lkKinds .on').dataset.n"); tap = lambda n: js(f"$('#lkKinds [data-n={n}]').click();0")
        check("switch: starts on video", wait("LOOK&&$('#lkNow').textContent>='0:06'", 30) and on() == "video", now())
        for n in ("audio", "video"):
            a = secs(); tap(n); ok = wait(f"$('#lkKinds .on').dataset.n=='{n}'&&$('#lkPlay').textContent=='Pause'&&$('#lkNote').textContent!='loading…'"); time.sleep(1.5); b = secs()
            check(f"switch to {n} carries on", ok and a - 3 <= b <= a + 6, f"{a} -> {b}, {len(peek._open)} open"); shot("switch-" + n)
        a = secs(); tap("picture"); check("switch to picture", wait("$('#lkStage').classList.contains('in')") and on() == "picture", js("$('#lkNote').textContent")); time.sleep(.5); shot("switch-picture")
        check("nothing plays behind it", not peek._open)
        tap("video"); wait("$('#lkPlay').textContent=='Pause'&&$('#lkNote').textContent!='loading…'"); time.sleep(1); check("picture and back keeps the spot", a - 3 <= secs() <= a + 6, f"{a} -> {secs()}")
        js("for(const n of ['audio','picture','video','audio','video','picture','audio'])$(`#lkKinds [data-n=${n}]`).click();0"); time.sleep(4)
        check("fast clicks: the last one wins", on() == "audio" and len(peek._open) == 1 and a - 3 <= secs() <= a + 12, f"{on()}, {len(peek._open)} open, at {now()}")
        for n in ("video", "audio", "picture", "audio"): tap(n); time.sleep(.25)
        time.sleep(3); check("quick flicking keeps the spot", on() == "audio" and len(peek._open) == 1 and a - 3 <= secs() <= a + 16, f"{on()}, {len(peek._open)} open, at {now()}")
        js("$('#lkGet').click();0"); time.sleep(.6); check("the red button gets what is showing", js("GOT.join()") == "audio true" and not peek._open, js("GOT.join()"))
        check("page errors", not js("ERR"), js("ERR"))
    except Exception as e: check("window test", False, repr(e))
    finally: w.destroy()
webview.start = lambda *a, **k: real(go, *a, **k)
app.main()
print("FAILED:", fails or "none", flush=True); os._exit(1 if fails else 0)
