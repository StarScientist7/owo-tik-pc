"""Updating from the public version, on the Windows build machine: python tools/updatetest.py before|after
before  the installed old one has been opened once: choose dark, end the welcome, put two saves on its shelf
after   the new one has been opened on top: settings and shelf are still there, and it knows it is newer"""
import json, os, sys, winreg
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
data = os.path.join(os.environ["APPDATA"], "owo-tik-pc"); conf = os.path.join(data, "settings.json"); hist = os.path.join(data, "history.tsv")
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); s = json.load(open(conf, encoding="utf-8")); fails = []
def installed():
    for w in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{3B8E2C51-9A4D-4F17-8C2E-5D61A7F0B4C9}_is1", 0, winreg.KEY_READ | w) as k: return winreg.QueryValueEx(k, "DisplayVersion")[0]
        except OSError: pass
def check(n, ok, note=""):
    print(("PASS " if ok else "FAIL ") + n, note, flush=True)
    if not ok: fails.append(n)
if sys.argv[1] == "before":
    from PIL import Image
    d = os.path.join(os.path.expanduser("~"), "Pictures", "OWO TIK"); os.makedirs(d, exist_ok=True); rows = []
    for n, c in (("Blue", (60, 120, 220)), ("Amber", (240, 170, 40))):
        p = os.path.join(d, n + ".png"); Image.new("RGB", (400, 300), c).save(p); rows.append(f"2026-12-20 10:00\tpicture\t{n}\t{n}\t{p}\t\n")
    open(hist, "a", encoding="utf-8", newline="\n").writelines(rows)
    s.update(theme="dark", tour={"welcomed": True, "opens": 1, "about_tour": True}); json.dump(s, open(conf, "w", encoding="utf-8")); print("the public one:", installed(), "| its settings:", len(s))
else:
    sys.path.insert(0, os.path.join(here, "owotik")); import core, engine
    check("update: installed as the new version", installed() == core.VERSION, installed()); check("update: settings kept", s.get("theme") == "dark" and s.get("tour", {}).get("welcomed"), len(s))
    check("update: shelf kept", {"Blue", "Amber"} <= {r["title"] for r in engine.shelf()}, len(engine.shelf())); check("update: What's new was shown for this version", s.get("whatsnew_seen") == core.VERSION, s.get("whatsnew_seen"))
print("FAILED:", fails or "none"); sys.exit(1 if fails else 0)
