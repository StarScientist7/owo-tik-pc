"""Six more checks in real windows, for the Windows build machine: python tools/winextra.py watch|bubble|shelf|share|cards|clip [folder for pictures]
watch   OPEN IN TIK on a page as strict as Reddit's (no eval, the player in a closed-off box): the card comes up, finds the video, its button hands it over
bubble  the floating record near the screen's corner: menu, quality list, 480p picked, back where it was. Settings go to a folder of its own.
shelf   700 saves: only the near ones are drawn, A to Z, down to the very end, pictures there
share   Share puts the file itself on the clipboard (long, Japanese and emoji names too), the words carry the invite code, questions keep their distance
cards   the year card and "OWO saved me N GB": right numbers, right days, offered once, copied as a picture
clip    Status clips from a wide video, a tall one and a song: the loudest part, OWO in it, the sound, the preview, cancel leaves nothing"""
import http.server, os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")                 # Windows' own console can't print every sign
home = os.path.realpath(tempfile.mkdtemp()); os.environ["APPDATA" if sys.platform == "win32" else "XDG_CONFIG_HOME"] = home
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
    time.sleep(1.2)                                                        # the page needs a moment to be drawn
    if sys.platform == "win32":
        from PIL import ImageGrab; ImageGrab.grab().save(os.path.join(OUT, n + ".png"))
    elif os.environ.get("OWO_SHOTS"): import subprocess; subprocess.run(["import", "-window", "root", os.path.join(OUT, n + ".png")], timeout=20)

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

def on_clip():
    """the files on the clipboard, asked the way another program would"""
    import subprocess
    if sys.platform == "win32":
        o = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;(Get-Clipboard -Format FileDropList).FullName"], capture_output=True).stdout
        return [l.strip() for l in o.decode("utf-8", "replace").splitlines() if l.strip()]
    import urllib.request
    o = subprocess.run(["xclip", "-selection", "clipboard", "-o", "-t", "text/uri-list"], capture_output=True, timeout=10).stdout.decode()
    return [urllib.request.url2pathname(l[7:]) for l in o.split() if l.startswith("file://")]

def go_share():
    import spread
    webview.windows[0].events.loaded.wait(75); time.sleep(6); js = webview.windows[0].evaluate_js; box = lambda: js("$('#sheet').classList.contains('on')?$('#sheetBox').innerText:''"); press = lambda q: js(f"document.querySelector({q!r}).click();0")
    check("share: nothing opened by itself", box() == "", ascii(box())); shot("share-1")
    n = js("document.querySelectorAll('#shelf .item .send').length"); check("share: a plane on every save, none on the stack", n == sum(1 for r in rows if r.endswith("\t")), [n, len(paths)])
    for i, w in ((0, "video"), (1, "song"), (2, "picture")):
        js(f"[...document.querySelectorAll('#shelf .item')].find(e=>e.title==={titles[i]!r}).querySelector('.send').click();0")
        if w == "song": check("share: a song asks first", until(lambda: "Make a Status video" in box(), 12)); shot("share-choice"); press("#ssFile")
        check(f"share: {w} box", until(lambda: f"Your {w} is copied" in box(), 12), ascii(box()[:40])); got = on_clip(); check(f"share: the {w} itself is on the clipboard", got == [paths[i]], ascii(got)); shot("share-" + w); press("[data-close]")
    js(f"[...document.querySelectorAll('#shelf .item')].find(e=>e.title==={titles[0]!r}).querySelector('.send').click();0"); until(lambda: "copied" in box())
    press("#sdWords"); time.sleep(1); t = app.clipboard(); check("share: the words", t.strip() == spread.caption() and "?i=K7F2X#tik" in t, ascii(t)); check("share: OWO's own link is no download", js("(async()=>{window.C=await api().clip()})();0") == 0 and until(lambda: js("window.C") == ""), ascii(js("window.C")))
    press("#sdWords"); check("share: the file again", until(lambda: on_clip() == [paths[0]], 10)); shot("share-words")
    js("sentLeft=true;closeSheet();0"); check("share: then, send TIK too", until(lambda: "Send it too" in box()), ascii(box()[:60])); shot("share-too"); press("#tooN"); time.sleep(1); s = engine.settings(); check("share: a no is remembered", s.get("too_no") == 1 and spread.quiet(), s.get("too_no"))
    js(f"[...document.querySelectorAll('#shelf .item')].find(e=>e.title==={titles[1]!r}).querySelector('.send').click();0"); until(lambda: js("!!$('#ssFile')"), 10); press("#ssFile"); until(lambda: "copied" in box()); js("sentLeft=true;closeSheet();0"); time.sleep(3); check("share: not asked twice", box() == "", ascii(box()))
    js("stackSheet('Road Trip');0"); check("share: a plane on each playlist song", until(lambda: js("document.querySelectorAll('#stk .send').length") == 3)); shot("share-stack"); press("#stk .send"); until(lambda: js("!!$('#ssFile')"), 10); press("#ssFile"); check("share: playlist song", until(lambda: "Your song is copied" in box(), 10)); press("[data-close]"); check("share: back to the playlist", until(lambda: "from the playlist" in box())); press("[data-close]")
    os.remove(paths[3]); js(f"sendSheet({{path:{paths[3]!r},title:'gone',kind:'video'}});0"); check("share: a deleted file says so", until(lambda: "Maybe it was deleted" in js("$('#toast').textContent")) and box() == "")
    js("sendSheet({path:'/etc/passwd',title:'x',kind:'video'});$('#toast').textContent='';0"); check("share: only TIK's own saves", until(lambda: "Couldn't share" in js("$('#toast').textContent")) and on_clip() != ["/etc/passwd"])
    js("shareSheet();0"); check("share: QR on the Share box", until(lambda: js("!!$('#qr')&&$('#qr').width===296"))); time.sleep(.5); shot("share-qr"); press("#stLink"); check("share: sticker box", until(lambda: js("!!$('#stQr')&&$('#stQr').width===296&&$('#sheetBox img').naturalWidth===832")) and "stickers" in box()); time.sleep(.5); shot("share-stickers"); check("share: sticker box fits", js("$('#sheetBox').scrollWidth<=$('#sheetBox').clientWidth")); press("#stBack"); check("share: back to the Share box", until(lambda: js("!!$('#cpInv')"))); press("#cpInv"); time.sleep(.6); t = app.clipboard(); check("share: the invite carries the code", "?i=K7F2X#tik" in t and "K7F2X (type it" in t, ascii(t)); press("[data-close]")
    js("$('#link').value='https://starscientist7.github.io/owo/?i=K7F2X#tik';check('video',0);0"); check("share: OWO's link gets an explanation", until(lambda: "OWO's own link" in js("$('#status').textContent"), 5))
    js("inviteAskSheet('AB2CD');0"); time.sleep(.6); check("share: the friend's code is filled in", js("$('#iaIn').value") == "AB2CD" and "came with the link" in box()); shot("share-friend"); press("[data-close]")
    e = js("window.ERR"); check("share: no page errors", not e, e)

def go_cards():
    from datetime import datetime as D
    import spread
    y = engine.year(D(2026, 12, 28)); check("year: counts only this year", (y["year"], y["all"], y["video"], y["audio"], y["picture"]) == (2026, 24, 12, 11, 1), y); check("year: month and mood", y["month"] == "March" and y["mood"].startswith("Mostly at night"), y)
    check("year: mid January still means the last one", [engine.year(D(2027, 1, d))["year"] for d in (1, 15, 16)] == [2026, 2026, 2027])
    due = [bool(year_due(D(*d))) for d in ((2026, 12, 25), (2026, 12, 26), (2026, 12, 31), (2027, 1, 15), (2027, 1, 16), (2026, 6, 1))]; check("year: offered 26 December to 15 January", due == [False, True, True, True, False, False], due)
    for b, want in ((0, 0), ((1 << 30) - 1, 0), (1 << 30, 1), (7 << 30, 5), (900 << 30, 500)): save_setting("waited_bytes", b); check(f"data: {b / (1 << 30):.1f} GB waited", engine.data_due() == want, engine.data_due())
    save_setting("waited_bytes", 0); webview.windows[0].events.loaded.wait(75); js = webview.windows[0].evaluate_js; box = lambda: js("$('#sheet').classList.contains('on')?$('#sheetBox').innerText:''"); press = lambda q: js(f"document.querySelector({q!r}).click();0")
    check("year: offered by itself", until(lambda: "Your 2026 in TIK" in box(), 20), ascii(box()[:60])); shot("cards-year"); fits = "(()=>{const r=$('#sheetBox').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()"; check("year: the box fits the window", js(fits), js("[$('#sheetBox').getBoundingClientRect().bottom,innerHeight]+''"))
    press("#bY"); check("year: copied", until(lambda: "Your card is copied" in box(), 15), ascii(box()[:60])); p = os.path.join(engine.folder("picture"), "OWO-TIK-2026.png"); check("year: the picture itself is on the clipboard", on_clip() == [p] and os.path.getsize(p) > 20000, ascii(on_clip())); shot("cards-copied")
    press("#sdWords"); time.sleep(1); t = app.clipboard(); check("year: the words", t.startswith("My 2026 in OWO TIK. Free, no ads: https://") and "?i=K7F2X#tik" in t, ascii(t)); press("#sdWords"); check("year: the card again", until(lambda: on_clip() == [p], 10)); press("[data-close]"); time.sleep(1.5)
    check("year: only once", engine.settings().get("year_shown") == 2026 and not year_due(D(2026, 12, 29)) and spread.quiet()); check("cards: no question on top", box() == "", ascii(box()[:60])); save_setting("waited_bytes", 7 << 30)
    check("cards: one a day", js("(async()=>{window.G=[await api().data_due(),await api().brag_due(),await api().year_due()]})();0") == 0 and until(lambda: js("window.G+''") == "0,0,"), js("window.G+''"))
    save_setting("spread_last", 0); js("(async()=>{dataSheet(await api().data_due())})();0"); check("data: the card", until(lambda: "OWO saved you 5 GB" in box(), 15), ascii(box()[:60])); shot("cards-data"); press("[data-close]"); check("data: not offered again", until(lambda: engine.data_due() == 0, 5))
    save_setting("waited_bytes", 12 << 30); check("data: the next mark is", engine.data_due() == 10)
    js("labOpen=true;refreshShelf();0"); check("year: from your lab any time", until(lambda: js("$('#labYear')&&$('#labYear').style.display=='block'&&$('#labYear').textContent") == "Show off my 2026 \u203a", 10)); js("$('#labBox').scrollIntoView({block:'center'});0"); shot("cards-lab"); press("#labYear"); check("year: opens from the lab", until(lambda: "so far" in box(), 10)); check("year: the lab stays open", js("labOpen")); press("[data-close]")
    for n, c in (("year", "yearCard(Y)"), ("one", "yearCard({...Y,all:1,video:0,audio:1,picture:0})"), ("huge", "yearCard({...Y,all:123456,video:98765,audio:12345,picture:12346,month:'September'})"), ("gb", "dataCard(5,true)"), ("gb500", "dataCard(500,false)"), ("saves", "bragCard(25,{video:1,audio:23,picture:1})")):
        js("(async()=>{window.Y=await api().year();await cardFonts();window.C=await api().save_card(" + c + ".toDataURL('image/png'),'try-" + n + "')})();0"); f = os.path.join(engine.folder("picture"), f"try-{n}.png"); check("card drawn: " + n, until(lambda: os.path.getsize(f) > 20000, 15)); time.sleep(.3)
        if OUT != ".": import shutil; shutil.copy(f, os.path.join(OUT, f"card-{n}.png"))
    js("api().share_card('/etc/passwd').then(x=>window.B=x);0"); check("cards: only its own", until(lambda: js("window.B") is False, 5)); e = js("window.ERR"); check("cards: no page errors", not e, e)

def go_clip():
    import clip, hashlib, subprocess
    webview.windows[0].events.loaded.wait(75); time.sleep(6); js = webview.windows[0].evaluate_js; box = lambda: js("$('#sheet').classList.contains('on')?$('#sheetBox').innerText:''"); press = lambda q: js(f"document.querySelector({q!r}).click();0")
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest(); was = [sha(p) for p in paths]; left = lambda: os.listdir(clip.DIR) if os.path.isdir(clip.DIR) else []
    for i in [int(x) for x in os.environ.get("CLIPS", "0,1,2,x").split(",") if x.isdigit()]:
        w, name = ("song", "song") if i == 2 else ("video", "wide" if i == 0 else "tall"); t = time.time(); js("window.PC=[];0")
        js(f"sendSheet({{path:{paths[i]!r},title:{titles[i]!r},kind:{'audio' if i == 2 else 'video'!r}}});0"); check(f"clip {name}: offered", until(lambda: "Make a Status video" in box(), 15)); press("#ssClip")
        until(lambda: (js("$('#clFill')&&1") and list(clip._live.values()) or [None])[0] and list(clip._live.values())[0].pct > .3, 60); shot(f"clip-{name}-1"); lag = js("(async()=>{let m=0,l=performance.now();for(let k=0;k<40;k++){await new Promise(requestAnimationFrame);const n=performance.now();m=Math.max(m,n-l);l=n}window.LAG=m})();0"); time.sleep(2)
        check(f"clip {name}: ready", until(lambda: "Ready for your Status" in box(), 150), f"{time.time() - t:.0f}s, longest wait for the page {js('Math.round(window.LAG||-1)')} ms, {ascii(box()[:60])}"); j = list(clip._live.values())[0] if clip._live else None
        if not j or not j.out: continue
        check(f"clip {name}: starts at the loud part", abs(j.at0 - (3.2 if i == 1 else 25)) <= 3.5 if i != 2 else abs(j.at0 - 15) <= 3 or bool(os.environ.get("CLIP_SONG")), j.at0); check(f"clip {name}: plays in the box", until(lambda: js("$('#clStage video').currentTime>1"), 20), js("$('#clStage video').currentTime+' of '+$('#clStage video').duration")); shot(f"clip-{name}-2")
        press("#clY"); check(f"clip {name}: copied", until(lambda: "Your clip is copied" in box(), 15), ascii(box()[:50])); got = on_clip(); f = got[0] if got else ""; check(f"clip {name}: in Videos, on the clipboard", f.startswith(engine.folder("video")) and f.endswith(".mp4") and os.path.isfile(f), ascii(got))
        o = clip._probe(f); m = engine.mark._info(f); check(f"clip {name}: size, length, sound", o and o["sound"] and abs(o["secs"] - j.secs) < .3 and (m["w"], m["h"]) == {0: (1280, 720), 1: (720, 1280), 2: (720, 1280)}[i] and m["codec"] == "h264" and m["pix"] == "yuv420p", (o, m, os.path.getsize(f) >> 10))
        if OUT != ".": import shutil; shutil.copy(f, os.path.join(OUT, f"clip-{name}.mp4"))
        press("[data-close]"); check(f"clip {name}: nothing left behind", until(lambda: not left() and not clip._live, 8), left())
    if "z" in os.environ.get("CLIPS", ""):                       # TIK is closed while OWO is still dancing
        js(f"sendSheet({{path:{paths[2]!r},title:'x',kind:'audio'}});0"); until(lambda: "Make a Status" in box(), 15); press("#ssClip"); until(lambda: clip._live and list(clip._live.values())[0].pct > .2, 90); shut.append([p for j in clip._live.values() for p in j.procs]); webview.windows[0].destroy(); time.sleep(20); return check("clip: TIK closes", False)
    if "x" not in os.environ.get("CLIPS", "x"): return
    js(f"sendSheet({{path:{paths[0]!r},title:'x',kind:'video'}});0"); until(lambda: "Make a Status" in box(), 15); press("#ssClip"); until(lambda: clip._live and list(clip._live.values())[0].pct > .55, 90); ps = [p for j in clip._live.values() for p in j.procs]; press("#clB [data-close]")
    check("clip: cancel stops it at once and leaves nothing", until(lambda: not left() and not clip._live and all(p.poll() is not None for p in ps), 8), (left(), len(ps))); check("clip: cancel closes the box", box() == "")
    check("clip: too short, broken or gone", [clip.can(p, k) for p, k in ((paths[3], "video"), (paths[4], "video"), ("/nowhere.mp4", "video"))] == [False] * 3)
    check("clip: only TIK's own saves", js("(async()=>{window.N=await api().clip_start('/etc/passwd','video')})();0") == 0 and until(lambda: js("window.N===null"), 5)); check("clip: the originals are untouched", was == [sha(p) for p in paths]); e = js("window.ERR"); check("clip: no page errors", not e, e)

def start(f=None, *a, **k):
    def go():
        try: {"watch": go_watch, "bubble": go_bubble, "shelf": go_shelf, "share": go_share, "cards": go_cards, "clip": go_clip}[WHAT]()
        except Exception as e: check(WHAT + " test", False, repr(e))
        print("FAILED:", fails or "none", flush=True); os._exit(1 if fails else 0)
    threading.Thread(target=go, daemon=True).start(); real(f, *a, **k)
webview.start = start; saved = []; shut = []
if "dark" in sys.argv: save_setting("theme", "dark")
if "small" in sys.argv: app.room = lambda *a, **k: {"width": 760, "height": 600}
if WHAT == "shelf":
    save_setting("spread_last", time.time())                              # no card over the shelf
    from PIL import Image
    os.makedirs(os.path.join(home, "files")); rows = []
    for i in range(700):
        p = os.path.join(home, "files", f"{i}.png"); Image.new("RGB", (120, 90), (i * 7 % 255, i * 13 % 255, 120)).save(p)
        rows.append(f"2026-12-{1 + i % 28:02d} 10:00\tpicture\tk{i}\t{'Zoo' if i == 5 else chr(8220) + 'A' + chr(8221) + ' first' if i == 6 else f'Clip {(i * 37) % 701 + 1}'}\t{p}\t")
    os.makedirs(engine.DATA, exist_ok=True); open(engine.HIST, "w", encoding="utf-8", newline="\n").write("\n".join(rows) + "\n")
    save_setting("tour", {"welcomed": True, "opens": 1, "about_tour": True}); app.Api.brag_due = lambda self: 0
if WHAT == "share":
    from PIL import Image
    d = os.path.join(home, "files"); os.makedirs(d); paths, titles, rows = [], [], []
    for i, (kind, title, ext, g) in enumerate((("video", "\u5915\u65e5 Sunset & friends \U0001f305 100% #1", "mp4", ""), ("audio", "Night Drive", "mp3", ""), ("picture", "Beach day", "png", ""), ("video", "Soon gone", "mp4", ""),
                                              ("audio", "One", "mp3", "Road Trip"), ("audio", "Two", "mp3", "Road Trip"), ("audio", "Three", "mp3", "Road Trip"))):
        p = os.path.join(d, engine.re.sub(r'[%/\\:*?"<>|]', " ", title) + " - Download more with OWO TIK." + ext); paths.append(p); titles.append(title)
        if ext == "png": Image.new("RGB", (320, 240), (250, 150, 60)).save(p)
        else: import subprocess; subprocess.run([engine.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=2" if ext == "mp4" else "sine=d=5", *(["-pix_fmt", "yuv420p"] if ext == "mp4" else []), p], check=True)
        rows.append(f"2026-12-{10 + i} 10:00\t{kind}\tk{i}\t{title}\t{p}\t{g}")
    os.makedirs(engine.DATA, exist_ok=True); open(engine.HIST, "w", encoding="utf-8", newline="\n").write("\n".join(rows) + "\n")
    save_setting("love_code", "K7F2X"); save_setting("whatsnew_seen", app.VERSION)
if WHAT == "clip":
    import subprocess
    d = os.path.join(home, "files"); os.makedirs(d); paths = [os.path.join(d, n) for n in ("wide.mp4", "tall.mp4", "song.mp3", "short.mp4", "broken.mp4")]; titles = ["A wide one", "A tall one \u5915\u65e5", "Night Drive (with a long name that needs two lines, honestly) \U0001f305", "Short", "Broken"]
    keep = os.path.join(tempfile.gettempdir(), "owo-clip-samples"); os.makedirs(keep, exist_ok=True)         # made once, borrowed by every run
    def ff(*a):
        k = os.path.join(keep, os.path.basename(a[-1]))
        if not os.path.exists(k): subprocess.run([engine.tool("ffmpeg"), "-v", "error", *a[:-1], k + ".part" + os.path.splitext(k)[1]], check=True); os.replace(k + ".part" + os.path.splitext(k)[1], k)
        try: os.link(k, a[-1])
        except OSError: __import__("shutil").copyfile(k, a[-1])
    beat = lambda a, b, n: f"aevalsrc='(0.12+0.6*between(t,{a},{b}))*(sin(2*PI*60*t)*exp(-14*mod(t,0.5))+0.4*(random(0)-0.5)*exp(-30*mod(t+0.25,0.5))+0.2*sin(2*PI*330*t))':d={n}:s=44100"
    ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=60:d=90", "-f", "lavfi", "-i", beat(25, 65, 90), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", paths[0])
    ff("-f", "lavfi", "-i", "color=c=0x2a6f8f:s=1080x1920:r=30:d=30", "-f", "lavfi", "-i", beat(0, 30, 30), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", paths[1])
    ff("-f", "lavfi", "-i", "gradients=s=640x480:c0=0x1d2b64:c1=0xf8b195:x0=0:y0=0:x1=640:y1=480:d=1:r=1", "-frames:v", "1", os.path.join(d, "c.png"))
    ff("-f", "lavfi", "-i", beat(15, 55, 70), "-i", os.path.join(d, "c.png"), "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-c:v", "mjpeg", "-disposition:v", "attached_pic", "-id3v2_version", "3", "-metadata", "artist=The Testers", paths[2])
    ff("-f", "lavfi", "-i", "testsrc2=s=320x240:d=2", "-pix_fmt", "yuv420p", paths[3]); open(paths[4], "wb").write(b"no video at all" * 99)
    own = os.environ.get("CLIP_SONG")                            # a real song instead (a copy of it)
    if own: os.remove(paths[2]); __import__("shutil").copyfile(own, paths[2]); titles[2] = os.path.splitext(os.path.basename(own))[0]
    os.makedirs(engine.DATA, exist_ok=True); open(engine.HIST, "w", encoding="utf-8", newline="\n").write("".join(f"2026-12-{10 + i} 10:00\t{'audio' if i == 2 else 'video'}\tk{i}\t{titles[i]}\t{p}\t\n" for i, p in enumerate(paths)))
    save_setting("love_code", "K7F2X"); save_setting("whatsnew_seen", app.VERSION); save_setting("spread_last", time.time()); app.engine.folder = app.folder = lambda k: d
    import clip; clip.folder = lambda k: os.path.join(home, "Videos"); engine.folder = lambda k: os.path.join(home, "Videos" if k == "video" else "files")
if WHAT == "cards":
    from datetime import datetime as D
    rows = [f"2025-11-0{d} 10:00\tvideo\told{d}\tOld {d}\t/nowhere/{d}.mp4\t" for d in range(1, 6)]; year_due = engine.year_due; engine.year_due = lambda now=None: year_due(D(2026, 12, 28)); real_year = engine.year; engine.year = lambda now=None: real_year(now or D(2026, 12, 28))
    d = os.path.join(home, "files"); os.makedirs(d); app.engine.folder = app.folder = lambda k: d
    for i in range(24):
        p = os.path.join(d, f"{i}.bin"); open(p, "wb").write(b"x" * 5000); rows.append(f"2026-{3 if i < 15 else i - 12:02d}-05 {22 if i % 3 else 9}:15\t{'video' if i < 12 else 'audio' if i < 23 else 'picture'}\tk{i}\tSave {i}\t{p}\t")
    os.makedirs(engine.DATA, exist_ok=True); open(engine.HIST, "w", encoding="utf-8", newline="\n").write("\n".join(rows) + "\n")
    save_setting("love_code", "K7F2X"); save_setting("whatsnew_seen", app.VERSION); save_setting("brag_milestone", 2500); save_setting("invite_asked", True); os.environ["OWO_LOVE_OFF"] = "1"
if WHAT == "bubble":
    engine.save = lambda *a, **k: saved.append(a) or True
    app.clipboard = lambda: "https://youtu.be/dQw4w9WgXcQ"
    save_setting("bubble", True); save_setting("bubble_xy", [900, 640]); helper.run()
else:
    save_setting("tour", {"welcomed": True, "opens": 1}); app.main()
    if shut: import clip; check("clip: closing TIK stops the work and tidies up", shut[0] and all(p.poll() is not None for p in shut[0]) and os.listdir(clip.DIR) == [], (len(shut[0]), os.listdir(clip.DIR))); print("FAILED:", fails or "none", flush=True); os._exit(0)
