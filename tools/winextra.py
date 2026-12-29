"""Three more checks in real windows, for the Windows build machine: python tools/winextra.py watch|bubble|shelf [folder for pictures]
watch   OPEN IN TIK on a page as strict as Reddit's (no eval, the player in a closed-off box): the card comes up, finds the video, its button hands it over
bubble  the floating record near the screen's corner: menu, quality list, 480p picked, back where it was. Settings go to a folder of its own.
shelf   700 saves: only the near ones are drawn, A to Z, down to the very end, pictures there"""
import http.server, os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")                 # Windows' own console can't print every sign
home = tempfile.mkdtemp(); os.environ["APPDATA" if sys.platform == "win32" else "XDG_CONFIG_HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owotik"))
os.environ.setdefault("OWO_LOVE_APP", "owo-test"); os.environ["OWO_NO_HELPER"] = "1"
import webview, app, engine, helper, love, nudge, updater, watch
from core import save_setting
WHAT, OUT = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "."
love.opened = nudge.opened = helper.ensure = nudge.loop = helper._autostart = lambda *a, **k: None
updater.check = engine.refresh = lambda *a, **k: None
fails = []; real = webview.start
def check(n, ok, note=""):
    print(("PASS " if ok else "FAIL ") + n, note, flush=True)
    if not ok: fails.append(n)
def until(f, t=40):
    e = time.time() + t
    while time.time() < e:
        try:
            if f(): return True
        except Exception: pass
        time.sleep(.2)
    return False
def shot(n):
    if sys.platform == "win32":
        from PIL import ImageGrab; ImageGrab.grab().save(os.path.join(OUT, n + ".png"))

PAGE = b"""<!doctype html><title>A strict page</title><body><h1>Strict</h1><div id=h></div><script nonce=abc>
var r=document.getElementById('h').attachShadow({mode:'open'});r.innerHTML='<video src="/two.mp4" style="width:600px;height:300px;background:#ccc"></video>'</script>"""
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ok = self.path.startswith("/post"); self.send_response(200 if ok else 404); self.send_header("Content-Type", "text/html"); self.send_header("Content-Security-Policy", "script-src 'nonce-abc'")
        self.send_header("Content-Length", str(len(PAGE) if ok else 0)); self.end_headers()
        if ok: self.wfile.write(PAGE)

def go_watch():
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start()
    time.sleep(3); u = f"http://127.0.0.1:{site.server_port}/post"; got = []; t = time.time()
    x = watch.Watch(u, "video", lambda *a: got.append(a)); ask = lambda js: x.win.gui.evaluate_js(js, x.win.uid, False)
    check("open in TIK: finds the video", until(lambda: x.caught), f"{time.time() - t:.1f}s {x.c.pick()}")
    check("open in TIK: the button shows", until(lambda: ask("document.getElementById('owo-tik-go').style.display") == "block", 15)); time.sleep(.5); shot("open-in-tik")
    check("open in TIK: the words are whole", "got it" in (ask("document.getElementById('owo-tik-s').textContent") or ""), ascii(ask("document.getElementById('owo-tik-s').textContent")))
    ask("document.getElementById('owo-tik-go').click()"); check("open in TIK: hands it over", until(lambda: got, 20), got)
    h = engine._hdrs.get(u.replace("/post", "/two.mp4"), []); check("open in TIK: asks as this browser", any(l.startswith("User-Agent:") and len(l) > 30 for l in h), len(h))

def go_bubble():
    import faulthandler; faulthandler.dump_traceback_later(60)            # stuck? then say where
    time.sleep(6); w = webview.windows[0]; js = w.evaluate_js; s = webview.screens[0]; at = lambda: (w.x, w.y, w.width, w.height)
    p0 = at(); check("bubble: opens at its own size", p0[2:] == helper.dims()[0], p0); print("screen", s.width, s.height, "record at", p0, flush=True); shot("bubble-1")
    js("document.getElementById('rec').scrollTop;pywebview.api.tap().then(()=>document.getElementById('menu').classList.add('on'));0"); time.sleep(1.5); shot("bubble-2")
    js("document.getElementById('q').click();0"); time.sleep(1.5); p = at(); shot("bubble-3")
    check("bubble: menu and list stay on the screen", p[0] >= s.x and p[1] >= s.y and p[0] + p[2] <= s.x + s.width and p[1] + p[3] <= s.y + s.height, p)
    check("bubble: the list fits", js("document.getElementById('list').getBoundingClientRect().bottom<=innerHeight+1"), js("document.getElementById('list').getBoundingClientRect().bottom+' of '+innerHeight"))
    js("document.querySelector('[data-h=\"480\"]').click();0"); check("bubble: saves 480p", until(lambda: saved and saved[0][2] == 480, 8), saved); time.sleep(1)
    check("bubble: back where it was", abs(at()[0] - p0[0]) <= 2 and abs(at()[1] - p0[1]) <= 2 and abs(at()[2] - p0[2]) <= 2, at()); shot("bubble-4")

def go_shelf():
    time.sleep(4); js = webview.windows[0].evaluate_js; seen = "[...document.querySelectorAll('#shelf canvas')].filter(c=>{const r=c.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0})"
    full = f"(()=>{{const on={seen};return on.length>3&&on.every(c=>[...Art.all].find(a=>a.cv===c)?.img)}})()"
    check("shelf: all of it is listed", until(lambda: js("shelfRows.length") == 700, 15), js("shelfRows.length")); check("shelf: pictures arrive", until(lambda: js(full))); shot("shelf-1"); wide = "(()=>{const e=[...document.querySelectorAll('#shelf .item')],y=e[0].getBoundingClientRect().top;return e.filter(x=>Math.abs(x.getBoundingClientRect().top-y)<2).length})()"; cols = js(wide)
    js("$('#shelfSort').click();0"); check("shelf: as many tiles across after sorting", js(wide) == cols > 1, [cols, js(wide)]); names = js("shelfRows.map(r=>r.title)"); check("shelf: A to Z", names[:3] == ["\u201cA\u201d first", "Clip 1", "Clip 2"] and names[-1] == "Zoo", names[:3] + names[-1:]); time.sleep(1); shot("shelf-2")
    check("shelf: sorting is remembered", until(lambda: engine.settings().get("shelf_az") is True, 5))
    end = lambda: js("(()=>{const b=innerWidth>999?$('#right'):$('#app');b.scrollTop+=4000;return shelfDrawn===700&&b.scrollTop+b.clientHeight>=b.scrollHeight-3})()")
    check("shelf: down to the very end", until(end)); check("shelf: pictures at the end", until(lambda: js(full))); shot("shelf-3")
    n = js("document.querySelectorAll('#shelf canvas').length"); check("shelf: only the near ones are drawn", n < 120, n)

def start(f=None, *a, **k):
    def go():
        try: {"watch": go_watch, "bubble": go_bubble, "shelf": go_shelf}[WHAT]()
        except Exception as e: check(WHAT + " test", False, repr(e))
        print("FAILED:", fails or "none", flush=True); os._exit(1 if fails else 0)
    threading.Thread(target=go, daemon=True).start(); real(f, *a, **k)
webview.start = start; saved = []
if WHAT == "shelf":
    from PIL import Image
    os.makedirs(os.path.join(home, "files")); rows = []
    for i in range(700):
        p = os.path.join(home, "files", f"{i}.png"); Image.new("RGB", (120, 90), (i * 7 % 255, i * 13 % 255, 120)).save(p)
        rows.append(f"2026-12-{1 + i % 28:02d} 10:00\tpicture\tk{i}\t{'Zoo' if i == 5 else chr(8220) + 'A' + chr(8221) + ' first' if i == 6 else f'Clip {(i * 37) % 701 + 1}'}\t{p}\t")
    os.makedirs(engine.DATA, exist_ok=True); open(engine.HIST, "w", encoding="utf-8", newline="\n").write("\n".join(rows) + "\n")
    save_setting("tour", {"welcomed": True, "opens": 1, "about_tour": True}); app.Api.brag_due = lambda self: 0
if WHAT == "bubble":
    engine.save = lambda *a, **k: saved.append(a) or True
    app.clipboard = lambda: "https://youtu.be/dQw4w9WgXcQ"
    save_setting("bubble", True); save_setting("bubble_xy", [900, 640]); helper.run()
else:
    save_setting("tour", {"welcomed": True, "opens": 1}); app.main()
