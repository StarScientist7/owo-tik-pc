"""The installed Microsoft Store copy, on the Windows build machine: python tools/storetest.py <package family name> <out folder>
A fresh start: the downloader arrives, a video (with OWO's mark) and a song are saved, the Store does the updates, the helper lives and dies with its switches.
Only for a throwaway machine: it removes TIK's settings."""
import functools, glob, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owotik"))
import websocket
from PIL import ImageGrab
PFN, OUT = sys.argv[1], sys.argv[2]
REAL = os.path.join(os.environ["APPDATA"], "owo-tik-pc")
MINE = os.path.join(os.environ["LOCALAPPDATA"], "Packages", PFN, "LocalCache", "Roaming", "owo-tik-pc")      # where Windows keeps a Store app's %APPDATA%
fails = []
def check(n, ok, note=""):
    print(("PASS " if ok else "FAIL ") + n, note, flush=True)
    if not ok: fails.append(n)
def until(f, t=40):
    end = time.time() + t
    while time.time() < end:
        try:
            r = f()
            if r: return r
        except Exception as e: until.last = repr(e)
        time.sleep(.5)
    return None
def ps(x): return subprocess.run(["powershell", "-NoProfile", "-Command", x], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
def shot(n): ImageGrab.grab().save(os.path.join(OUT, n + ".png"))
def stop(): ps("Get-Process 'OWO TIK','OWO TIK helper' -EA 0 | Stop-Process -Force"); time.sleep(3)
def helpers(): return int(ps("@(Get-CimInstance Win32_Process | ? { ($_.Name -eq 'OWO TIK.exe' -and $_.CommandLine -like '*--helper*') -or $_.Name -eq 'OWO TIK helper.exe' }).Count") or 0)
def conf():
    for d in (MINE, REAL):
        p = os.path.join(d, "settings.json")
        if os.path.exists(p): return p
def settings(): return json.load(open(conf(), encoding="utf-8"))

# a brand-new user, except: no counts from a test machine, and the welcome is over
stop(); shutil.rmtree(REAL, ignore_errors=True); os.makedirs(REAL)
json.dump({"share": False, "tour": {"welcomed": True, "opens": 1, "about_tour": True}}, open(os.path.join(REAL, "settings.json"), "w"))
subprocess.run(["reg", "delete", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run", "/v", "OWO TIK helper", "/f"], capture_output=True)       # the setup copy's own start-up line
subprocess.run(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments", "/v", "OWO TIK.exe", "/d", "--remote-debugging-port=9377", "/f"], capture_output=True)
subprocess.Popen(["explorer", f"shell:AppsFolder\\{PFN}!App"])

ws, n = None, 0
def link():
    global ws
    t = [t for t in json.load(urllib.request.urlopen("http://127.0.0.1:9377/json", timeout=3)) if t["type"] == "page" and "index.html" in t["url"]][0]
    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60, suppress_origin=True); return True
def js(x):
    global n; n += 1; ws.send(json.dumps({"id": n, "method": "Runtime.evaluate", "params": {"expression": x, "returnByValue": True, "awaitPromise": True}}))
    while True:
        m = json.loads(ws.recv())
        if m.get("id") == n: return m["result"]["result"].get("value")

check("store: the window's page opens", until(link, 60) and until(lambda: js("!!(window.pywebview && pywebview.api && pywebview.api.update)")), getattr(until, "last", ""))
if fails: shot("store-failed"); print("FAILED:", fails); sys.exit(1)
time.sleep(5); shot("store-1-home")
eng = until(lambda: next((p for d in (MINE, REAL) for p in glob.glob(os.path.join(d, "engine", "yt-dlp.exe"))), None) if settings().get("engine_ver") else None, 120)
check("store: the downloader arrived and runs inside the package", bool(eng), f"{eng} {settings().get('engine_ver')}")
u = js("pywebview.api.update()"); check("store: never updates itself", u.get("store") is True and u.get("kind") == "" and not u.get("release"), u)
js("upCheck(); 1"); check("store: says who updates it", until(lambda: "Microsoft Store" in js("document.querySelector('#toast').textContent"), 12), js("document.querySelector('#toast').textContent"))

# a real save: a clip made here, served from this computer (video sites turn GitHub's machines away)
import engine, mark
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
web = tempfile.mkdtemp()
subprocess.run([engine.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=12", "-f", "lavfi", "-i", "sine=f=440:d=12", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "60",
                "-c:a", "aac", "-movflags", "+faststart", os.path.join(web, "store-clip.mp4")], check=True)
SimpleHTTPRequestHandler.log_message = lambda *a: None
site = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(SimpleHTTPRequestHandler, directory=web)); site.handle_error = lambda *a: None; threading.Thread(target=site.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{site.server_port}/store-clip.mp4"
for kind, ext, sub in (("video", ".mp4", "Videos"), ("audio", ".mp3", "Music")):
    seq = js("pywebview.api.job()")["seq"]; js(f"pywebview.api.save('{kind}', '{url}').then(() => 1)")
    j = until(lambda: (lambda j: j if j["seq"] != seq and j["state"] in ("done", "fail") else None)(js("pywebview.api.job()")), 150) or {}
    f = j.get("file") or ""
    check(f"store: {kind} saved where people look for it", j.get("state") == "done" and f.endswith(ext) and os.path.getsize(f) > 20000 and os.path.join(sub, "OWO TIK") in f, f or j)
    if j.get("state") != "done":
        log = os.path.join(os.path.dirname(conf()), "log.txt"); print("---- what yt-dlp said ----"); print(open(log, encoding="utf-8", errors="replace").read()[-3500:] if os.path.exists(log) else "no log")
    if kind == "video" and os.path.exists(f): check("store: OWO's mark is on it", mark.TAG in mark._info(f)["comment"])
time.sleep(2); shot("store-2-saved")
if fails:                                                       # who may start the package's own ffmpeg?
    root = ps(f"(Get-AppxPackage | ? PackageFamilyName -eq '{PFN}').InstallLocation"); ff = os.path.join(root, "_internal", "ffmpeg.exe"); print("ffmpeg:", ff, os.path.isfile(ff)); print(ps(f"icacls '{ff}'"))
    def tell(n, cmd, **k):
        try: r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **k); print("----", n, r.returncode, (r.stdout + r.stderr)[-1500:])
        except Exception as e: print("----", n, repr(e))
    tell("from outside the package", [ff, "-version"])
    y = [eng, "-v", "-x", "--audio-format", "mp3", "-P", web, "-o", "x.%(ext)s", url, "--ffmpeg-location"]
    tell("yt-dlp outside, package's ffmpeg", y + [os.path.dirname(ff)]); tell("yt-dlp outside, ffmpeg from elsewhere", y + [os.path.dirname(engine.tool("ffmpeg"))])
    bat = os.path.join(web, "in.cmd"); open(bat, "w").write(f'@echo off\r\n"{ff}" -version > "{web}\\a.txt" 2>&1\r\n"{eng}" -v -x --audio-format mp3 -P "{web}" -o "y.%%(ext)s" {url} --ffmpeg-location "{os.path.dirname(ff)}" > "{web}\\b.txt" 2>&1\r\n"{eng}" -v -x --audio-format mp3 -P "{web}" -o "z.%%(ext)s" {url} --ffmpeg-location "{os.path.dirname(engine.tool("ffmpeg"))}" > "{web}\\c.txt" 2>&1\r\n')
    ps(f"Invoke-CommandInDesktopPackage -PackageFamilyName '{PFN}' -AppId App -Command cmd.exe -Args '/c \"{bat}\"' -PreventBreakaway"); time.sleep(25)
    for n, t in (("a", "inside: ffmpeg itself"), ("b", "inside: yt-dlp, package's ffmpeg"), ("c", "inside: yt-dlp, ffmpeg from elsewhere")):
        p = os.path.join(web, n + ".txt"); print("----", t, open(p, encoding="utf-8", errors="replace").read()[-1800:] if os.path.exists(p) else "nothing")

# the helper: no line in the registry, one helper while there is a job, a Windows notification that really arrives, nothing left when both are off
check("store: no start-up line in the registry", "OWO TIK helper" not in ps(r"(Get-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Run -EA 0 | Out-String)"))
check("store: one helper is running", until(lambda: helpers() == 1, 30), helpers())
print("start-up task:", ps(rf"Get-ChildItem 'HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\{PFN}' -EA 0 | Out-String"))
js("pywebview.api.set_bubble(true)"); check("store: the floating record comes up", until(lambda: ps("@(Get-Process 'OWO TIK' | ? MainWindowTitle -eq 'OWO TIK bubble').Count") == "1", 40)); time.sleep(4); shot("store-3-record")
ps("Get-Process 'OWO TIK' | ? MainWindowTitle -eq 'OWO TIK bubble' | % { $_.CloseMainWindow() }")                     # closing it = "stay off", and OWO says so in a notification
check("store: closing the record keeps it off", until(lambda: settings().get("bubble") is False, 20))
got = until(lambda: ps("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
                       f"[Windows.UI.Notifications.ToastNotificationManager]::History.GetHistory('{PFN}!App') | % {{ $_.Content.InnerText }}"), 25)
check("store: its notification reaches Windows", bool(got) and "Bubble hidden" in got, got); shot("store-4-note")
stop()

# after a restart Windows starts "OWO TIK helper.exe" by itself
start = f"Invoke-CommandInDesktopPackage -PackageFamilyName '{PFN}' -AppId App -Command (Join-Path (Get-AppxPackage | ? PackageFamilyName -eq '{PFN}').InstallLocation 'OWO TIK helper.exe')"
ps(start); time.sleep(12)
check("store: the start-up helper stays, without a window", helpers() == 1 and ps("@(Get-Process 'OWO TIK','OWO TIK helper' -EA 0 | ? MainWindowTitle -ne '').Count") == "0", helpers())
stop(); p = conf(); s = settings(); s.update(hello=False, bubble=False); json.dump(s, open(p, "w", encoding="utf-8"))
ps(start); time.sleep(12); check("store: with both switched off it leaves at once", helpers() == 0, helpers())
log = os.path.join(os.path.dirname(p), "log.txt")
if os.path.exists(log): print("---- log ----"); print(open(log, encoding="utf-8", errors="replace").read()[-3000:])
stop(); print("FAILED:", fails or "none"); sys.exit(1 if fails else 0)
