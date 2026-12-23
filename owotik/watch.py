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

PROBE_JS = """(function(){var o=[];
  document.querySelectorAll('video,audio').forEach(function(m){try{var s=m.currentSrc||m.src;if(s&&s.indexOf('blob:')!==0)o.push('P'+s);
    m.querySelectorAll('source').forEach(function(x){if(x.src)o.push('P'+x.src)})}catch(e){}});
  ['og:video:secure_url','og:video:url','og:video','og:audio','twitter:player:stream'].forEach(function(k){
    var e=document.querySelector('meta[property="'+k+'"],meta[name="'+k+'"]');if(e&&e.content)o.push('M'+e.content)});
  return JSON.stringify(o)})()"""
NUDGE_JS = """document.querySelectorAll('video,audio').forEach(function(m){try{m.muted=true;m.volume=0;if(m.paused){var p=m.play();if(p&&p.catch)p.catch(function(){})}}catch(e){}})"""

# the card at the bottom of the browser window (TIK's look, laid over the site's page)
BAR_JS = r"""(function(){ if (document.getElementById('owo-tik-bar')) return;
  var b=document.createElement('div'); b.id='owo-tik-bar';
  b.style.cssText='position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:2147483647;background:#fff;color:#121212;'+
    'border-radius:22px;box-shadow:0 12px 40px rgba(0,0,0,.35);padding:12px 18px;font:15px system-ui,sans-serif;text-align:center;width:min(460px,92vw)';
  b.innerHTML='<div id="owo-tik-s" style="font:600 20px cursive;color:#121212">press play \u25B6  OWO\u2019s watching for the video</div>'+
    '<div style="color:#8A867F;font-size:12px;margin-top:3px">If the site asks you to sign in, that stays in TIK on this computer.</div>'+
    '<button id="owo-tik-go" style="display:none;margin-top:10px;width:100%;border:0;border-radius:24px;background:#FF4A2B;color:#fff;font:700 15px system-ui;padding:12px;cursor:pointer">%SAVE%</button>';
  document.documentElement.appendChild(b);
  document.getElementById('owo-tik-go').onclick=function(){ this.textContent='Saving\u2026'; window.pywebview.api.save_it(); };
})()"""
GOT_JS = """(function(){var s=document.getElementById('owo-tik-s'),g=document.getElementById('owo-tik-go');
  if(s){s.textContent='got it! \U0001F3AC';s.style.color='#2E9E5B'} if(g)g.style.display='block'})()"""


def _cookie_header(win):
    try:
        out = []
        for c in win.get_cookies() or []:
            for k, m in c.items(): out.append(f"{k}={m.value}")
        return "; ".join(out)
    except Exception: return ""


def _headers(win, at):
    h = [f"Referer:{at}", "Origin:" + at.split("://")[0] + "://" + at.split("://", 1)[-1].split("/")[0]]
    try:
        ua = win.evaluate_js("navigator.userAgent")
        if ua: h.append("User-Agent:" + ua)
    except Exception: pass
    ck = _cookie_header(win)
    if ck: h.append("Cookie:" + ck)
    return h


class _Catch:
    """what one page plays: requests seen on the wire + the players' sources and share tags"""
    def __init__(self, kind): self.kind, self.wire, self.tagged = kind, [], []
    def on_request(self, req):
        u = getattr(req, "url", "") or ""
        if engine.MEDIA.search(u) and u not in self.wire: self.wire.append(u)
    def poll(self, win, nudge=False):
        try:
            if nudge: win.evaluate_js(NUDGE_JS)
            r = win.evaluate_js(PROBE_JS)
            for x in json.loads(r or "[]"):
                if x not in self.tagged: self.tagged.append(x)
        except Exception: pass
    def pick(self):
        return engine.pick_media([t[1:] for t in self.tagged if t[0] == "P"], [t[1:] for t in self.tagged if t[0] == "M"], list(self.wire), self.kind)


class WatchApi:
    def __init__(self, w): self._w = w
    def save_it(self): threading.Thread(target=self._w.finish, daemon=True).start()


class Watch:
    """a visible browser window; done(page, kind) runs once the person clicks Save with TIK"""
    def __init__(self, page, kind, done):
        self.page, self.kind, self.done, self.caught, self.closed = page, kind, done, False, False
        self.c = _Catch(kind)
        self.win = webview.create_window(f"Open in TIK · {engine.host(page)}", page, js_api=WatchApi(self), width=1000, height=780, min_size=(520, 520))
        self.win.events.request_sent += self.c.on_request
        self.win.events.loaded += self._bar
        self.win.events.closed += lambda: setattr(self, "closed", True)
        threading.Thread(target=self._loop, daemon=True).start()

    def _bar(self):
        try:
            self.win.evaluate_js(BAR_JS.replace("%SAVE%", "Save the sound with TIK" if self.kind == "audio" else "Save with TIK"))
            if self.caught: self.win.evaluate_js(GOT_JS)
        except Exception: pass

    def _loop(self):
        time.sleep(1.5)
        while not self.closed:
            self.c.poll(self.win)
            if not self.caught and self.c.pick():
                self.caught = True
                try: self.win.evaluate_js(GOT_JS)
                except Exception: pass
            time.sleep(0.8)

    def finish(self):
        media = self.c.pick()
        if not media: return
        at = self.win.get_current_url() or self.page                    # the page that played it (after any redirect)
        try: title = self.win.evaluate_js("document.title") or ""
        except Exception: title = ""
        if not title or title.startswith("http"): title = engine.host(self.page)
        engine.remember(self.page, media, title, _headers(self.win, at))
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
        try: title = win.evaluate_js("document.title") or ""
        except Exception: title = ""
        return media, title, _headers(win, win.get_current_url() or page)
    finally:
        try: win.destroy()
        except Exception: pass
