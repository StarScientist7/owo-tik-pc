"""OWO "love tracker" for the PC: the same anonymous counts every OWO phone app sends to the owo-stats Firebase.

Firebase (shared OWO project, anonymous sign-in, no names, no files, no IPs stored by us):
  apps/owo-tikpc/users/<uid>            first-seen time           -> all-time computers
  apps/owo-tikpc/live/<uid>             heartbeat, only while the window is in front -> live now
  apps/owo-tikpc/days/<day>/<uid>       {v version, c country, m system, a 0, o opens, s files saved,
                                          u seconds in front, i install type, t time}
Environment: OWO_LOVE_APP=owo-test sends to the test app instead; OWO_LOVE_OFF=1 sends nothing.
"""
import json, os, platform, threading, time, urllib.request, urllib.error
from core import settings, save_setting, VERSION

DB = "https://owo-stats-default-rtdb.europe-west1.firebasedatabase.app"
KEY = "AIzaSyCLVbj9ldx5mRm_Bxtjl1fmqnthWth8ZNc"   # public web key of the owo-stats project (every OWO app ships it)
APP = os.environ.get("OWO_LOVE_APP", "owo-tikpc")
OFF = os.environ.get("OWO_LOVE_OFF") == "1" or os.environ.get("GITHUB_ACTIONS") == "true"   # GitHub's build machines are tests, not people

def sharing():
    """the "Share anonymous counts" switch in ⚙ (on unless turned off). Off = no counts, no live dot, no crash notes, no invite codes;
    notes the person writes to STAR, and replies, still go."""
    return settings().get("share", True) is not False

NUDGES = ["Psst… counts are off, so STAR can't tell anyone uses me. Flip them back on in ⚙? 🙏",
          "With counts off, STAR's flying blind. They're only numbers! The switch is in ⚙.",
          "Last time I'll ask, promise: counts help keep me free. Back on in ⚙, if you like."]

def share_nudge():
    """counts switched off: one casual line a week later, then once a month, 3 times ever"""
    if sharing(): return None
    s = settings(); n = s.get("share_nudges", 0); off = s.get("share_off_at", 0); last = s.get("share_nudge_at", 0)
    if n >= len(NUDGES) or not off: return None
    if time.time() < (last + 30 * 86400 if last else off + 7 * 86400): return None
    save_setting("share_nudges", n + 1); save_setting("share_nudge_at", time.time())
    return NUDGES[n]

def set_sharing(on):
    save_setting("share", bool(on))
    if not on: save_setting("share_off_at", time.time())
    if not on and not OFF:
        def go():
            try:
                if _auth(): _http("DELETE", _node(f"live/{settings().get('love_uid')}"))
            except Exception: pass
        threading.Thread(target=go, daemon=True).start()
BEAT = 3          # seconds between live beats while the window is in front
KEEP_DAYS = 14
lock = threading.Lock()
_tok = {"id": None, "until": 0}
_busy = False


def _http(method, url, body=None, form=False):
    data = None if body is None else (body.encode() if form else json.dumps(body).encode())
    r = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/x-www-form-urlencoded" if form else "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=8) as a: return a.status, json.loads(a.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None
    except Exception: return 0, None


def _auth():
    """anonymous account, made once and kept in settings.json (0600)"""
    if _tok["id"] and time.time() < _tok["until"]: return True
    s = settings(); rt = s.get("love_rt")
    if rt:
        code, j = _http("POST", f"https://securetoken.googleapis.com/v1/token?key={KEY}", f"grant_type=refresh_token&refresh_token={rt}", form=True)
        if code == 200 and j: _tok.update(id=j["id_token"], until=time.time() + int(j.get("expires_in", 3600)) - 120); return True
        if code not in (400, 403): return False                 # offline: try later; 400/403: the account is gone, make a new one
    code, j = _http("POST", f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={KEY}", {"returnSecureToken": True})
    if code != 200 or not j: return False
    save_setting("love_rt", j["refreshToken"]); save_setting("love_uid", j["localId"]); save_setting("love_joined", False)
    _tok.update(id=j["idToken"], until=time.time() + int(j.get("expiresIn", 3600)) - 120)
    return True


def _node(path, app=None): return f"{DB}/apps/{app or APP}/{path}.json?auth={_tok['id']}"
def _day(t=None): return time.strftime("%Y-%m-%d", time.gmtime((t or time.time()) + 3 * 3600))   # OWO days run on East Africa time, like the phones
NOW = {".sv": "timestamp"}


COSTLY = set("UG KE TZ RW BI SS ET SO DJ ER SD CD CG CM CF TD GA GQ NG GH CI SN ML BF NE GN SL LR TG BJ GM GW MR CV ZM ZW MW MZ AO NA BW LS SZ MG KM MU ZA EG LY TN DZ MA IN PK BD NP LK MM KH LA PH ID VN AF YE HT BO PG".split())
def data_costly():
    """where people count megabytes (the phone's list): the only places for a joke about data bundles"""
    c = _country(); return c == "?" or c in COSTLY


def _country():
    """2 letters from the computer's time zone (Linux) or its region (Windows). Never its language: "English (US)" is not America"""
    try:
        z = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1]
        for line in open("/usr/share/zoneinfo/zone.tab", encoding="utf-8"):
            p = line.split("\t")
            if len(p) > 2 and p[2].strip() == z: return p[0]
    except OSError: pass
    if platform.system() == "Windows":      # Windows knows the country itself ("UG"); its language names ("English_United States") don't
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(16)
            if ctypes.windll.kernel32.GetUserDefaultGeoName(buf, 16) and len(buf.value) == 2: return buf.value.upper()
        except Exception: pass
    return "?"


def _system():
    if platform.system() == "Linux":
        try:
            for line in open("/etc/os-release", encoding="utf-8"):
                if line.startswith("PRETTY_NAME="): return line.split("=", 1)[1].strip().strip('"')[:60]
        except OSError: pass
        return "Linux"
    if platform.system() == "Windows": return f"Windows {platform.release()}"[:60]
    return (platform.system() or "?")[:60]


def _installed():
    here = os.path.dirname(os.path.abspath(__file__))
    if platform.system() == "Windows" and "\\WindowsApps\\" in here: return "store"   # Microsoft Store: the Store updates it, never itself
    return "deb" if here.startswith("/usr/share/") else "windows" if platform.system() == "Windows" else "source"


def _bump(field, n=1):
    if not sharing(): return
    with lock:
        d = settings().get("love_days", {}); t = _day()
        row = d.setdefault(t, {}); row[field] = row.get(field, 0) + n
        for k in sorted(d)[:-KEEP_DAYS]: d.pop(k)
        save_setting("love_days", d)


def _send_days():
    if not sharing(): return
    with lock: d = dict(settings().get("love_days", {}))
    uid = settings().get("love_uid")
    for day, r in sorted(d.items(), reverse=True):
        if (r.get("o", 0), r.get("s", 0), r.get("u", 0)) == (r.get("so", -1), r.get("ss", -1), r.get("su", -1)): continue
        row = {"v": VERSION[:20], "c": _country()[:3], "m": _system(), "a": 0, "o": min(r.get("o", 0), 1000), "s": min(r.get("s", 0), 10000),
               "u": min(r.get("u", 0), 86400), "i": _installed(), "t": NOW}
        code, _ = _http("PUT", _node(f"days/{day}/{uid}"), row)
        if code != 200: return
        with lock:
            dd = settings().get("love_days", {})
            if day in dd: dd[day].update(so=row["o"], ss=row["s"], su=row["u"]); save_setting("love_days", dd)


def _run(job):
    if OFF: return
    def go():
        try:
            if _auth(): job()
        except Exception: pass
    threading.Thread(target=go, daemon=True).start()


def opened():
    """the app was opened: count it, say hello once ever, send the day"""
    _bump("o")
    save_setting("opens", int(settings().get("opens", 0)) + 1)
    def job():
        if settings().get("love_want_sites"): _send_wants()
        if sharing() and not settings().get("love_joined"):
            if _http("PUT", _node(f"users/{settings().get('love_uid')}"), NOW)[0] in (200, 401, 403): save_setting("love_joined", True)
        _send_days(); _invites(); _send_crashes()
    _run(job)


_last_send = [0.0]
def beat():
    """called by the window every 3 s while it is in front: live now + time used"""
    global _busy
    _bump("u", BEAT)
    if _busy or OFF: return
    _busy = True
    def go():
        global _busy
        try:
            if _auth():
                if sharing(): _http("PUT", _node(f"live/{settings().get('love_uid')}"), NOW)
                if time.time() - _last_send[0] > 60: _last_send[0] = time.time(); _send_days(); _invites(); _send_crashes()
        except Exception: pass
        finally: _busy = False
    threading.Thread(target=go, daemon=True).start()


def saved():
    """a file was saved (video or song): one more for "Saves" """
    _bump("s"); _run(_send_days)


# ------------------------------------------------------------ invites + keepsakes (same Firebase nodes and rules as the phones)
#   invites/codes/<CODE> = uid · invites/to/<uid> = inviter · invites/by/<inviter>/<uid> = {p, t}
#   fair play: invites/dev/<uid> = this computer's tag (once), invites/thanked/<tag> (one thank-you per computer, ever),
#   invites/fair/<inviter tag>/<friend tag> = {p, t}: what keepsakes count. 5 friends = Silver Pin, 20 = Gold Crown.
ABC = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
FAIR_FROM = 1796936400000
_invite_check = [0.0]


def _code_for(uid, salt):
    import hashlib
    h = hashlib.sha256(f"{uid}#{salt}".encode()).digest()
    return "".join(ABC[h[i] % len(ABC)] for i in range(5))


def dev():
    """this computer's OWO tag: salted hash of its machine id (never the id itself). Same tag after a reinstall."""
    import hashlib
    raw = os.environ.get("OWO_LOVE_DEV", "")
    if not raw:
        for f in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try: raw = open(f).read().strip(); break
            except OSError: pass
    if not raw and platform.system() == "Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                raw = winreg.QueryValueEx(k, "MachineGuid")[0]
        except Exception: pass
    return hashlib.sha256(f"owo-fair-pc#{raw}".encode()).digest()[:10].hex() if raw else ""


def _say_dev(me):
    uid = settings().get("love_uid")
    if settings().get("love_dev_for") == uid: return True
    ok = _http("PUT", f"{DB}/invites/dev/{uid}.json?auth={_tok['id']}", me)[0] == 200 or \
         _http("GET", f"{DB}/invites/dev/{uid}.json?auth={_tok['id']}")[1] == me
    if ok: save_setting("love_dev_for", uid)
    return ok


def _invites():
    """claim a code once, then refresh the friends count (at most every 10 minutes)"""
    if not sharing(): return
    if time.time() - _invite_check[0] < 600: return
    _invite_check[0] = time.time()
    uid, tok = settings().get("love_uid"), _tok["id"]
    if not settings().get("love_code"):
        for salt in range(6):
            code = _code_for(uid, salt)
            if _http("PUT", f"{DB}/invites/codes/{code}.json?auth={tok}", uid)[0] == 200 or \
               _http("GET", f"{DB}/invites/codes/{code}.json?auth={tok}")[1] == uid:
                save_setting("love_code", code); break
    k, j = _http("GET", f"{DB}/invites/by/{uid}.json?auth={tok}")
    if k == 200:
        j = j or {}
        save_setting("love_brought", len(j)); save_setting("love_legacy", sum(1 for v in j.values() if 0 < (v or {}).get("t", 0) < FAIR_FROM))
    me = dev()
    if me and _say_dev(me):
        k1, a = _http("GET", f"{DB}/invites/fair/{me}.json?auth={tok}&shallow=true")
        k2, b = _http("GET", f"{DB}/invites/fair/u{uid}.json?auth={tok}&shallow=true")
        if k1 == 200 and k2 == 200: save_setting("love_fair", len(a or {}) + len(b or {}))


def refresh_invites(force=False):
    if force: _invite_check[0] = 0
    _run(_invites)


def friends(): s = settings(); return int(s.get("love_fair", 0)) + int(s.get("love_legacy", 0))


def invite_state():
    s = settings(); n = friends(); tier = 20 if n >= 20 else 5 if n >= 5 else 0
    return {"code": s.get("love_code"), "friends": n, "tier": tier, "can_thank": not s.get("love_invited"),
            "line": f"👑 Gold Crown holder · {n} friends brought" if n >= 20 else f"Silver Pin holder · {n} of 20 to the Gold Crown 👑" if n >= 5 else f"{n} of 5 friends to your Silver Pin"}


def new_keepsake():
    """5 or 20 when a keepsake was reached since this app last celebrated one (shown once), else 0"""
    n = friends(); tier = 20 if n >= 20 else 5 if n >= 5 else 0
    if tier > int(settings().get("keep_shown", 0)): save_setting("keep_shown", tier); return tier
    return 0


def redeem(typed):
    """a friend's code typed here: None = thanked, else the reason to show (runs in the caller's thread)"""
    code = "".join(ch for ch in str(typed).upper() if ch in ABC)
    if len(code) != 5: return "Codes have 5 letters and numbers."
    if OFF or not _auth(): return "No internet right now. Try again in a bit."
    uid, tok = settings().get("love_uid"), _tok["id"]
    k, who = _http("GET", f"{DB}/invites/codes/{code}.json?auth={tok}")
    if k != 200 or not who: r = "Hmm, nobody has that code. Check it with your friend?"
    elif who == uid: r = "That's your own code. Nice try 😄"
    else:
        me = dev()
        inv = ""
        if me:
            k2, t2 = _http("GET", f"{DB}/invites/dev/{who}.json?auth={tok}")
            inv = t2 if k2 == 200 and t2 else ""
        if me and inv == me: r = "That's your own code. Nice try 😄"
        elif me and not _say_dev(me): r = "No internet right now. Try again in a bit."
        else:
            stamp = lambda: {"p": APP, "t": NOW}
            body = {f"to/{uid}": who, f"by/{who}/{uid}": stamp()}
            if me: body[f"thanked/{me}"] = who; body[f"fair/{inv or 'u' + who}/{me}"] = stamp()
            r = None if _http("PATCH", f"{DB}/invites.json?auth={tok}", body)[0] == 200 else "This computer has already thanked a friend."
    if r is None or r.startswith("This computer has already"): save_setting("love_invited", True)
    return r


# ------------------------------------------------------------ letters to STAR + STAR's replies (same nodes and rules as the phones)
#   feedback/<uid>_<ms> = {p, m, r, v, c, d, t} · fbLast/<uid> (one letter a minute) · fbPing (content-free "a letter arrived")
#   replies/<uid>/<ms> = {m, q, t}: readable only by this computer, shown once
def pending_letters(): return len(settings().get("love_fb", []))


def _send_letters():
    while True:
        q = settings().get("love_fb", [])
        if not q: return True
        it = q[0]
        msg = {"p": APP, "m": it["m"], "r": it.get("r", ""), "v": VERSION[:20], "c": _country()[:3], "d": _system(), "t": NOW}
        uid = settings().get("love_uid")
        body = {f"feedback/{uid}_{it['at']}": msg, f"fbLast/{uid}": NOW, "fbPing": NOW}
        if _http("PATCH", f"{DB}/.json?auth={_tok['id']}", body)[0] != 200: return False   # offline, or a letter in the last minute: later
        with lock:
            q = settings().get("love_fb", [])
            if q and q[0].get("at") == it["at"]: save_setting("love_fb", q[1:])


def letter(message, reach=""):
    """save the letter, then try to send it now: True = it reached STAR, False = it waits for the internet"""
    m = str(message).strip()[:1000]
    if len(m) < 2: return False
    with lock: save_setting("love_fb", settings().get("love_fb", []) + [{"m": m, "r": str(reach).strip()[:120], "at": int(time.time() * 1000)}])
    if OFF: return False
    try: return bool(_auth() and _send_letters())
    except Exception: return False


_reply_check = [0.0]
def replies():
    """STAR's replies not shown yet (checked at most once a minute); unsent letters get another go too"""
    if OFF or time.time() - _reply_check[0] < 50: return []   # the page asks every 61 s
    _reply_check[0] = time.time()
    try:
        if not _auth(): return []
        if pending_letters(): _send_letters()
        k, j = _http("GET", f"{DB}/replies/{settings().get('love_uid')}.json?auth={_tok['id']}")
        seen = set(settings().get("love_replies_seen", []))
        return [{"id": rid, "m": r.get("m", ""), "q": r.get("q", "")} for rid, r in sorted((j or {}).items()) if rid not in seen and isinstance(r, dict)] if k == 200 else []
    except Exception: return []


def reply_read(rid):
    with lock: save_setting("love_replies_seen", list(set(settings().get("love_replies_seen", [])) | {str(rid)}))


# ------------------------------------------------------------ crash notes (same crashes/ + crLast/ nodes as the phones)
# A short note about what broke and where in OWO's code; links, emails, numbers and file paths are blanked out first.
MAX_NOTES = 5
_said = set()          # one note per kind of error per run (a broken loop must not flood)
OURS = ("app.py", "core.py", "engine.py", "mark.py", "love.py", "updater.py", "peek.py", "index.html", "owo.js", "groove.js")


def scrub(s):
    import re
    s = str(s or "")
    s = re.sub(r"[a-zA-Z][a-zA-Z0-9+.-]*://\S+", "<link>", s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", s)
    s = re.sub(r"(?:[A-Za-z]:\\|/)(?:[^\s'\"<>:]+[\\/])+([^\s'\"<>:\\/]+)", lambda m: m.group(1) if m.group(1).split(".")[0] + "." + m.group(1).split(".")[-1] in OURS or m.group(1) in OURS else "<file>", s)
    s = re.sub(r"\+?\d[\d \-]{5,}\d", "<number>", s)
    return s


def crash(error, where, stack, fatal=False):
    """keep a note (sent next time there's internet); fatal = the app is closing because of it"""
    key = (str(error)[:120], str(where)[:120])
    if key in _said: return
    _said.add(key)
    note = {"at": int(time.time() * 1000), "e": scrub(error)[:300], "w": scrub(where)[:200], "s": scrub(stack)[:3000], "v": VERSION[:20], "sent": False, "seen": not fatal}
    try:
        with lock: save_setting("love_crashes", (settings().get("love_crashes", []) + [note])[-MAX_NOTES:])
    except Exception: pass
    if not fatal: _run(_send_crashes)


def py_crash(etype, e, tb, where_default="python"):
    import traceback
    frames = traceback.extract_tb(tb) if tb else []
    ours = [f for f in frames if os.path.basename(f.filename) in OURS]
    w = f"{os.path.basename(ours[-1].filename)}:{ours[-1].name}:{ours[-1].lineno}" if ours else where_default
    crash(f"{etype.__name__}: {e}", w, "".join(traceback.format_exception(etype, e, tb))[-3000:])


def install_crash_catcher():
    """every uncaught Python error, in the main thread or any other, becomes a note"""
    import sys
    prev = sys.excepthook
    def main_hook(t, e, tb):
        try:
            py_crash(t, e, tb)
            with lock:
                n = settings().get("love_crashes", [])
                if n: n[-1]["seen"] = False; save_setting("love_crashes", n)   # the app is going down: say sorry next open
        except Exception: pass
        prev(t, e, tb)
    sys.excepthook = main_hook
    def thread_hook(a):
        try: py_crash(a.exc_type, a.exc_value, a.exc_traceback, f"thread {getattr(a.thread, 'name', '?')}")
        except Exception: pass
    threading.excepthook = thread_hook


def crashed_last_time():
    """the app closed because of an error last time and the person hasn't been told (once)"""
    with lock:
        n = settings().get("love_crashes", []); any_ = any(not x.get("seen") for x in n)
        if any_:
            for x in n: x["seen"] = True
            save_setting("love_crashes", n)
    return any_


def _send_crashes():
    if not sharing(): return
    while True:
        n = settings().get("love_crashes", [])
        it = next((x for x in n if not x.get("sent")), None)
        if not it: return True
        uid = settings().get("love_uid")
        body = {f"crashes/{uid}_{it['at']}": {"p": APP, "e": it["e"], "w": it["w"], "s": it["s"], "v": it["v"], "d": _system(), "a": 0, "t": NOW},
                f"crLast/{uid}": NOW}
        if _http("PATCH", f"{DB}/.json?auth={_tok['id']}", body)[0] != 200: return False      # offline, or one a minute: later
        with lock:
            n = settings().get("love_crashes", [])
            for x in n:
                if x.get("at") == it["at"]: x["sent"] = True
            save_setting("love_crashes", n)


# ------------------------------------------------------------ the phone's love card, cheer, "who sent you OWO?" and the ADD A SITE tally
LIVE_S = 30          # a beat within 30 s = using it now (same window as the phones)
_counts = {"live": None, "all": None}

def count():
    """(using now, all-time) computers + phones together, fetched now (caller's thread); None when unknown"""
    if OFF or not _auth(): return _counts
    since = int((time.time() - LIVE_S) * 1000)
    for name, path, q in (("live", "live", '&orderBy="$value"&startAt=' + str(since)), ("all", "users", "&shallow=true")):
        got = [_http("GET", _node(path, a) + q) for a in APPS]
        if all(k == 200 for k, _ in got): _counts[name] = sum(len(j or {}) for _, j in got)      # half an answer would look like people left
    return _counts


def brought(): return int(settings().get("love_brought", 0))
def new_friends():
    """friends who joined since the last cheer; marks them cheered (shown once)"""
    n, s = brought(), int(settings().get("love_cheered", 0))
    if n > s: save_setting("love_cheered", n); return n - s
    return 0


def should_ask_invite():
    """a new install (first week, never asked, not already thanked): ask once for a friend's code"""
    s = settings(); first = s.get("first_open") or time.time()
    if not s.get("first_open"): save_setting("first_open", first)
    return not s.get("invite_asked") and not s.get("love_invited") and time.time() - first < 7 * 86400 and int(s.get("opens", 0)) >= 2
def asked_invite(): save_setting("invite_asked", True)


APPS = ("owo-tikpc", "owo-tik") if APP == "owo-tikpc" else (APP,)      # the love tracker: phones and computers in one number
SITES_APP = "owo-tik" if APP == "owo-tikpc" else APP      # sites people want go in TIK's one tally (phones + computers)
def want_site(site):
    """the person added a site: tally its NAME only (never the link). Sent even with counts off, like the phones."""
    with lock: save_setting("love_want_sites", sorted(set(settings().get("love_want_sites", [])) | {site}))
    _run(_send_wants)

def _send_wants():
    import re
    for site in list(settings().get("love_want_sites", [])):
        key = site.lower().replace(".", ",")
        ok = not re.match(r"^[a-z0-9-]+(,[a-z0-9-]+)+$", key) or len(key) > 80 or \
             _http("PUT", f"{DB}/apps/{SITES_APP}/sites/{key}/{settings().get('love_uid')}.json?auth={_tok['id']}", NOW)[0] in (200, 401, 403)
        if ok:
            with lock: save_setting("love_want_sites", [x for x in settings().get("love_want_sites", []) if x != site])
