"""OPEN IN TIK + the ADD A SITE sniffer (the phone's WatchActivity.kt and Sites.kt).

OPEN IN TIK: some sites (Reddit, at times Instagram/X/Facebook) only show a public post to a real browser.
This is a plain, VISIBLE browser window: the person sees the post, presses play (or signs in if the site asks),
and TIK notes the video file the page itself plays. "Save with TIK" hands it to the usual download.
Nothing is clicked or solved for the person; sign-ins stay in TIK's own browser storage on this computer.

THE SNIFFER: for a site the person added, a hidden window opens the page, nudges its players to start (muted)
and catches the media file they load, so yt-dlp can fetch it with the page as Referer and the page's cookies.
"""
import json, threading, time
import webview
import engine
from core import room

# what the page's players point at, the one being watched first (read only). Many sites (Reddit) keep the player in a closed-off box
# inside the page ("shadow root"), so those are looked into as well. U = the page's address: another post = start again
PROBE_JS = """(function(){var o=['U'+location.href],l=[];
  function url(s){try{return s?new URL(s,location.href).href:''}catch(e){return ''}}
  function ok(s){s=url(s);return s.indexOf('http')===0?s:''}
  function walk(r,host){r.querySelectorAll('*').forEach(function(e){try{
    if(e.shadowRoot)walk(e.shadowRoot,e);
    if(e.tagName!=='VIDEO'&&e.tagName!=='AUDIO')return;
    var s=ok(e.currentSrc)||ok(e.src);
    if(!s)e.querySelectorAll('source').forEach(function(x){s=s||ok(x.src)});
    if(!s&&host)s=ok(host.getAttribute('src'));
    var b=(host||e).getBoundingClientRect(),h=Math.max(0,Math.min(b.bottom,innerHeight)-Math.max(b.top,0)),w=Math.max(0,Math.min(b.right,innerWidth)-Math.max(b.left,0));
    if(s)l.push([s,h*w+(!e.paused&&e.currentTime>0?1e9:0)])}catch(x){}})}
  walk(document,null);l.sort(function(a,b){return b[1]-a[1]});l.forEach(function(x){o.push('P'+x[0])});
  ['og:video:secure_url','og:video:url','og:video','og:audio','twitter:player:stream'].forEach(function(k){
    var e=document.querySelector('meta[property="'+k+'"],meta[name="'+k+'"]');if(e&&e.content)o.push('M'+e.content)});
  return JSON.stringify(o)})()"""
NUDGE_JS = """(function(){function all(r){var a=[];r.querySelectorAll('*').forEach(function(e){if(e.tagName==='VIDEO'||e.tagName==='AUDIO')a.push(e);if(e.shadowRoot)a=a.concat(all(e.shadowRoot))});return a}
  all(document).forEach(function(m){try{m.muted=true;m.volume=0;if(m.paused){var p=m.play();if(p&&p.catch)p.catch(function(){})}}catch(e){}})})()"""

# The card at the bottom of the browser window (TIK's look, laid over the site's page). Sent again every round: it appears as soon as the page
# does, comes back if the page wipes it, and answers with [the page's title, the browser's name] once its button was clicked. Built piece by piece: strict sites (Reddit) forbid the
# short ways (eval, HTML from text) and let their page call nothing of ours, so the click is asked for from here.
CARD_JS = r"""(function(got,save){ if (location.protocol.indexOf('http')!==0||!document.body) return '';
  var W='press play \u25B6  OWO\u2019s watching for the video',b=document.getElementById('owo-tik-bar'),s,g;
  function el(tag,id,css,text){var e=document.createElement(tag);if(id)e.id=id;e.style.cssText=css;e.textContent=text;return e}
  if(!b){
    b=el('div','owo-tik-bar','position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:2147483647;background:#fff;color:#121212;'+
      'border-radius:22px;box-shadow:0 12px 40px rgba(0,0,0,.35);padding:12px 18px;font:15px system-ui,sans-serif;text-align:center;width:min(460px,92vw)','');
    b.appendChild(el('div','owo-tik-s','font:600 20px cursive;color:#121212',W));
    b.appendChild(el('div','','color:#8A867F;font-size:12px;margin-top:3px','If the site asks you to sign in, that stays in TIK on this computer.'));
    g=el('button','owo-tik-go','display:none;margin-top:10px;width:100%;border:0;border-radius:24px;background:#FF4A2B;color:#fff;font:700 15px/20px system-ui;padding:12px 0;height:auto;min-height:0;box-sizing:content-box;cursor:pointer',save);
    g.onclick=function(){ this.textContent='Saving\u2026'; this.dataset.go='1'; };
    b.appendChild(g); b.dataset.got='0'; document.documentElement.appendChild(b);
  }
  s=document.getElementById('owo-tik-s'); g=document.getElementById('owo-tik-go');
  if(b.dataset.got!==got){ b.dataset.got=got; delete g.dataset.go; g.textContent=save;
    s.textContent=got==='1'?'got it! \uD83C\uDFAC':W; s.style.color=got==='1'?'#2E9E5B':'#121212'; g.style.display=got==='1'?'block':'none'; }
  return g.dataset.go?JSON.stringify([document.title,navigator.userAgent]):''})"""


def _run(win, js):
    """Runs a script in the page, plainly. Not the window library's own evaluate_js (it uses eval(), which strict sites forbid) nor run_js (it
    waits until the page has finished loading, and a heavy page takes its time). Plain letters only: an emoji would get the end cut off."""
    if not win.events.shown.wait(15): return None
    return win.gui.evaluate_js("".join(c if ord(c) < 128 else json.dumps(c)[1:-1] for c in js), win.uid, False)


def _cookie_header(win):
    try:
        out = []
        for c in win.get_cookies() or []:
            for k, m in c.items(): out.append(f"{k}={m.value}")
        return "; ".join(out)
    except Exception: return ""


def _headers(win, at, ua=None):
    h = [f"Referer:{at}", "Origin:" + at.split("://")[0] + "://" + at.split("://", 1)[-1].split("/")[0],
         "Accept:*/*"]                                                       # "a file, please": Reddit answers a browser-like request with a web page around it
    try:
        ua = ua or _run(win, "navigator.userAgent")
        if ua: h.append("User-Agent:" + ua)
    except Exception: pass
    ck = _cookie_header(win)
    if ck: h.append("Cookie:" + ck)
    return h


class _Catch:
    """what one page plays: requests seen on the wire + the players' sources and share tags"""
    def __init__(self, kind): self.kind, self.wire, self.tagged, self.spot, self.good, self.moved = kind, [], [], "", None, False
    def on_request(self, req):
        u = getattr(req, "url", "") or ""
        if engine.MEDIA.search(u) and u not in self.wire: self.wire.append(u)
    def poll(self, win, nudge=False):
        try:
            if nudge: _run(win, NUDGE_JS)
            r = _run(win, PROBE_JS)
            now = json.loads(r or "[]")
            if not now: return
            at = now[0][1:].split("#")[0].split("?")[0]
            if self.spot and at != self.spot: self.wire, self.good, self.moved = [], None, True      # moved on to another post: what the last one played doesn't count any more
            self.spot, self.tagged = at, now[1:]                          # the players as they are right now, the watched one first
            self.good = self._best() or self.good
        except Exception: pass
    def pick(self): return self._best() or self.good
    def _best(self):
        return engine.pick_media([t[1:] for t in self.tagged if t[0] == "P"], [t[1:] for t in self.tagged if t[0] == "M"], list(self.wire), self.kind)


class Watch:
    """a visible browser window; done(page, kind) runs once the person clicks Save with TIK"""
    def __init__(self, page, kind, done):
        self.page, self.kind, self.done, self.caught, self.closed = page, kind, done, False, False
        self.c = _Catch(kind)
        size = room(1000, 780)
        self.win = webview.create_window(f"Open in TIK · {engine.host(page)}", page, width=size[0], height=size[1], min_size=(520, 520))
        self.win.events.request_sent += self.c.on_request
        self.win.events.closed += lambda: setattr(self, "closed", True)
        threading.Thread(target=self._loop, daemon=True).start()

    def _card(self):
        """the card as it should be now; [title, browser] once its button was clicked"""
        save = "Save the sound with TIK" if self.kind == "audio" else "Save with TIK"
        try: return json.loads(_run(self.win, f"{CARD_JS}('{int(self.caught)}','{save}')") or "null")
        except Exception: return None

    def _loop(self):
        time.sleep(0.8)
        while not self.closed:
            self.c.poll(self.win)
            if self.c.moved: self.c.moved = self.caught = False
            self.caught = self.caught or bool(self.c.pick())
            for _ in range(3):
                if self.closed: return
                said = self._card()
                if said: self.finish(*said); break
                time.sleep(0.25)

    def finish(self, title="", ua=None):
        media = self.c.pick()
        if not media: return
        at = self.win.get_current_url() or self.page                    # the page that played it (after any redirect)
        if not title or title.startswith("http"): title = engine.host(self.page)
        engine.remember(self.page, media, title, _headers(self.win, at, ua))
        self.closed = True
        try: self.win.destroy()
        except Exception: pass
        self.done(self.page, self.kind)


def sniff(page, kind, wait=22):
    """ADD A SITE: open the page out of sight and catch what it plays. (media, title, headers) or None"""
    c = _Catch(kind)
    win = webview.create_window("OWO TIK sniffer", page, hidden=True, width=1080, height=1920)
    win.events.request_sent += c.on_request
    try:
        t0, n, enough_at = time.time(), 0, None
        time.sleep(1.2)
        while time.time() - t0 < wait:
            c.poll(win, nudge=True); n += 1
            enough = any(t[0] == "P" for t in c.tagged) or any("m3u8" in u or "mpd" in u for u in c.wire)
            if enough and n >= 4:
                enough_at = enough_at or time.time()
                if time.time() - enough_at >= 1.5: break                     # 1.5 s more for better ones, then stop
            time.sleep(0.5)
        media = c.pick()
        print(f"sniffer {engine.host(page)}: player={sum(t[0] == 'P' for t in c.tagged)} wire={len(c.wire)} -> {(media or '')[:80]}", flush=True)
        if not media: return None
        try: title = _run(win, "document.title") or ""
        except Exception: title = ""
        return media, title, _headers(win, win.get_current_url() or page)
    finally:
        try: win.destroy()
        except Exception: pass
