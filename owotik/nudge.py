"""DAILY HELLO (the phone's Nudge.kt): at most one silly "come back" note a day, in the evening (18:00-20:00),
only on days TIK wasn't opened. Seven ignored in a row and OWO stops (he gets the hint); opening TIK starts him again.
Region-fit: the data-bundle lines only where mobile data is a real cost. Sent by the helper (helper.py), which starts with the computer."""
import os, random, subprocess, sys, time, threading
from core import settings, save_setting, WIN, NOWIN, main_exe
import love

QUIET_AFTER = 7
ALL = [
    ("OWO has been staring at the door 🚪", "A whole day. He's fine. He's totally fine. (Open TIK. He's not fine.)"),
    ("DJ OWO needs a request 🎧", "Type any song name in TIK and he'll find it. He has no other hobbies."),
    ("Breaking news 📰", "Local mascot practises dance moves for 6 hours. Still waiting for someone to watch."),
    ("OWO polished every record on your shelf ✨", "Twice. Come put something new on it."),
    ("That video you liked yesterday? 👀", "Still online. For now. Save it before it pulls a disappearing act."),
    ("OWO tried to download a pizza 🍕", "It didn't work. Videos, songs and pictures do, though."),
    ("Your shelf called 📞", "It says it feels a bit empty. OWO isn't judging. OK, a little."),
    ("Someone you know deserves OWO TIK 🎁", "Send them the app from the paper plane. OWO pinky-promises to behave."),
    ("Today's forecast: 100% chance of good songs 🌤", "Type a song in TIK and prove the weather right."),
    ("OWO is rewinding the tape 📼", "Give his headphones something new to play tonight."),
]   # the phone's "Statuses vanish" line is left out: the PC has no Status saver
COSTLY = [
    ("Your data bundle called 📶", "It wants a rest. Queue downloads for free Wi-Fi and TIK grabs them when you're on it."),
    ("Free Wi-Fi nearby? 🛜", "Anything you queued downloads by itself there. Your bundle sends its thanks."),
]
NEUTRAL = [("OWO counted your downloads 🧮", "Then lost count. Help him start again: save something today.")]
# where mobile data is a real cost (the phones' ShareApp.COSTLY)
COSTLY_CC = set("UG KE TZ RW BI SS ET SO DJ ER SD CD CG CM CF TD GA GQ NG GH CI SN ML BF NE".split())


def today(): return time.strftime("%Y-%m-%d")
def on(): return settings().get("hello", True) is not False
def set_on(v): save_setting("hello", bool(v))


def opened():
    """TIK was opened: today needs no note, and the quiet streak resets"""
    save_setting("nudge_opened", today()); save_setting("nudge_ignored", 0)


def due(now=None):
    s = settings(); t = time.localtime(now or time.time()); day = time.strftime("%Y-%m-%d", t)
    at = s.get("nudge_at") or {}
    if at.get("day") != day: at = {"day": day, "min": random.randint(0, 119)}; save_setting("nudge_at", at)   # a random moment between 18:00 and 20:00
    mins = t.tm_hour * 60 + t.tm_min - 18 * 60
    return on() and 0 <= mins < 120 and mins >= at["min"] and s.get("nudge_opened") not in (None, day) and \
        s.get("nudge_sent") != day and int(s.get("nudge_ignored", 0)) < QUIET_AFTER


def fire():
    pool = ALL + (COSTLY if love._country() in COSTLY_CC else NEUTRAL)
    used = set(settings().get("nudge_used", []))
    if len(used) >= len(pool): used = set()                     # all heard: start over
    i = random.choice([k for k in range(len(pool)) if k not in used])
    save_setting("nudge_sent", today()); save_setting("nudge_ignored", int(settings().get("nudge_ignored", 0)) + 1)
    save_setting("nudge_used", sorted(used | {i}))
    title, text = pool[i]
    notify(title, text, ("Open TIK", open_tik))


def loop():
    while True:
        try:
            if due(): fire()
        except Exception as e: print("nudge:", e, flush=True)
        time.sleep(60)


# ------------------------------------------------------------ desktop notifications (Linux: notify-send; Windows: a toast)
AUMID = "StarScientist.OWOTIK"           # Windows: the Start-menu shortcut carries this id (owo-tik-pc.iss)

def _aumid():
    """a Store copy has its own id, made from the package's name; Windows shows nothing for any other"""
    if love._installed() != "store": return AUMID
    import ctypes
    n = ctypes.c_uint32(256); b = ctypes.create_unicode_buffer(n.value)
    return b.value + "!App" if ctypes.windll.kernel32.GetCurrentPackageFamilyName(ctypes.byref(n), b) == 0 else AUMID


def _icon():
    here = os.path.dirname(os.path.abspath(__file__))
    return "owo-tik-pc" if here.startswith("/usr/share/") else os.path.join(here, "ui", "icon.png")


def notify(title, body, action=None):
    """action = (label, fn): fn runs when the person clicks it"""
    def go():
        try:
            if WIN:
                ps = ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
                      "$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                      "$t = $x.GetElementsByTagName('text'); $t.Item(0).AppendChild($x.CreateTextNode($env:OWO_T)) > $null; $t.Item(1).AppendChild($x.CreateTextNode($env:OWO_B)) > $null;"
                      "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:OWO_ID).Show([Windows.UI.Notifications.ToastNotification]::new($x))")
                subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], creationflags=NOWIN, timeout=30,
                               env=dict(os.environ, OWO_T=title, OWO_B=body, OWO_ID=_aumid()))
                return
            args = ["notify-send", "-a", "OWO TIK", "-i", _icon(), title, body]
            if action: args[1:1] = ["-A", "go=" + action[0]]
            r = subprocess.run(args, capture_output=True, text=True, timeout=None if action else 15)
            if action and r.stdout.strip() == "go": action[1]()
        except Exception as e: print("notify:", e, flush=True)
    threading.Thread(target=go, daemon=True).start()


def open_tik():
    """the main window, as a new process (the helper never shows it itself)"""
    if getattr(sys, "frozen", False): cmd = [main_exe()]
    elif os.path.abspath(__file__).startswith("/usr/share/"): cmd = ["owo-tik-pc"]
    else: cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=not WIN, creationflags=NOWIN)
