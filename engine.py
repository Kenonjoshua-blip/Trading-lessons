"""Render a voiced 1080x1920 trading lesson video from a JSON lesson spec.

usage: python3 engine.py lessons/lesson_01.json out.mp4 [--stills]
needs: kokoro-onnx soundfile numpy pillow, ffmpeg, and tts/kokoro.onnx + tts/voices.bin
(see README.md for the download commands).
"""
import json, math, os, random, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
if not os.path.exists(FONT):
    FONT = os.path.join(HERE, "Poppins-Bold.ttf")
F_TITLE = ImageFont.truetype(FONT, 84)
F_KICK = ImageFont.truetype(FONT, 40)
F_CAP = ImageFont.truetype(FONT, 66)
F_TAG = ImageFont.truetype(FONT, 38)
COL = {"green": (38, 214, 140), "red": (255, 62, 62), "blue": (40, 150, 255),
       "gold": (255, 210, 60), "white": (245, 245, 245), "purple": (190, 110, 255)}
WHITE, GOLD = COL["white"], COL["gold"]
VOICE, SPEED, GAP, LEAD = "am_michael", 1.1, 0.45, 0.5


def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def lerp(a, b, u): return a + (b - a) * u

def scale(c, a): return tuple(int(v * max(0, min(1, a))) for v in c)


class Lesson:
    def __init__(self, spec):
        self.s = spec
        random.seed(spec.get("seed", 1))
        closes = spec["closes"]
        self.N = len(closes)
        cand, prev = [], spec.get("first_open", closes[0] - 2)
        for i, c in enumerate(closes):
            o = prev + random.uniform(-0.5, 0.5)
            h = max(o, c) + random.uniform(0.8, 2.3)
            l = min(o, c) - random.uniform(0.8, 2.3)
            cand.append([o, h, l, c]); prev = c
        for k, v in spec.get("candle_overrides", {}).items():   # {"5": {"h": 90, "l": 70, "o": 72}}
            i = int(k)
            for key, idx in (("o", 0), ("h", 1), ("l", 2), ("c", 3)):
                if key in v: cand[i][idx] = v[key]
            cand[i][1] = max(cand[i][1], cand[i][0], cand[i][3])
            cand[i][2] = min(cand[i][2], cand[i][0], cand[i][3])
        self.cand = cand
        a = spec.get("ma_alpha", 0.33); ema = []
        for c in closes: ema.append(c if not ema else ema[-1] + a * (c - ema[-1]))
        self.ema = ema
        for k in spec.get("wick_to_ma", []):
            self.cand[k][2] = min(self.cand[k][2], ema[k] - 0.8)
        lo = min(c[2] for c in cand); hi = max(c[1] for c in cand)
        pad = (hi - lo) * 0.08
        self.lo, self.hi = lo - pad, hi + pad
        self.x0, self.x1 = 110, 990
        self.dx = (self.x1 - self.x0) / max(1, self.N - 1)
        self.y0, self.y1 = 610, 1430   # chart top/bottom in px

    def px(self, i): return self.x0 + i * self.dx
    def py(self, p): return self.y1 - (p - self.lo) / (self.hi - self.lo) * (self.y1 - self.y0)
    def ma_y_at_x(self, x):
        i = (x - self.x0) / self.dx
        i0 = int(max(0, min(self.N - 2, math.floor(i)))); u = max(0, min(1, i - i0))
        return self.py(lerp(self.ema[i0], self.ema[i0 + 1], u))
    def anchor_y(self, i, anchor):
        o, h, l, c = self.cand[int(round(i))]
        if anchor == "ma": return self.ma_y_at_x(self.px(i))
        if anchor == "high": return self.py(h)
        if isinstance(anchor, (int, float)): return self.py(anchor)
        return self.py(l)


# ---------------- audio + timeline ----------------
def make_audio(spec, workdir):
    from kokoro_onnx import Kokoro
    import soundfile as sf
    k = Kokoro(os.path.join(HERE, "tts", "kokoro.onnx"), os.path.join(HERE, "tts", "voices.bin"))
    beats, t, paths = spec["beats"], LEAD, []
    for n, b in enumerate(beats):
        a, sr = k.create(b["say"], voice=spec.get("voice", VOICE), speed=spec.get("speed", SPEED), lang="en-us")
        p = os.path.join(workdir, f"b{n}.wav"); sf.write(p, a, sr)
        dur = len(a) / sr
        b["_t0"], b["_speak"] = t, dur
        b["_t1"] = t + dur + b.get("hold", spec.get("gap", GAP))
        paths.append((p, t)); t = b["_t1"]
    spec["_dur"] = t + 0.6
    return paths

def fake_timeline(spec):
    t = LEAD
    for b in spec["beats"]:
        d = len(b["say"].split()) / 3.6
        b["_t0"], b["_speak"], b["_t1"] = t, d, t + d + b.get("hold", GAP); t = b["_t1"]
    spec["_dur"] = t + 0.6



# ---------------- sound design ----------------
SR = 24000

def _env(n, a=0.005, r=None):
    e = np.ones(n, np.float32)
    na = max(1, int(a * SR)); e[:na] = np.linspace(0, 1, na)
    if r: nr = min(n, int(r * SR)); e[-nr:] *= np.linspace(1, 0, nr)
    return e

def sfx(kind):
    rnd = np.random.default_rng(3)
    if kind == "pop":
        n = int(0.12 * SR); tt = np.arange(n) / SR
        f = 900 * np.exp(-tt * 18) + 250
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 30)).astype(np.float32) * 0.5
    if kind == "whoosh":
        n = int(0.5 * SR); tt = np.arange(n) / SR
        noise = rnd.standard_normal(n).astype(np.float32)
        k = 40; sm = np.convolve(noise, np.ones(k) / k, mode="same")      # soft low-pass
        env = np.sin(np.pi * tt / 0.5) ** 2
        return (sm * env * 1.4).astype(np.float32)
    if kind == "impact":
        n = int(0.7 * SR); tt = np.arange(n) / SR
        f = 110 * np.exp(-tt * 6) + 42
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 5)
        click = rnd.standard_normal(n) * np.exp(-tt * 60) * 0.4
        return ((body + click) * 0.8).astype(np.float32)
    if kind == "tick":
        n = int(0.05 * SR); tt = np.arange(n) / SR
        return (np.sin(2 * np.pi * 1700 * tt) * np.exp(-tt * 90) * 0.45).astype(np.float32)
    if kind == "ding":
        n = int(1.0 * SR); tt = np.arange(n) / SR
        w = sum(np.sin(2 * np.pi * f * tt) * g for f, g in ((1318.5, 0.5), (1975.5, 0.3), (2637, 0.12)))
        return (w * np.exp(-tt * 4) * 0.5).astype(np.float32)
    if kind == "notify":
        a = sfx("ding")[: int(0.25 * SR)] * 0.8
        b = sfx("ding")
        out = np.zeros(int(0.18 * SR) + len(b), np.float32); out[:len(a)] += a; out[int(0.18 * SR):] += b * 0.9
        return out
    return np.zeros(10, np.float32)


def music_bed(dur, bpm=96):
    n = int(dur * SR); tt = np.arange(n) / SR
    beat = 60 / bpm; out = np.zeros(n, np.float32)
    chords = [(220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (261.6, 329.6, 392.0), (196.0, 246.9, 293.7)]  # Am F C G
    bar = beat * 4
    for ci in range(int(dur / bar) + 1):
        ch = chords[ci % 4]; s0 = int(ci * bar * SR); s1 = min(n, int((ci + 1) * bar * SR))
        if s0 >= n: break
        seg = tt[s0:s1] - ci * bar
        env = np.minimum(1, seg / 0.4) * np.minimum(1, (bar - seg) / 0.4)
        pad = sum(np.sin(2 * np.pi * f * seg) + 0.5 * np.sin(2 * np.pi * f * 1.003 * seg) for f in ch) / 4.5
        bass = np.sin(2 * np.pi * ch[0] / 2 * seg) * 0.6
        out[s0:s1] += (pad * 0.55 + bass * 0.5) * env
    rnd = np.random.default_rng(1)
    k = int(0.3 * SR); kt = np.arange(k) / SR
    kick = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-kt * 20) + 45) / SR) * np.exp(-kt * 9)
    hat = rnd.standard_normal(int(0.04 * SR)) * np.exp(-np.arange(int(0.04 * SR)) / SR * 120) * 0.12
    hat = np.diff(hat, prepend=0)
    i = 0
    while i * beat < dur:
        p0 = int(i * beat * SR)
        e = min(n, p0 + k); out[p0:e] += kick[:e - p0] * 0.9
        h0 = int((i + 0.5) * beat * SR); e = min(n, h0 + len(hat))
        if h0 < n: out[h0:e] += hat[:e - h0]
        i += 1
    fade = np.minimum(1, np.minimum(tt / 1.0, (dur - tt) / 1.2))
    return out * fade


def sfx_events(spec):
    ev = []
    beats = spec["beats"]
    for n, b in enumerate(beats):
        if "camera" in b and n > 0: ev.append((b["_t0"], "whoosh", 0.35))
        for o in b.get("show", []):
            t_on = b["_t0"] + o.get("delay", 0); k = o["type"]
            if k == "bigtext": ev.append((t_on, "pop", 0.55))
            elif k == "burst": ev.append((t_on, "impact", 0.6))
            elif k == "magnify": ev.append((t_on, "whoosh", 0.45))
            elif k == "hook": ev.append((max(0.05, t_on - 0.3), "whoosh", 0.5)); ev.append((t_on + 0.05, "impact", 0.45))
            elif k == "cta": ev.append((t_on, "notify", 0.45))
            elif k == "follow": ev.append((t_on, "pop", 0.5))
            elif k == "quiz":
                rv = beats[o["reveal_beat"]]["_t0"]; cd0 = b["_t0"] + b["_speak"] + 0.1
                step = max(0.4, (rv - cd0) / 3)
                for j in range(3): ev.append((cd0 + j * step, "tick", 0.6))
                ev.append((rv, "ding", 0.55))
    return ev


def mix_audio(spec, voice_clips, path):
    import soundfile as sf
    n = int(spec["_dur"] * SR) + SR
    voice = np.zeros(n, np.float32)
    for p, t0 in voice_clips:
        a, sr = sf.read(p, dtype="float32")
        if a.ndim > 1: a = a.mean(1)
        s0 = int(t0 * SR); voice[s0:s0 + len(a)] += a[: n - s0]
    vr = np.sqrt(np.mean(voice[voice != 0] ** 2)) if np.any(voice) else 0.1
    mix = voice.copy()
    if spec.get("music", True):
        m = music_bed(n / SR)
        m *= (vr * spec.get("music_level", 0.16)) / (np.sqrt(np.mean(m ** 2)) + 1e-9)
        # duck the music while the voice speaks
        env = np.convolve(np.abs(voice), np.ones(2400) / 2400, mode="same")
        duck = 1 - 0.45 * np.clip(env / (vr + 1e-9), 0, 1)
        mix += m * duck
    for t0, kind, g in sfx_events(spec):
        w = sfx(kind) * g * vr / 0.12
        s0 = int(t0 * SR)
        if s0 < n: mix[s0:s0 + len(w)] += w[: n - s0]
    peak = np.max(np.abs(mix)) + 1e-9
    sf.write(path, (mix / peak * 0.9).astype(np.float32), SR)


# ---------------- drawing ----------------
def stickman(dr, x, y, s, t, color, mode="walk", face=1):
    w = max(2, int(6 * s))
    sw = math.sin(t * 10) if mode == "walk" else 0
    hip = (x, y - 46 * s); neck = (x, y - 92 * s)
    hc = (x + 4 * s * face, y - 112 * s); r = 17 * s
    dr.ellipse([hc[0] - r, hc[1] - r, hc[0] + r, hc[1] + r], outline=color, width=w)
    dr.line([neck, hip], fill=color, width=w)
    for k in (1, -1): dr.line([hip, (x + k * sw * 22 * s, y)], fill=color, width=w)
    if mode == "cheer":
        for k in (1, -1): dr.line([neck, (x + k * 26 * s, y - 135 * s)], fill=color, width=w)
    elif mode == "push":
        dr.line([neck, (x + 30 * s * face, y - 118 * s)], fill=color, width=w)
        dr.line([neck, (x + 36 * s * face, y - 100 * s)], fill=color, width=w)
    elif mode == "pushdown":
        dr.line([neck, (x + 30 * s * face, y - 70 * s)], fill=color, width=w)
        dr.line([neck, (x + 36 * s * face, y - 55 * s)], fill=color, width=w)
    else:
        for k in (1, -1): dr.line([neck, (x - k * sw * 22 * s, y - 52 * s)], fill=color, width=w)

def tag(dr, cx, cy, text, color, a=1.0):
    if a <= 0: return
    c = scale(color, a)
    bb = dr.textbbox((0, 0), text, font=F_TAG); tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cx = max(tw / 2 + 40, min(W - tw / 2 - 40, cx))
    dr.rounded_rectangle([cx - tw / 2 - 26, cy - th / 2 - 18, cx + tw / 2 + 26, cy + th / 2 + 18],
                         radius=16, outline=c, width=4, fill=(10, 10, 14))
    dr.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), text, font=F_TAG, fill=c)

def dashed(dr, x0, x1, y, color, w=4, dash=18):
    x = x0
    while x < x1:
        dr.line([(x, y), (min(x + dash, x1), y)], fill=color, width=w); x += dash * 1.8

def wrap_f(words, maxw, f):
    lines, cur = [], []
    for wd in words:
        if cur and f.getlength(" ".join(cur + [wd])) > maxw: lines.append(cur); cur = [wd]
        else: cur.append(wd)
    if cur: lines.append(cur)
    return lines


def wrap(words, maxw):
    lines, cur = [], []
    for wd in words:
        if cur and F_CAP.getlength(" ".join(cur + [wd])) > maxw: lines.append(cur); cur = [wd]
        else: cur.append(wd)
    if cur: lines.append(cur)
    return lines


def candle_sched(L, spec):
    """time each candle finishes appearing"""
    sched = [None] * L.N; shown = 0
    for b in spec["beats"]:
        upto = b.get("candles_to", shown - 1)
        new = list(range(shown, upto + 1))
        if new:
            span = max(0.3, b["_speak"]) * b.get("candle_pace", 0.9)
            for j, i in enumerate(new): sched[i] = b["_t0"] + span * (j + 1) / len(new)
            shown = upto + 1
    for i in range(L.N):
        if sched[i] is None: sched[i] = 99
    return sched


_FONTS = {}
def font(size):
    size = max(8, size)
    if size not in _FONTS: _FONTS[size] = ImageFont.truetype(FONT, size)
    return _FONTS[size]


def draw_magnify(dr, L, o, t, t_on, a):
    """Giant zoom-in candle that builds itself along a price path, with a live price line beside it."""
    i = o["at"]; op, hi, lo, cl = L.cand[i]
    path = o.get("path") or [op, lo, hi, cl]
    dur = o.get("dur", 3.0)
    u = max(0.0, min(1.0, (t - t_on - 0.3) / dur))
    px0, py0, px1, py1 = 70, 470, 1010, 1470
    grow = ease((t - t_on) / 0.35)
    cxm, cym = (px0 + px1) / 2, (py0 + py1) / 2
    bx0, by0 = lerp(cxm, px0, grow), lerp(cym, py0, grow)
    bx1, by1 = lerp(cxm, px1, grow), lerp(cym, py1, grow)
    dr.rounded_rectangle([bx0, by0, bx1, by1], radius=28, fill=(9, 10, 16), outline=scale(GOLD, a * 0.8), width=4)
    if grow < 0.95: return
    dr.text((px0 + 30, py0 + 22), "ZOOM IN", font=font(34), fill=scale(GOLD, a))
    pad = (max(path) - min(path)) * 0.15 + 0.5
    pmin, pmax = min(path) - pad, max(path) + pad
    top, bot = py0 + 110, py1 - 60
    def yy(p): return bot - (p - pmin) / (pmax - pmin) * (bot - top)
    # walk the path
    segs = len(path) - 1
    pos = u * segs; k = min(segs - 1, int(pos)); f = pos - k
    cur = lerp(path[k], path[k + 1], ease(f))
    visited = path[:k + 1] + [cur]
    rh, rl = max(visited), min(visited)
    # price line on the left: time vs price
    lx0, lx1 = px0 + 60, cxm - 40
    pts = []
    steps = 60
    for n in range(steps + 1):
        uu = u * n / steps
        pp = uu * segs; kk = min(segs - 1, int(pp)); ff = pp - kk
        pts.append((lerp(lx0, lx1, n / steps * u), yy(lerp(path[kk], path[kk + 1], ease(ff)))))
    if len(pts) > 1: dr.line(pts, fill=scale(WHITE, a * 0.7), width=4)
    # open line
    dr.line([(lx0, yy(op)), (px1 - 60, yy(op))], fill=scale((120, 120, 140), a), width=2)
    dr.text((lx0, yy(op) - 44), "OPEN", font=font(30), fill=scale((160, 160, 175), a))
    # the candle
    ccx = cxm + 190; bw = 70
    col = COL["green"] if cur >= op else COL["red"]
    dr.line([(ccx, yy(rh)), (ccx, yy(rl))], fill=scale(col, a), width=12)
    t0, b0 = yy(max(op, cur)), yy(min(op, cur))
    if b0 - t0 < 6: b0 = t0 + 6
    dr.rectangle([ccx - bw, t0, ccx + bw, b0], fill=scale(col, a))
    # moving price dot + link
    dx_, dy_ = pts[-1]
    dr.line([(dx_, dy_), (ccx - bw - 10, yy(cur))], fill=scale(GOLD, a * 0.5), width=2)
    for rr, al in ((26, 0.35), (14, 1.0)):
        dr.ellipse([dx_ - rr, dy_ - rr, dx_ + rr, dy_ + rr], fill=scale(GOLD, a * al))
    # labels once finished
    for lab in o.get("labels", []):
        if u >= lab.get("after", 1.0):
            pr = {"high": rh, "low": rl, "open": op, "close": cur}[lab["part"]]
            tag(dr, ccx + bw + 150, yy(pr), lab["text"], COL.get(lab.get("color", "gold"), GOLD), a)


UI_KINDS = {"magnify", "bigtext", "text", "hook", "quiz", "cta", "follow"}


def bubble(dr, cx, cy, w, h, fill, outline, tail="left"):
    dr.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=34, fill=fill, outline=outline, width=5)
    tx = cx - w / 2 + 90 if tail == "left" else cx + w / 2 - 90
    dr.polygon([(tx - 26, cy + h / 2 - 4), (tx + 26, cy + h / 2 - 4), (tx - 40, cy + h / 2 + 50)], fill=fill, outline=outline)
    dr.line([(tx - 24, cy + h / 2 - 3), (tx + 24, cy + h / 2 - 3)], fill=fill, width=8)


def rich_line(dr, cx, y, text, f, a, base=WHITE, hi=GOLD):
    """centered line; words wrapped in *stars* are gold"""
    words = text.split(" ")
    total = sum(f.getlength(w.strip("*") + " ") for w in words) - f.getlength(" ")
    x = cx - total / 2
    for w in words:
        col = hi if w.startswith("*") else base
        w2 = w.strip("*")
        dr.text((x + 5, y + 5), w2, font=f, fill=(0, 0, 0, int(200 * a)))
        dr.text((x, y), w2, font=f, fill=scale(col, a))
        x += f.getlength(w2 + " ")


def draw_ui_special(dr, L, o, t, t_on, t_off, a, beats):
    kind = o["type"]
    if kind == "hook":
        # dark card over the chart with punchy lines popping in
        dr.rounded_rectangle([50, 600, W - 50, 1440], radius=40, fill=(6, 7, 12, int(235 * a)), outline=scale(GOLD, a), width=5)
        lines = o["text"].split("\n")
        n = len(lines); size = o.get("size", 96)
        while size > 54 and max(font(size).getlength(l.replace("*", "")) for l in lines) > 900: size -= 4
        f = font(size)
        y0 = 1020 - n * (size + 24) / 2
        for k, ln in enumerate(lines):
            u = ease((t - t_on - 0.18 * k) / 0.25)
            if u <= 0: continue
            fk = font(int(size * (0.6 + 0.4 * u)))
            rich_line(dr, W / 2, y0 + k * (size + 24), ln, fk, a * u)
        if o.get("sub"):
            u = ease((t - t_on - 0.18 * n) / 0.3)
            rich_line(dr, W / 2, 1340, o["sub"], font(40), a * u, base=(170, 170, 185))
    elif kind == "quiz":
        b = o["_beat"]; rv = beats[o["reveal_beat"]]["_t0"]
        if t < rv: rich_line(dr, W / 2, 440, o.get("question", "WHAT HAPPENS *NEXT?*"), font(76), a)
        cards = [("A", o["a"], COL.get(o.get("a_color", "green"))), ("B", o["b"], COL.get(o.get("b_color", "red")))]
        for k, (letter, label, col) in enumerate(cards):
            u = ease((t - t_on - 0.25 - 0.15 * k) / 0.3)
            if u <= 0: continue
            x0 = 70 + k * 500; x1 = x0 + 440; y0 = 1250 + (1 - u) * 60; y1 = y0 + 170
            revealed = t >= rv
            right = (o["answer"] == letter.lower())
            dim = 0.35 if (revealed and not right) else 1.0
            pulse = 1 + (0.03 * math.sin(t * 9) if revealed and right else 0)
            cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
            hw, hh = (x1 - x0) / 2 * pulse, (y1 - y0) / 2 * pulse
            dr.rounded_rectangle([cx_ - hw, cy_ - hh, cx_ + hw, cy_ + hh], radius=30, fill=(10, 11, 18, int(240 * a)),
                                 outline=scale(col, a * u * dim), width=9 if (revealed and right) else 5)
            dr.ellipse([x0 + 26, cy_ - 46, x0 + 118, cy_ + 46], fill=scale(col, a * u * dim))
            dr.text((x0 + 72 - font(58).getlength(letter) / 2, cy_ - 40), letter, font=font(58), fill=(10, 10, 14))
            fl = font(44 if len(label) < 11 else 36)
            dr.text((x0 + 140, cy_ - 26), label, font=fl, fill=scale(WHITE, a * u * dim))
            if revealed:
                ru = ease((t - rv) / 0.3)
                mx, my = x1 - 40, y0 + 10
                if right:
                    dr.ellipse([mx - 38, my - 38, mx + 38, my + 38], fill=scale(COL["green"], ru))
                    dr.line([(mx - 18, my), (mx - 4, my + 16), (mx + 20, my - 16)], fill=(10, 10, 14), width=9)
                else:
                    dr.ellipse([mx - 38, my - 38, mx + 38, my + 38], fill=scale(COL["red"], ru * 0.8))
                    dr.line([(mx - 14, my - 14), (mx + 14, my + 14)], fill=(10, 10, 14), width=8)
                    dr.line([(mx - 14, my + 14), (mx + 14, my - 14)], fill=(10, 10, 14), width=8)
        # countdown 3-2-1 after the question is spoken
        cd0 = b["_t0"] + b["_speak"] + 0.1
        if cd0 <= t < rv:
            left = max(1, 3 - int((t - cd0) / max(0.4, (rv - cd0) / 3)))
            frac = ((t - cd0) / max(0.4, (rv - cd0) / 3)) % 1
            cx_, cy_, r = 540, 1150, 62
            dr.ellipse([cx_ - r, cy_ - r, cx_ + r, cy_ + r], fill=(10, 11, 18, 240), outline=(60, 60, 70), width=8)
            dr.arc([cx_ - r, cy_ - r, cx_ + r, cy_ + r], -90, -90 + 360 * (1 - frac), fill=GOLD, width=8)
            fs = font(int(70 * (1.25 - 0.25 * ease(frac * 3))))
            dr.text((cx_ - fs.getlength(str(left)) / 2, cy_ - 46), str(left), font=fs, fill=WHITE)
        if t >= rv:
            ru = ease((t - rv) / 0.3)
            rich_line(dr, W / 2, 1150, o.get("reveal_text", "DID YOU GET IT *RIGHT?*"), font(int(44 + 10 * ru)), a * ru)
    elif kind == "cta":
        u = ease((t - t_on) / 0.35)
        pulse = 1 + 0.03 * math.sin(t * 7)
        dr.rectangle([0, 600, W, 1460], fill=(0, 0, 0, int(150 * a * u)))
        cy_ = o.get("y", 980) + (1 - u) * 80
        bubble(dr, 540, cy_, 840 * pulse, 380 * pulse, (12, 13, 20, int(245 * a)), scale(GOLD, a * u))
        rich_line(dr, 540, cy_ - 150, o.get("top", "COMMENT"), font(50), a * u, base=(190, 190, 200))
        word = o["word"]; fw = font(118); ww = fw.getlength(word)
        dr.rounded_rectangle([540 - ww / 2 - 40, cy_ - 85, 540 + ww / 2 + 40, cy_ + 65], radius=26, fill=scale(GOLD, a * u))
        dr.text((540 - ww / 2, cy_ - 88), word, font=fw, fill=(12, 12, 16))
        rich_line(dr, 540, cy_ + 95, o.get("text", ""), font(46), a * u)
        # bouncing arrow toward the comment button (right side of the app)
        by = 1300 + abs(math.sin(t * 5)) * 30
        dr.polygon([(990, by + 60), (940, by), (1040, by)], fill=scale(GOLD, a * u))
        dr.rectangle([975, by - 70, 1005, by], fill=scale(GOLD, a * u))
    elif kind == "follow":
        u = ease((t - t_on) / 0.35); pulse = 1 + 0.04 * math.sin(t * 6)
        txt = o.get("text", "FOLLOW FOR THE NEXT LESSON"); f = font(44)
        tw = f.getlength(txt) + 90
        cy_ = o.get("y", 1490)
        dr.rounded_rectangle([540 - tw / 2 * pulse, cy_ - 46 * pulse, 540 + tw / 2 * pulse, cy_ + 46 * pulse], radius=46,
                             fill=scale((255, 45, 85), a * u))
        dr.text((540 - tw / 2 + 30, cy_ - 32), "+", font=font(54), fill=scale(WHITE, a * u))
        dr.text((540 - tw / 2 + 80, cy_ - 30), txt, font=f, fill=scale(WHITE, a * u))


def draw_overlay(dr, L, o, t, t_on, t_off):
    a = min(ease((t - t_on) / 0.45), 1.0 if t_off is None else ease((t_off - t) / 0.35))
    if a <= 0: return
    kind = o["type"]; color = COL.get(o.get("color", "gold"), GOLD)
    if kind == "level":
        y = L.py(o["price"]); i0 = o.get("from", 0); i1 = o.get("to", L.N - 1)
        x0, x1 = L.px(i0) - 30, L.px(i1) + 30
        xe = lerp(x0, x1, ease((t - t_on) / 0.7))
        if o.get("dashed"): dashed(dr, x0, xe, y, scale(color, a))
        else: dr.line([(x0, y), (xe, y)], fill=scale(color, a * 0.85), width=4)
        if o.get("label"):
            tag(dr, o.get("label_x", (x0 + x1) / 2), y + o.get("label_dy", 70), o["label"], color, a)
    elif kind == "zone":
        y0, y1 = L.py(o["top"]), L.py(o["bottom"])
        x0, x1 = L.px(o.get("from", 0)) - 25, L.px(o.get("to", L.N - 1)) + 25
        dr.rectangle([x0, y0, x1, y1], outline=scale(color, a), width=4)
        if o.get("label"):
            ly = y0 - 50 if o.get("label_pos") == "above" else y1 + 60
            tag(dr, o.get("label_x", (x0 + x1) / 2), ly, o["label"], color, a)
    elif kind == "ma":
        endx = lerp(L.px(0), L.px(o.get("to", L.N - 1)), ease((t - t_on) / 1.4))
        pts, x = [], L.px(o.get("from", 2))
        while x <= endx: pts.append((x, L.ma_y_at_x(x))); x += 6
        if len(pts) > 1: dr.line(pts, fill=scale(COL["blue"], a), width=9, joint="curve")
        if o.get("label"): tag(dr, o.get("label_x", 235), o.get("label_y", 1300), o["label"], COL["blue"], a)
    elif kind == "trendline":
        (i0, p0), (i1, p1) = o["p0"], o["p1"]
        u = ease((t - t_on) / 0.8)
        dr.line([(L.px(i0), L.py(p0)), (lerp(L.px(i0), L.px(i1), u), lerp(L.py(p0), L.py(p1), u))],
                fill=scale(color, a), width=6)
        if o.get("label"):
            la = o.get("label_at", i1 - 3); lp = p0 + (p1 - p0) * (la - i0) / (i1 - i0)
            tag(dr, L.px(la), L.py(lp) + o.get("label_dy", 70), o["label"], color, a)
    elif kind == "circle":
        i = o["at"]; cy = L.py(o["price"]) if "price" in o else L.py(sum(L.cand[int(i)][1:3]) / 2)
        r = o.get("r", 90) * (0.6 + 0.4 * ease((t - t_on) / 0.4)) * (1 + 0.04 * math.sin(t * 6))
        cx = L.px(i)
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=scale(color, a), width=7)
    elif kind == "tag":
        # label pointing at a candle part: at=index, price or part (high/low/open/close)
        i = o["at"]; parts = dict(zip(["open", "high", "low", "close"], L.cand[i]))
        p = parts[o["part"]] if "part" in o else o["price"]
        x, y = L.px(i) + (o.get("side", 1) * 16), L.py(p)
        dx, dy = o.get("dx", 190), o.get("dy", 0)
        tx, ty = x + dx, y + dy
        dr.line([(x, y), (tx - math.copysign(60, dx), ty)], fill=scale(color, a), width=4)
        dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=scale(color, a))
        tag(dr, tx + math.copysign(40, dx), ty, o["text"], color, a)
    elif kind == "arrow":
        i = o["at"]; tip_p = o.get("price", L.cand[i][3])
        ex, ey = L.px(i), L.py(tip_p); up = o.get("from_above", True)
        sy = -1 if up else 1
        tx, ty = ex + 140, ey + sy * 200
        dr.line([(tx - 30, ty - sy * 40), (ex + 22, ey + sy * 30)], fill=scale(color, a), width=6)
        dr.polygon([(ex + 10, ey + sy * 12), (ex + 14, ey + sy * 54), (ex + 44, ey + sy * 36)], fill=scale(color, a))
        if o.get("label"): tag(dr, tx, ty + sy * 10, o["label"], color, a)
    elif kind == "magnify":
        draw_magnify(dr, L, o, t, t_on, a)
    elif kind == "burst":
        i = o["at"]; parts = dict(zip(["open", "high", "low", "close"], L.cand[i]))
        p = parts[o["part"]] if "part" in o else o.get("price", L.cand[i][3])
        cx, cy = L.px(i), L.py(p)
        for rep in range(o.get("repeat", 2)):
            u = (t - t_on - rep * 0.5) / 0.6
            if not 0 <= u <= 1: continue
            r0, r1 = 20 + 90 * ease(u), 50 + 150 * ease(u)
            c = scale(color, (1 - u) * a)
            for k in range(14):
                ang = k * math.tau / 14 + 0.2
                dr.line([(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
                         (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))], fill=c, width=6)
            rr = 30 + 120 * ease(u)
            dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=c, width=4)
        tau = t - t_on
        if 0 <= tau <= 1.1:
            rnd = random.Random(int(cx * 7 + cy))
            for k in range(22):
                ang = rnd.uniform(0, math.tau); sp = rnd.uniform(250, 650)
                px_ = cx + math.cos(ang) * sp * tau; py_ = cy + math.sin(ang) * sp * tau + 500 * tau * tau
                r_ = rnd.uniform(4, 9) * (1 - tau / 1.1)
                pc = scale(color if k % 3 else WHITE, a * (1 - tau / 1.1))
                dr.ellipse([px_ - r_, py_ - r_, px_ + r_, py_ + r_], fill=pc)
    elif kind == "bigtext":
        u = (t - t_on) / 0.35
        pop = 1.0 if u >= 1 else 0.4 + 0.75 * ease(u) + 0.0
        if u < 1: pop = 0.4 + 0.8 * math.sin(min(1, u) * math.pi / 2) * (1.0 if u < 0.8 else 1)
        size = int(o.get("size", 110) * pop)
        f = font(size); txt = o["text"]
        tw = f.getlength(txt)
        x, y = o.get("x", W / 2) - tw / 2, o.get("y", 490) - size / 2
        dr.text((x + 6, y + 6), txt, font=f, fill=(0, 0, 0))
        dr.text((x, y), txt, font=f, fill=scale(color, a))
    elif kind == "text":
        tag(dr, o.get("x", W / 2), o.get("y", 470), o["text"], color, a)
    elif kind in ("hook", "quiz", "cta", "follow"):
        draw_ui_special(dr, L, o, t, t_on, t_off, a, o["_beats"])


def group_pos(L, g, t):
    """g: list of waypoints {t0, t1, at, anchor, mode}; returns x, y, mode or None"""
    prev = None
    for wp in g:
        if t < wp["_t0"]:
            break
        prev = wp
    if prev is None or prev.get("hide"): return None
    i_to = prev["at"]; anchor = prev.get("anchor", "low")
    src = prev.get("_from")
    u = ease((t - prev["_t0"]) / prev.get("travel", 1.6))
    x_to = L.px(i_to)
    if src is None:
        x_from = prev.get("enter_x", -80)
    else:
        x_from = L.px(src)
    x = lerp(x_from, x_to, u)
    ii = max(0, min(L.N - 1, (x - L.x0) / L.dx))
    if src is None and u < 1:
        y = L.anchor_y(i_to, anchor)
    elif anchor == "ma":
        y = L.ma_y_at_x(x)
    else:
        y = lerp(L.anchor_y(src if src is not None else i_to, anchor), L.anchor_y(i_to, anchor), u)
    mode = "walk" if u < 1 else prev.get("mode", "push")
    return x, y, mode


def build_groups(L, spec):
    groups = {"buyers": [], "sellers": []}
    for b in spec["beats"]:
        for name in ("buyers", "sellers"):
            if name in b:
                wp = dict(b[name]); wp["_t0"] = b["_t0"] + wp.get("delay", 0)
                if groups[name] and not groups[name][-1].get("hide"):
                    wp["_from"] = groups[name][-1]["at"]
                groups[name].append(wp)
    return groups


def camera_at(spec, t):
    beats = spec["beats"]; cur = {"zoom": 1.0}; prev = {"zoom": 1.0}; tc = -9
    for b in beats:
        if "camera" in b and t >= b["_t0"]:
            prev, cur, tc = cur, b["camera"], b["_t0"]
    u = ease((t - tc) / 0.8)
    def val(c, k, d): return c.get(k, d)
    return u, prev, cur


def shake_at(spec, L, t):
    amt = 0.0
    for b in spec["beats"]:
        for o in b.get("show", []):
            if o["type"] == "burst" or o.get("shake"):
                t_on = b["_t0"] + o.get("delay", 0)
                d = t - t_on
                if 0 <= d < 0.35: amt = max(amt, (1 - d / 0.35) * o.get("shake_px", 14))
    if amt <= 0: return 0, 0
    return math.sin(t * 91) * amt, math.cos(t * 77) * amt


def mood_at(spec, t):
    tint = {"bull": (0, 26, 14), "bear": (30, 0, 6), "neutral": (0, 0, 0), "gold": (26, 18, 0)}
    cur, prev, tc = "neutral", "neutral", -9
    for b in spec["beats"]:
        if "mood" in b and t >= b["_t0"]:
            prev, cur, tc = cur, b["mood"], b["_t0"]
    u = ease((t - tc) / 1.0)
    return tuple(lerp(p, c, u) for p, c in zip(tint[prev], tint[cur]))


BAND_MASK = None
def band_mask():
    global BAND_MASK
    if BAND_MASK is None:
        y = np.arange(H, dtype=np.float32)
        m = np.clip((y - 540) / 40, 0, 1) * np.clip((1500 - y) / 40, 0, 1)
        BAND_MASK = m[:, None, None]
    return BAND_MASK


def render_frame(L, spec, sched, groups, t, BG, DUST):
    beats = spec["beats"]
    chart = Image.new("RGB", (W, H), (0, 0, 0)); dc = ImageDraw.Draw(chart)
    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0)); du = ImageDraw.Draw(ui)

    # grid and price axis
    ga = ease(t / 0.8)
    rng = L.hi - L.lo
    step = [s_ for s_ in (1, 2, 5, 10, 20, 25, 50, 100) if rng / s_ <= 7][0]
    pv = math.ceil(L.lo / step) * step
    while pv <= L.hi:
        y = L.py(pv)
        dc.line([(60, y), (1000, y)], fill=scale((28, 32, 44), ga), width=2)
        dc.text((1008, y - 14), f"{pv:g}", font=font(24), fill=scale((85, 90, 110), ga))
        pv += step

    focus, f_alpha = None, 1.0
    for b in beats:
        if "focus" in b and t >= b["_t0"]:
            focus = set(b["focus"]) if b["focus"] else None
            f_alpha = ease((t - b["_t0"]) / 0.4)

    quiz_live = None
    for b in beats:
        for o in b.get("show", []):
            if o["type"] == "quiz" and b["_t0"] <= t < beats[o["reveal_beat"]]["_t0"]: quiz_live = b

    def overlays(layer):
        for b in beats:
            for o in b.get("show", []):
                is_ui = o["type"] in UI_KINDS
                if layer == "ui":
                    if not is_ui: continue
                    if quiz_live is not None and b is not quiz_live and o["type"] in ("bigtext", "text", "magnify"): continue
                else:
                    if is_ui or (o.get("layer", "back") == "back") != (layer == "back"): continue
                t_on = b["_t0"] + o.get("delay", 0)
                if t < t_on: continue
                t_off = beats[o["until_beat"]]["_t0"] if "until_beat" in o else None
                if t_off is not None and t > t_off: continue
                draw_overlay(du if is_ui else dc, L, o, t, t_on, t_off)
    overlays("back")

    last = None
    for i in range(L.N):
        s0 = sched[i] - 0.25
        if t < s0: continue
        last = i
        g = ease((t - s0) / 0.25)
        o, h, l, c = L.cand[i]
        col = COL["green"] if c >= o else COL["red"]
        if focus is not None and i not in focus: col = scale(col, lerp(1, 0.28, f_alpha))
        cc = lerp(o, c, g); hh = lerp(max(o, cc), h, g); ll = lerp(min(o, cc), l, g)
        x = L.px(i); bw = min(13, L.dx * 0.34)
        dc.line([(x, L.py(hh)), (x, L.py(ll))], fill=col, width=4)
        top, bot = L.py(max(o, cc)), L.py(min(o, cc))
        if bot - top < 4: bot = top + 4
        dc.rectangle([x - bw, top, x + bw, bot], fill=col)

    # live price tag on the newest candle
    if last is not None and spec.get("price_tag", True):
        o, h, l, c = L.cand[last]
        g = ease((t - (sched[last] - 0.25)) / 0.25); cc = lerp(o, c, g)
        col = COL["green"] if c >= o else COL["red"]
        y = L.py(cc)
        dashed(dc, L.px(last) + 16, 1000, y, scale(col, 0.6), w=2, dash=8)
        dc.rounded_rectangle([1000, y - 20, 1078, y + 20], radius=8, fill=col)
        dc.text((1008, y - 15), f"{cc:.1f}", font=font(26), fill=(10, 10, 14))
        pr = 7 + 4 * abs(math.sin(t * 4))
        dc.ellipse([L.px(last) - pr, L.py(c if g >= 1 else cc) - pr, L.px(last) + pr, L.py(c if g >= 1 else cc) + pr], outline=WHITE, width=2)

    overlays("front")

    zoom_on = False
    for b in beats:
        for o in b.get("show", []):
            if o["type"] in ("magnify", "cta", "hook") and t >= b["_t0"] + o.get("delay", 0):
                end = beats[o["until_beat"]]["_t0"] if "until_beat" in o else b["_t1"]
                if t < end - 0.3: zoom_on = True
    for name, color, off_y in ([] if zoom_on else (("buyers", WHITE, -4), ("sellers", COL["red"], -6))):
        lead = None
        for k in range(3):
            pos = group_pos(L, groups[name], t - k * 0.15)
            if pos is None: continue
            x, y, mode = pos
            x += (k - 1) * 50
            yy = y
            if mode == "cheer": yy -= abs(math.sin((t + k) * 8)) * 20
            if mode == "push" and name == "buyers": yy -= abs(math.sin((t + k) * 7)) * 10
            stickman(dc, x, yy + off_y, 0.95, t + k * 0.4, color, mode, face=1 if name == "buyers" else -1)
            if k == 1: lead = (x, yy + off_y)
        # speech bubble
        wp = None
        for w_ in groups[name]:
            if t >= w_["_t0"]: wp = w_
        if lead and wp and wp.get("shout") and t - wp["_t0"] < wp.get("shout_for", 3.0):
            sa = min(ease((t - wp["_t0"] - 0.4) / 0.25), ease((wp["_t0"] + wp.get("shout_for", 3.0) - t) / 0.25))
            if sa > 0:
                f = font(32); txt = wp["shout"]; tw = f.getlength(txt)
                bx, by = lead[0], lead[1] - (190 if name == "buyers" else 190)
                dc.rounded_rectangle([bx - tw / 2 - 20, by - 30, bx + tw / 2 + 20, by + 26], radius=18, fill=scale(color, sa))
                dc.polygon([(bx - 10, by + 24), (bx + 10, by + 24), (bx, by + 44)], fill=scale(color, sa))
                dc.text((bx - tw / 2, by - 24), txt, font=f, fill=(12, 12, 16))

    # camera: zoom toward a point + shake, applied to the chart band only
    u, prev, cur = camera_at(spec, t)
    def cam(c):
        z = c.get("zoom", 1.0)
        fx = L.px(c["at"]) if "at" in c else 540
        fy = L.py(c["price"]) if "price" in c else 1000
        return z, fx, fy
    z0, fx0, fy0 = cam(prev); z1, fx1, fy1 = cam(cur)
    z = lerp(z0, z1, u); fx = lerp(fx0, fx1, u); fy = lerp(fy0, fy1, u)
    sx, sy = shake_at(spec, L, t)
    if abs(z - 1) > 1e-3 or sx or sy:
        # keep the zoomed view inside the canvas
        hw, hh = 540 / z, 460 / z
        fx = min(max(fx, hw), W - hw); fy = min(max(fy, 540 + hh), 1500 - hh) if z > 1 else 1000
        if abs(z - 1) <= 1e-3: fx, fy = 540, 1000
        chart = chart.transform((W, H), Image.AFFINE, (1 / z, 0, fx - 540 / z + sx, 0, 1 / z, fy - 1000 / z + sy), Image.BILINEAR)
    chart_arr = np.asarray(chart, dtype=np.float32) * band_mask()

    # ---------- UI layer ----------
    ta = ease(t / 0.6)
    du.text((70, 120), spec.get("kicker", "").upper(), font=F_KICK, fill=scale(GOLD, ta))
    tf = F_TITLE; sz = 84
    while max(tf.getlength(l) for l in spec["title"].split("\n")) > 940 and sz > 50:
        sz -= 4; tf = font(sz)
    du.multiline_text((70, 180), spec["title"], font=tf, fill=scale(WHITE, ta), spacing=8)
    overlays("ui")

    for b in beats:
        if b["_t0"] <= t < b["_t1"]:
            cap = b.get("caption", b["say"])
            if not cap: continue
            words = cap.split()
            k = (t - b["_t0"]) / max(0.3, b["_speak"]) * len(words)
            fade = min(1, (t - b["_t0"]) / 0.15, (b["_t1"] - t) / 0.15)
            y = 1555; idx = 0
            F_C, LH = F_CAP, 86
            lines_ = wrap(words, 940)
            if len(lines_) > 3:
                F_C, LH = font(54), 70
                lines_ = [l for l in wrap_f(words, 940, F_C)]
            for ln in lines_:
                x = 70
                for wd in ln:
                    wl = F_C.getlength(wd)
                    if idx == int(k) and k < len(words):
                        du.rounded_rectangle([x - 10, y - 2, x + wl + 10, y + LH - 4], radius=14, fill=scale(GOLD, fade))
                        du.text((x, y), wd, font=F_C, fill=(12, 12, 16))
                    else:
                        c = WHITE if idx < int(k) else (95, 95, 105)
                        du.text((x + 4, y + 4), wd, font=F_C, fill=(0, 0, 0, int(180 * fade)))
                        du.text((x, y), wd, font=F_C, fill=scale(c, fade))
                    x += F_C.getlength(wd + " "); idx += 1
                y += LH

    du.text((70, 1862), spec.get("footer", "Not financial advice. Education only."), font=font(26), fill=(90, 90, 90))
    du.rectangle([0, H - 8, W * min(1, t / spec['_dur']), H], fill=GOLD)

    ui_arr = np.asarray(ui, dtype=np.float32)
    alpha = ui_arr[..., 3:4] / 255.0
    comp = chart_arr * (1 - alpha) + ui_arr[..., :3] * alpha
    comp_img = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8))
    small = comp_img.resize((W // 3, H // 3), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    glow = np.asarray(small.resize((W, H), Image.BILINEAR), dtype=np.float32)
    out = BG.copy()
    tint = mood_at(spec, t)
    if any(tint): out += VIG * np.array(tint, np.float32)
    for x, y0, r, sp in DUST:
        yy = int((y0 - t * sp) % H); xi = int(x)
        out[max(0, yy - 2):yy + 2, max(0, xi - 2):xi + 2] += np.array([60, 45, 10], np.float32) * (r / 4)
    out += glow * 1.1 + comp
    f = min(1, t / 0.3, (spec["_dur"] - t) / 0.5)
    return np.clip(out * f, 0, 255).astype(np.uint8)


VIG = None
def background():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    v = np.clip(26 - d * 34, 6, 26)
    rnd = random.Random(7)
    dust = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.5, 4), rnd.uniform(5, 18)) for _ in range(40)]
    global VIG
    VIG = np.clip(1.2 - d * 1.6, 0, 1)[..., None].astype(np.float32)
    return np.stack([v * 0.85, v * 0.9, v * 1.1], -1).astype(np.float32), dust


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    stills = "--stills" in sys.argv
    spec = json.load(open(spec_path))
    L = Lesson(spec)
    work = tempfile.mkdtemp()
    if stills:
        fake_timeline(spec); audio = []
    else:
        audio = make_audio(spec, work)
    for b in spec["beats"]:
        for o in b.get("show", []):
            o["_beat"] = b; o["_beats"] = spec["beats"]
    sched = candle_sched(L, spec); groups = build_groups(L, spec)
    BG, DUST = background()
    if stills:
        # one frame near the end of each beat, as a contact sheet
        ims = []
        for b in spec["beats"]:
            ims.append(Image.fromarray(render_frame(L, spec, sched, groups, b["_t0"] + 0.75 * (b["_t1"] - b["_t0"]), BG, DUST)).resize((432, 768)))
        sheet = Image.new("RGB", (432 * len(ims), 768))
        for n, im in enumerate(ims): sheet.paste(im, (432 * n, 0))
        sheet.save(out)
        if "--full" in sys.argv:
            for n, b in enumerate(spec["beats"]):
                Image.fromarray(render_frame(L, spec, sched, groups, b["_t0"] + 0.75 * (b["_t1"] - b["_t0"]), BG, DUST)).resize((540, 960)).save(out.replace(".png", f"_b{n}.png"))
        print("stills ->", out); return
    silent = os.path.join(work, "v.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for n in range(int(spec["_dur"] * FPS)):
        p.stdin.write(render_frame(L, spec, sched, groups, n / FPS, BG, DUST).tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit("video encode failed")
    wav = os.path.join(work, "mix.wav")
    mix_audio(spec, audio, wav)
    tmp = out + ".part.mp4"
    args = ["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-filter_complex",
            "[1:a]loudnorm=I=-14:TP=-1.5,apad[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", tmp]
    if subprocess.call(args) != 0: sys.exit("audio mux failed")
    os.replace(tmp, out)
    print(f"done -> {out}  ({spec['_dur']:.1f}s)")


if __name__ == "__main__":
    main()
