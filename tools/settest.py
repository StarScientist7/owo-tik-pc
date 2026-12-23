"""settings.json under pressure: the window and the helper reading and saving at the same moment must never fail or lose a setting.
Uses its own blank folder. python tools/settest.py"""
import json, os, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owotik"))
import core

if len(sys.argv) > 1: core.DATA = sys.argv[1]
else: core.DATA = tempfile.mkdtemp(prefix="owo-settest-")
core.CONF = os.path.join(core.DATA, "settings.json")
bad = []


def work(name, saves, end):
    n = 0
    while time.time() < end:
        try:
            if saves: core.save_setting(name, n)
            elif getattr(core, "_read", core.settings)().get("keep") != "me": bad.append("the kept setting was gone")
        except Exception as e: bad.append(repr(e))
        n += 1; time.sleep(.002)


if len(sys.argv) == 1: core.save_setting("keep", "me")
end = time.time() + 6
kids = [subprocess.Popen([sys.executable, os.path.abspath(__file__), core.DATA]) for _ in range(2)] if len(sys.argv) == 1 else []
ts = [threading.Thread(target=work, args=("%d-%d" % (os.getpid(), i), i < 2, end)) for i in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
bad += ["another process failed"] * sum(k.wait() != 0 for k in kids)
if len(sys.argv) == 1:
    s = core.settings(); left = [f for f in os.listdir(core.DATA) if f.endswith(".part")]
    if s.get("keep") != "me": bad.append("lost at the end")
    if left: bad.append("left behind %s" % left)
    print("PASS settings under pressure" if not bad else "FAIL settings under pressure", len(s), "settings", sorted(set(bad))[:4], flush=True)
elif bad: print(sorted(set(bad))[:4], flush=True)
sys.exit(bool(bad))
