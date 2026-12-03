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


def render_frame(L, spec, sched, groups, t, BG, DUST):
    sharp = Image.new("RGB", (W, H), (0, 0, 0)); dr = ImageDraw.Draw(sharp)
    ta = ease(t / 0.6)
    dr.text((70, 120), spec.get("kicker", "").upper(), font=F_KICK, fill=scale(GOLD, ta))
    tf = F_TITLE; sz = 84
    while max(tf.getlength(l) for l in spec["title"].split("\n")) > 940 and sz > 50:
        sz -= 4; tf = font(sz)
    dr.multiline_text((70, 180), spec["title"], font=tf, fill=scale(WHITE, ta), spacing=8)


    # grid and price axis
    ga = ease(t / 0.8)
    rng = L.hi - L.lo
    step = [s_ for s_ in (1, 2, 5, 10, 20, 25, 50, 100) if rng / s_ <= 7][0]
    pv = math.ceil(L.lo / step) * step
    while pv <= L.hi:
        y = L.py(pv)
        dr.line([(60, y), (1000, y)], fill=scale((28, 32, 44), ga), width=2)
        dr.text((1008, y - 14), f"{pv:g}", font=font(24), fill=scale((85, 90, 110), ga))
        pv += step

    beats = spec["beats"]
    # focus dimming
    focus, f_alpha = None, 1.0
    for b in beats:
        if "focus" in b and t >= b["_t0"]:
            focus = set(b["focus"]) if b["focus"] else None
            f_alpha = ease((t - b["_t0"]) / 0.4)

    # overlays behind candles
    def overlays(layer):
        for n, b in enumerate(beats):
            for o in b.get("show", []):
                if (o.get("layer", "back") == "back") != (layer == "back"): continue
                t_on = b["_t0"] + o.get("delay", 0)
                if t < t_on: continue
                t_off = None
                if "until_beat" in o: t_off = beats[o["until_beat"]]["_t0"]
                if t_off is not None and t > t_off: continue
                draw_overlay(dr, L, o, t, t_on, t_off)
    overlays("back")

    for i in range(L.N):
        s = sched[i] - 0.25
        if t < s: continue
        g = ease((t - s) / 0.25)
        o, h, l, c = L.cand[i]
        col = COL["green"] if c >= o else COL["red"]
        if focus is not None and i not in focus: col = scale(col, lerp(1, 0.28, f_alpha))
        cc = lerp(o, c, g); hh = lerp(max(o, cc), h, g); ll = lerp(min(o, cc), l, g)
        x = L.px(i); bw = min(13, L.dx * 0.34)
        dr.line([(x, L.py(hh)), (x, L.py(ll))], fill=col, width=4)
        top, bot = L.py(max(o, cc)), L.py(min(o, cc))
        if bot - top < 4: bot = top + 4
        dr.rectangle([x - bw, top, x + bw, bot], fill=col)

    overlays("front")

    zoom_on = False
    for b in beats:
        for o in b.get("show", []):
            if o["type"] == "magnify" and t >= b["_t0"] + o.get("delay", 0):
                end = beats[o["until_beat"]]["_t0"] if "until_beat" in o else 1e9
                if t < end - 0.3: zoom_on = True
    for name, color, off_y in ([] if zoom_on else (("buyers", WHITE, -4), ("sellers", COL["red"], -6))):
        for k in range(3):
            pos = group_pos(L, groups[name], t - k * 0.15)
            if pos is None: continue
            x, y, mode = pos
            x += (k - 1) * 50
            yy = y
            if mode == "cheer": yy -= abs(math.sin((t + k) * 8)) * 20
            if mode == "push" and name == "buyers": yy -= abs(math.sin((t + k) * 7)) * 10
            stickman(dr, x, yy + off_y, 0.95, t + k * 0.4, color, mode,
                     face=1 if name == "buyers" else -1)

    # captions
    for b in beats:
        if b["_t0"] <= t < b["_t1"]:
            words = b.get("caption", b["say"]).split()
            k = (t - b["_t0"]) / max(0.3, b["_speak"]) * len(words)
            fade = min(1, (t - b["_t0"]) / 0.15, (b["_t1"] - t) / 0.15)
            y = 1555
            idx = 0
            for ln in wrap(words, 940):
                x = 70
                for wd in ln:
                    c = WHITE if idx < int(k) else GOLD if idx == int(k) else (70, 70, 70)
                    dr.text((x, y), wd, font=F_CAP, fill=scale(c, fade))
                    x += F_CAP.getlength(wd + " "); idx += 1
                y += 86

    dr.text((70, 1862), spec.get("footer", "Not financial advice. Education only."),
            font=ImageFont.truetype(FONT, 26), fill=(90, 90, 90))

    dr.rectangle([0, H - 8, W * min(1, t / spec['_dur']), H], fill=GOLD)
    small = sharp.resize((W // 3, H // 3), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    glow = np.asarray(small.resize((W, H), Image.BILINEAR), dtype=np.float32)
    out = BG.copy()
    for x, y0, r, sp in DUST:
        yy = int((y0 - t * sp) % H); xi = int(x)
        out[max(0, yy - 2):yy + 2, max(0, xi - 2):xi + 2] += np.array([60, 45, 10], np.float32) * (r / 4)
    out += glow * 1.1 + np.asarray(sharp, dtype=np.float32)
    f = min(1, t / 0.3, (spec["_dur"] - t) / 0.5)
    return np.clip(out * f, 0, 255).astype(np.uint8)


def background():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    v = np.clip(26 - d * 34, 6, 26)
    rnd = random.Random(7)
    dust = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.5, 4), rnd.uniform(5, 18)) for _ in range(40)]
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
    args = ["ffmpeg", "-y", "-loglevel", "error", "-i", silent]
    filt = ""
    for n, (path, t0) in enumerate(audio):
        args += ["-i", path]; ms = int(t0 * 1000)
        filt += f"[{n + 1}:a]adelay={ms}|{ms}[a{n}];"
    filt += "".join(f"[a{n}]" for n in range(len(audio))) + f"amix=inputs={len(audio)}:normalize=0,loudnorm=I=-14:TP=-1.5,apad[aout]"
    tmp = out + ".part.mp4"
    args += ["-filter_complex", filt, "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-shortest", "-movflags", "+faststart", tmp]
    if subprocess.call(args) != 0: sys.exit("audio mux failed")
    os.replace(tmp, out)
    print(f"done -> {out}  ({spec['_dur']:.1f}s)")


if __name__ == "__main__":
    main()
