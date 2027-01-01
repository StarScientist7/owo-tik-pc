"""OWO's mark on saved videos (same look and moves as the phone app's Mark.kt, prototype owo-kit/demos/tik_watermark.py):
an OWO face in the top-right corner for the first and last 3 seconds (STAR, 2026-12-23), with "OWO TIK" sliding out of it both
times; the video ENDS with the name out. Only those two ends are made again: the middle is copied untouched (ends()), which is
many times faster. Videos that can't be cut that way are made again whole, with the same look. White on dark corners, near-black
on bright ones. Videos over 5 minutes are left alone. No sound, no extra screens. Anything goes wrong -> the original video is kept as it was.
The switch in ⚙ only unlocks at the Silver Pin (5 friends)."""
import json, os, re, shutil, subprocess, tempfile, threading, time
from core import settings, save_setting, NOWIN
import love

FRIENDS_TO_UNLOCK = 5
FPS, SECS, SS = 30, 3.2, 2                      # animated for SECS, then the last frame repeats; SS = drawn at 2x, then shrunk (smooth edges)
DIM, FULL, SIZE = 0.5, 0.92, 0.052              # resting / name-out opacity; face height = 5.2 % of the video's width (STAR's pick "C")
MAX_SECS, EDGE, INK = 300, 3.0, (20, 20, 20)     # STAR: no mark past 5 min; the mark shows EDGE s at each end; dark-mark colour
SHORT = 6.5                                     # clips up to this keep the mark and its name the whole time
TAG = "OWO TIK mark"                            # written into the file, so a video is never marked twice
HERE = os.path.dirname(os.path.abspath(__file__))


def unlocked(): return love.friends() >= FRIENDS_TO_UNLOCK
def on(): return settings().get("mark", True) is not False or not unlocked()      # can only be off once unlocked
def set_on(v):
    if v or unlocked(): save_setting("mark", bool(v))


def _cl(x): return max(0.0, min(1.0, x))
def _ease(x): return 1 - (1 - _cl(x)) ** 3
def _inout(x): x = _cl(x); return 3 * x * x - 2 * x * x * x
def _out_at(t, D):
    """how far the name is out (0..1) at t in a video of D s (0 = unknown: no closing moves)"""
    if 0 < D <= SHORT: return _ease((t - 0.15) / 0.25)
    e = t - (D - EDGE)
    if D > 0 and e >= 0: return _ease((e - 0.35) / 0.35)
    return _ease((t - 0.15) / 0.25) if t < 2.2 else 1 - _inout((t - 2.2) / 0.3)
def _opacity_at(t, D):
    if 0 < D <= SHORT: return DIM + (FULL - DIM) * _ease((t - 0.05) / 0.25)
    e = t - (D - EDGE)
    if D > 0 and e >= 0: return FULL * _ease(e / 0.3)
    return FULL * (_ease(t / 0.25) if t < 2.6 else 1 - _inout((t - 2.6) / 0.35))


def frames(W, d, D=0.0, dark=False):
    """draws the top-right corner region for a W-wide video as PNGs f000..f095 (start) and o000.. (the last EDGE+0.1 s) in d;
    returns (region width, region height, outro start in s or None)"""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    ih = max(14, round(SIZE * W)); margin = round(0.045 * W); pad = max(4, ih // 5)
    s = SS
    src = Image.open(os.path.join(HERE, "owo_mark.png")).convert("RGBA")
    M = src.resize((round(src.width * ih * s / src.height), ih * s), Image.LANCZOS)
    if dark: M = Image.merge("RGBA", [Image.new("L", M.size, c) for c in INK] + [M.getchannel("A")])
    f = ImageFont.truetype(os.path.join(HERE, "ui", "grotesk.ttf"), round(ih * 0.62 * s))
    try: f.set_variation_by_axes([700])
    except Exception: pass
    bb = f.getbbox("OWO TIK"); N = Image.new("RGBA", (bb[2] - bb[0] + 4 * s, bb[3] - bb[1] + 4 * s), (0, 0, 0, 0))
    ImageDraw.Draw(N).text((2 * s - bb[0], 2 * s - bb[1]), "OWO TIK", font=f, fill=INK + (255,) if dark else (255, 255, 255, 255))
    gap = round(ih * 0.22) * s
    rw = min(W, round((M.width + gap + N.width) / s) + margin + 2 * pad); rh = margin + ih + 2 * pad
    w, h = rw * s, rh * s; R = w - margin * s; top = margin * s
    os_ = D - EDGE - 0.1 if D > SHORT else None
    todo = [("f%03d.png" % fi, fi / FPS) for fi in range(int(FPS * SECS))]
    if os_ is not None: todo += [("o%03d.png" % k, os_ + k / FPS) for k in range(int((EDGE + 0.1) * FPS) + 1)]
    poses, saved = {}, {}                                    # most moments look the same as the one before: each pose is drawn once
    def pose(o):
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        mx = R - M.width - (gap + N.width) * o; edge = mx + M.width
        nx = edge + gap - (N.width + gap) * (1 - o)
        vis = int(nx + N.width - edge)                       # the name only shows right of the face's edge (the mask)
        if vis > 0:
            part = N.crop((N.width - min(vis, N.width), 0, N.width, N.height))
            layer.alpha_composite(part, (int(max(nx, edge)), int(top + (M.height - N.height) / 2)))
        layer.alpha_composite(M, (int(mx), top))
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        glow = layer.getchannel("A").filter(ImageFilter.GaussianBlur(max(2, ih / 12) * s)).point(lambda v: int(v * (0.45 if dark else 0.35)))
        if dark: sh = Image.new("RGBA", (w, h), (255, 255, 255, 0))      # dark mark: a soft light glow instead of a shadow
        sh.putalpha(glow)
        sh.alpha_composite(layer); return sh.resize((rw, rh), Image.LANCZOS)
    for name, t in todo:
        o, k = _out_at(t, D), _opacity_at(t, D); to = os.path.join(d, name)
        if (o, k) in saved: shutil.copyfile(saved[o, k], to); continue
        if o not in poses: poses[o] = pose(o)
        fr = poses[o].copy(); fr.putalpha(fr.getchannel("A").point(lambda v: int(v * k)))
        fr.save(to, compress_level=1); saved[o, k] = to
    return rw, rh, os_


def _dark_for(ff, path, secs, start=0):
    """STAR: dark mark on bright videos, light on dark. Average brightness of the top-right corner at 5 moments (0..1) > 0.62"""
    try:
        from concurrent.futures import ThreadPoolExecutor
        def look(k):
            t = start + (secs * (2 * k + 1) / 10 if secs > 0 else 0)
            r = subprocess.run([ff, "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                                "-vf", "crop=iw*0.4:ih*0.18:iw*0.6:0,scale=32:8,format=gray", "-f", "rawvideo", "-"],
                               capture_output=True, timeout=20, creationflags=NOWIN)
            return sum(r.stdout) / len(r.stdout) / 255 if r.stdout else None
        with ThreadPoolExecutor(5) as five: vals = [v for v in five.map(look, range(5)) if v is not None]
        return bool(vals) and sum(vals) / len(vals) > 0.62
    except Exception: return False


def _info(path):
    from engine import tool, run
    p = tool("ffprobe")
    if not p: return None
    r = run([p, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,bit_rate,codec_name,pix_fmt:stream_side_data=rotation:stream_tags=rotate:format=duration,bit_rate:format_tags=comment",
             "-of", "json", path], timeout=60)
    try:
        j = json.loads(r.stdout); st = j["streams"][0]; fm = j.get("format", {})
        w, h = int(st["width"]), int(st["height"])
        rot = abs(int(float((st.get("side_data_list") or [{}])[0].get("rotation", 0) or st.get("tags", {}).get("rotate", 0) or 0)))
        if rot in (90, 270): w, h = h, w
        bps = int(st.get("bit_rate") or 0) or int(int(fm.get("bit_rate") or 0) * 0.92)       # the picture's share when only the total is known
        return {"codec": st.get("codec_name"), "pix": st.get("pix_fmt"), "rot": rot, "w": w, "h": h, "secs": float(fm.get("duration") or 0), "bps": bps, "comment": (fm.get("tags") or {}).get("comment", "")}
    except Exception: return None


def encoders():
    """fastest first: the computer's video chip (Intel/AMD on Linux via VA-API; NVIDIA, Intel, AMD or Windows' own on Windows),
    then plain software (x264), which works everywhere. The one that worked last time is tried first."""
    import glob, sys
    if sys.platform.startswith("win"): hw = ["h264_nvenc", "h264_qsv", "h264_amf", "h264_mf"]
    elif sys.platform.startswith("linux"): hw = ["vaapi:" + d for d in sorted(glob.glob("/dev/dri/renderD*"))]
    else: hw = ["h264_videotoolbox"]
    if os.environ.get("OWO_MARK_ENC"): return [os.environ["OWO_MARK_ENC"]]          # tests
    last = settings().get("mark_enc")
    order = ([last] if last in hw else []) + [e for e in hw if e != last] + ["x264"]
    return order


def _encoder(enc, rate):
    """(input options, end of the picture filter, video encoder options) for one encoder"""
    b = ["-b:v", str(rate), "-maxrate", str(int(rate * 1.5)), "-bufsize", str(rate * 2)]
    if enc.startswith("vaapi:"): return ["-vaapi_device", enc[6:]], "format=nv12,hwupload", ["-c:v", "h264_vaapi", "-qp", "24"]   # fixed quality: every chip has it (Intel's often has nothing else)
    if enc == "h264_nvenc": return [], "format=yuv420p", ["-c:v", "h264_nvenc", "-preset", "p4"] + b
    if enc in ("h264_qsv", "h264_amf", "h264_mf", "h264_videotoolbox"): return [], "format=nv12", ["-c:v", enc] + b
    return [], "format=yuv420p", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", str(int(rate * 1.5)), "-bufsize", str(rate * 2)]


def _packets(path):
    """[(shown at s, is a key frame, lasts s)] of every picture in the file, in the order they are shown"""
    from engine import tool, run
    r = run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,duration_time,flags", "-of", "json", path], timeout=60)
    return sorted((float(p["pts_time"]), "K" in p["flags"], float(p.get("duration_time") or 0)) for p in json.loads(r.stdout)["packets"])


def _fresh_start(ff, path, t):
    """is the key frame at t a real fresh start (IDR)? Then nothing after it leans on pictures before it, and the video can be cut there"""
    r = subprocess.run([ff, "-v", "error", "-ss", f"{t + 0.001:.6f}", "-i", path, "-map", "0:v:0", "-c", "copy", "-frames:v", "1", "-bsf:v", "h264_mp4toannexb", "-f", "h264", "-"],
                       capture_output=True, timeout=30, creationflags=NOWIN).stdout
    o = r.find(b"\0\0\1")
    while 0 <= o < len(r) - 3:
        if r[o + 3] & 31 in (1, 5): return r[o + 3] & 31 == 5            # the first piece of picture decides
        o = r.find(b"\0\0\1", o + 3)
    return False


def _as_is(ff):
    """the option that keeps every picture at its own moment, no copies and no drops (its name changed in ffmpeg 5.1)"""
    v = re.search(r"version \D?(\d+)\.(\d+)", subprocess.run([ff, "-version"], capture_output=True, text=True, errors="replace", timeout=20, creationflags=NOWIN).stdout)
    return ["-vsync" if v and (int(v[1]), int(v[2])) < (5, 1) else "-fps_mode", "passthrough"]


def _ff(args, cancelled, tick=None):
    """runs ffmpeg, stops it at once on cancel; tick(seconds done)"""
    p = subprocess.Popen(args[:1] + ["-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-stats_period", "0.2"] + args[1:], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", creationflags=NOWIN)
    for line in p.stdout:
        if cancelled(): p.kill(); break
        if tick and line.startswith("out_time_us="):
            try: tick(int(line.split("=")[1]) / 1e6)
            except ValueError: pass
    err = p.stderr.read(); p.wait()
    if p.returncode != 0 and not cancelled(): print("mark ends, ffmpeg:", err[-500:])
    return p.returncode == 0 and not cancelled()


def ends(ff, path, dst, i, dark, d, progress, cancelled):
    """the fast way: cut the video at two key frames, put the mark on the first and last piece only, join them again around the
    untouched middle. True = dst is ready; False = this video needs the whole-video way (the reason is printed)"""
    t0 = time.time()
    def no(why):
        if not cancelled(): print(f"mark: whole video instead ({why})")
        return False
    if i["codec"] != "h264" or i["pix"] not in ("yuv420p", "yuvj420p"): return no(f"{i['codec']} {i['pix']}")
    if i["rot"]: return no("turned")
    if i["w"] % 2 or i["h"] % 2: return no("odd size")
    if i["secs"] <= SHORT: return no("short")
    was = _packets(path)
    if len(was) < 10 or abs(was[0][0]) > 0.1: return no("odd start")
    D = was[-1][0] + (was[-1][2] or 1 / FPS)                          # when the picture ends (the sound may run on a little)
    edge = EDGE + 0.05; keys = [t for t, k, _ in was if k]
    k1 = next((t for t in keys if t >= edge), None); k2 = next((t for t in reversed(keys) if t <= D - edge), None)
    if k1 is None or k2 is None or k2 <= k1 or k1 + (D - k2) > D * 0.7: return no("too short between")   # nothing worth keeping in between
    if not _fresh_start(ff, path, k1) or not _fresh_start(ff, path, k2): return no("no clean cut")
    f = lambda n: os.path.join(d, n)
    if not _ff([ff, "-i", path, "-map", "0:v:0", "-c", "copy", "-f", "segment", "-segment_times", f"{k1 - 0.01:.6f},{k2 - 0.01:.6f}",
                "-bsf:v", "h264_mp4toannexb,dump_extra=freq=keyframe",      # every jump point carries its own settings, so skipping around never lands on the marked ends' ones
                "-reset_timestamps", "1", "-segment_format", "mp4", "-segment_format_options", "video_track_timescale=90000", f("p%d.mp4")], cancelled): return no("cut")
    if not all(os.path.exists(f(f"p{n}.mp4")) for n in range(3)) or os.path.exists(f("p3.mp4")): return no("pieces")
    os_ = frames(i["w"], d, D, dark)[2]
    done, secs, ok, as_is = [0.0, 0.0], [k1, D - k2], [False, False], _as_is(ff)
    many = [sum(t < k1 - 0.001 for t, _, _ in was), sum(t >= k2 - 0.001 for t, _, _ in was)]      # pictures in each end
    def tick(n, t): done[n] = max(done[n], min(1.0, t / secs[n])); progress(0.9 * (done[0] * secs[0] + done[1] * secs[1]) / sum(secs))
    def one(n):                                                       # both ends are tiny: plain software, a little finer than usual so they look like the middle
        pic = ["-framerate", str(FPS)] + (["-i", f("f%03d.png")] if n == 0 else ["-itsoffset", f"{os_ - k2:.6f}", "-i", f("o%03d.png")])
        ok[n] = _ff([ff, "-i", f(f"p{n * 2}.mp4")] + pic + ["-filter_complex", "[0:v][1:v]overlay=main_w-overlay_w:0:eof_action=repeat:format=yuv420,format=yuv420p[v]", "-map", "[v]",
                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-enc_time_base", "1:90000"] + as_is + ["-frames:v", str(many[n]), "-video_track_timescale", "90000", f("ab"[n] + ".mp4")], cancelled, lambda t: tick(n, t))
    jobs = [threading.Thread(target=one, args=(n,), daemon=True) for n in (0, 1)]
    for j in jobs: j.start()
    for j in jobs: j.join()
    if not all(ok): return no(f"ends {ok}")
    with open(f("list.txt"), "w") as l: l.write(f"ffconcat version 1.0\nfile a.mp4\nduration {k1:.6f}\nfile p1.mp4\nduration {k2 - k1:.6f}\nfile b.mp4\nduration {D - k2:.6f}\n")
    join = lambda audio: _ff([ff, "-f", "concat", "-safe", "0", "-i", f("list.txt"), "-i", path, "-map", "0:v:0", "-map", "1:a?", "-map_metadata", "1", "-c:v", "copy"] + audio +
                             ["-video_track_timescale", "90000", "-metadata", "comment=" + TAG, "-movflags", "+faststart", dst], cancelled)
    if not join(["-c:a", "copy"]) and (cancelled() or not join(["-c:a", "aac", "-b:a", "192k"])): return no("join")
    # every picture must sit exactly where it sat in the original, or sound and picture drift apart
    now = _packets(dst); off = max((abs(a[0] - b[0]) for a, b in zip(was, now)), default=9)
    if len(now) != len(was) or off > 0.005: return no(f"out of step: {len(was)} -> {len(now)} pictures, {off:.3f} s")
    print(f"mark: ends {k1:.1f} + {D - k2:.1f} s of {D:.0f} s, in {time.time() - t0:.1f} s"); return True


def apply(path, progress=lambda f: None, cancelled=lambda: False):
    """marks the video at path; returns the marked file's path (an .mp4), or path untouched if switched off / anything fails"""
    if not on(): return path
    from engine import tool
    i = _info(path); ff = tool("ffmpeg")
    if not i: print("mark: can't read", path)
    if not i or not ff or i["w"] < 64 or i["h"] < 64 or TAG in i["comment"]: return path
    if i["secs"] > MAX_SECS: return path                                 # long videos: saved as they are (STAR, 2026-12-23)
    d = tempfile.mkdtemp(prefix="owo-tik-mark-")
    dst = os.path.splitext(path)[0] + ".owo-part.mp4"
    far, tell = [0.0], progress
    def progress(f): far[0] = max(far[0], f); tell(far[0])             # the bar never walks back, even when the fast way gives up
    try:
        dark = _dark_for(ff, path, i["secs"]); fast = False
        try: fast = ends(ff, path, dst, i, dark, d, progress, cancelled)
        except Exception as e: print("mark ends:", repr(e))
        if cancelled(): return path
        os_ = None if fast else frames(i["w"], d, i["secs"], dark)[2]
        if os_ is None: inputs, graph = [], "[0:v][1:v]overlay=main_w-overlay_w:0:eof_action=repeat:format=yuv420"
        else:                                                           # the start frames until the outro, then the outro frames
            inputs = ["-framerate", str(FPS), "-itsoffset", f"{os_:.3f}", "-i", os.path.join(d, "o%03d.png")]
            graph = (f"[0:v][1:v]overlay=main_w-overlay_w:0:eof_action=repeat:format=yuv420:enable='lt(t,{os_:.3f})'[a];"
                     f"[a][2:v]overlay=main_w-overlay_w:0:eof_action=repeat:format=yuv420:enable='gte(t,{os_:.3f})'")
        rate = int(min(16e6, max(1.5e6, (i["bps"] or i["w"] * i["h"] * 30 * 0.08) * 1.1)))     # about the original's size
        def go(enc, audio):
            pre, tail, vc = _encoder(enc, rate)
            args = [ff, "-y", "-v", "error", "-nostats", "-progress", "pipe:1"] + pre + ["-i", path, "-framerate", str(FPS), "-i", os.path.join(d, "f%03d.png")] + inputs + [
                    "-filter_complex", f"{graph},scale=trunc(iw/2)*2:trunc(ih/2)*2,{tail}[v]",
                    "-map", "[v]", "-map", "0:a?"] + (["-t", f"{i['secs']:.3f}"] if i["secs"] > 0 else []) + vc + audio + \
                   ["-metadata", "comment=" + TAG, "-movflags", "+faststart", dst]
            p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=NOWIN)
            for line in p.stdout:
                if cancelled():
                    p.kill(); break
                if line.startswith("out_time_us=") and i["secs"] > 0:
                    try: progress(min(1.0, int(line.split("=")[1]) / 1e6 / i["secs"]))
                    except ValueError: pass
            p.wait(); err = p.stderr.read()
            if p.returncode != 0 and not cancelled(): print(f"mark ({enc}):", err[-800:])
            return p.returncode == 0
        ok = fast
        for enc in [] if fast else encoders():
            # some sounds can't be copied into MP4: then they're re-made as AAC
            ok = go(enc, ["-c:a", "copy"]) or (not cancelled() and go(enc, ["-c:a", "aac", "-b:a", "192k"]))
            if ok or cancelled(): break
        if ok and not fast and settings().get("mark_enc") != enc: save_setting("mark_enc", enc)      # the one that worked goes first next time
        if cancelled() or not ok: return path
        o = _info(dst)
        if not o or (i["secs"] > 0 and abs(o["secs"] - i["secs"]) > 1.5): return path        # the marked copy must play as long as the original
        final = os.path.splitext(path)[0] + ".mp4"
        os.replace(dst, final)
        if final != path:
            try: os.remove(path)
            except OSError: pass
        return final
    except Exception as e:
        print("mark failed:", e); return path
    finally:
        shutil.rmtree(d, ignore_errors=True)
        if os.path.exists(dst):
            try: os.remove(dst)
            except OSError: pass
