# MODEL ONLY: shows how lessons 11-20 were built. Do not run it as-is (it rewrites lessons 11-20).
# Copy the B class and series() into a new script for the next lesson.
import json, random, sys


def series(pivots, n, seed):
    rnd = random.Random(seed)
    closes = [0.0] * n
    for (i0, p0), (i1, p1) in zip(pivots, pivots[1:]):
        for i in range(i0, i1 + 1):
            u = (i - i0) / (i1 - i0)
            v = p0 + (p1 - p0) * u
            if i not in (i0, i1):
                v += rnd.uniform(-0.35, 0.35) * abs(p1 - p0) / (i1 - i0)
            closes[i] = round(v, 2)
    return closes

OUT = "lessons/lesson_{:02d}.json"
NUM = {12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen",
       18: "eighteen", 19: "nineteen", 20: "twenty", 21: "twenty one"}


class B:
    """beat list builder that knows its own indices"""
    def __init__(self): self.beats = []
    def add(self, say, **kw):
        b = {"say": say}; b.update(kw); self.beats.append(b); return len(self.beats) - 1
    def hook(self, say, text, candles_to, sub="ANSWER BEFORE IT ENDS"):
        return self.add(say, caption="", candles_to=candles_to,
                        show=[{"type": "hook", "text": text, "sub": sub, "until_beat": 1}])
    def quiz(self, say, a, b, answer, question="WHAT HAPPENS *NEXT?*", a_color="green", b_color="red", **kw):
        n = len(self.beats)
        sh = [{"type": "quiz", "question": question, "a": a, "b": b, "answer": answer, "a_color": a_color,
               "b_color": b_color, "reveal_beat": n + 1, "until_beat": n + 2}]
        return self.add(say, show=sh + kw.pop("show", []), camera={"zoom": 1.0}, hold=3.3, **kw)
    def cta(self, say, text="and I'll show you *how I trade*", word="TRADE", **kw):
        n = len(self.beats)
        return self.add(say, show=[{"type": "cta", "word": word, "text": text, "until_beat": n + 1}],
                        camera={"zoom": 1.0}, **kw)
    def follow(self, say, nxt, **kw):
        return self.add(say, show=[{"type": "follow", "text": f"FOLLOW FOR LESSON {nxt}"}], hold=1.2, **kw)


def lesson(n, title, closes, beats, first_open, ov=None, extra=None):
    d = {"lesson": n, "kicker": f"Trading course · Lesson {n}", "title": title, "closes": closes,
         "first_open": first_open, "seed": n, "candle_overrides": ov or {}, "beats": beats, "gap": 0.55}
    if extra: d.update(extra)
    json.dump(d, open(OUT.format(n), "w"), indent=1, ensure_ascii=False)
    words = sum(len(b["say"].split()) for b in beats)
    print(n, "beats", len(beats), "words", words)


# ===================== 11 Breakouts =====================
pv = [(0, 64), (3, 69.5), (6, 61), (9, 69.5), (12, 60.8), (15, 69.4), (17, 66), (18, 69.2), (19, 74.5), (21, 71.2), (27, 80)]
cl = series(pv, 28, 111)
ov = {"3": {"h": 70.4}, "9": {"h": 70.4}, "15": {"h": 70.4}, "6": {"l": 59.6}, "12": {"l": 59.6},
      "19": {"o": 69.3, "h": 75.3, "l": 69.0, "c": 74.5}, "21": {"l": 70.6}}
b = B()
b.hook("Most beginners buy breakouts at the worst possible moment. Here's the right way.",
       "Most beginners buy\n*breakouts* at the\n*worst* moment", 10)
b.add("Price is stuck in a range, bouncing between a floor and a ceiling.", candles_to=15,
      show=[{"type": "level", "price": 70.4, "from": 0, "to": 27, "color": "red", "label": "RESISTANCE", "label_x": 300, "label_dy": -55, "until_beat": 7},
            {"type": "level", "price": 59.6, "from": 0, "to": 18, "color": "green", "label": "SUPPORT", "label_x": 300, "label_dy": 55, "until_beat": 6}])
b.add("Every time it hits the ceiling, sellers slam it back down.", camera={"zoom": 1.45, "at": 14, "price": 67},
      sellers={"at": 15, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 1.1, "shout": "SELL!"},
      show=[{"type": "burst", "at": 15, "part": "high", "color": "red", "layer": "front", "delay": 1.0}])
b.add("But now, buyers are pressing against it again.", candles_to=18, mood="gold",
      camera={"zoom": 1.7, "at": 17, "price": 68},
      buyers={"at": 17, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 1.3, "shout": "PUSH!"})
b.quiz("What happens next? A, breakout. Or B, rejection. Comment your answer!", "BREAKOUT", "REJECTION", "a")
b.add("Breakout! A strong candle closes above the ceiling.", candles_to=19, mood="bull",
      camera={"zoom": 1.5, "at": 19, "price": 72},
      sellers={"at": 15, "hide": True},
      buyers={"at": 19, "anchor": "low", "mode": "cheer", "travel": 0.8, "shout": "LET'S GO!"},
      show=[{"type": "burst", "at": 19, "part": "close", "color": "green", "layer": "front"},
            {"type": "bigtext", "text": "BREAKOUT!", "color": "green", "size": 120, "y": 470, "until_beat": 6}])
b.add("The key is the close. A wick poking above is not enough. You want a strong body.",
      camera={"zoom": 1.0},
      show=[{"type": "magnify", "at": 19, "path": [69.3, 69.0, 71.5, 70.8, 73.5, 75.3, 74.5], "dur": 4.6, "until_beat": 7,
             "labels": [{"part": "close", "text": "STRONG CLOSE", "color": "green", "after": 0.85}]}])
b.add("Then watch for a retest. The old ceiling often becomes the new floor.", candles_to=22,
      camera={"zoom": 1.5, "at": 21, "price": 71},
      buyers={"at": 21, "anchor": "low", "mode": "push", "travel": 1.2, "shout": "NEW FLOOR"},
      show=[{"type": "level", "price": 70.4, "from": 0, "to": 27, "color": "green", "label": "NEW SUPPORT", "label_x": 300, "label_dy": 55},
            {"type": "burst", "at": 21, "part": "low", "color": "gold", "layer": "front", "delay": 1.0}])
b.add("That retest is where many traders look for an entry, with a stop loss just below the level.", candles_to=27,
      camera={"zoom": 1.0}, mood="bull",
      show=[{"type": "arrow", "at": 22, "price": 72.5, "label": "ENTRY", "color": "green", "layer": "front"},
            {"type": "level", "price": 68.6, "from": 18, "to": 27, "dashed": True, "color": "red", "label": "STOP LOSS", "label_x": 860, "label_dy": 50}])
b.cta("Want to see exactly how I trade breakouts? Comment TRADE, and I'll show you.")
b.follow("Did you pick A or B? Tell me below, and follow for lesson twelve.", 12,
         buyers={"at": 26, "anchor": "low", "mode": "cheer", "travel": 1.0})
lesson(11, "Breakouts: when\nprice escapes", cl, b.beats, 63, ov)

# ===================== 12 Fake breakouts =====================
pv = [(0, 63), (3, 69.5), (6, 61), (9, 69.5), (12, 61), (15, 69), (16, 70.0), (17, 71.3), (18, 66), (20, 62), (23, 58.5), (27, 55)]
cl = series(pv, 28, 121)
ov = {"3": {"h": 70.4}, "9": {"h": 70.4}, "6": {"l": 59.8}, "12": {"l": 59.8},
      "17": {"o": 70.0, "h": 74.2, "l": 69.6, "c": 71.3}, "18": {"o": 71.2, "h": 71.8, "l": 65.6, "c": 66}}
b = B()
b.hook("That breakout you just bought? It might be a trap.", "That breakout\nyou just bought?\nIt was a *trap*", 10)
b.add("Price has been ranging under a ceiling for a while.", candles_to=16,
      show=[{"type": "level", "price": 70.4, "from": 0, "to": 27, "color": "red", "label": "RESISTANCE", "label_x": 300, "label_dy": -55}])
b.add("Then it pops above. Everyone thinks it's a breakout.", candles_to=17, mood="gold",
      camera={"zoom": 1.6, "at": 17, "price": 70},
      buyers={"at": 17, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 1.0, "shout": "BUY BUY!"},
      show=[{"type": "bigtext", "text": "BREAKOUT?", "color": "gold", "size": 110, "y": 470, "until_beat": 4}])
b.quiz("Should you buy right now? A, yes, buy it. Or B, wait. Comment your answer!", "BUY NOW", "WAIT", "b",
       question="BUY THIS *BREAKOUT?*", a_color="green", b_color="gold")
b.add("Wait! It was a trap. Price snaps right back inside the range.", candles_to=18, mood="bear",
      camera={"zoom": 1.6, "at": 18, "price": 68},
      buyers={"at": 17, "hide": True},
      sellers={"at": 18, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 0.8, "shout": "GOTCHA!"},
      show=[{"type": "burst", "at": 18, "part": "close", "color": "red", "layer": "front"},
            {"type": "bigtext", "text": "FAKEOUT!", "color": "red", "size": 130, "y": 470, "until_beat": 6}])
b.add("Here's the clue. The breakout candle left a long wick and couldn't hold above the level.",
      camera={"zoom": 1.0},
      show=[{"type": "magnify", "at": 17, "path": [70.0, 71.5, 74.2, 72.5, 71.3], "dur": 4.2, "until_beat": 6,
             "labels": [{"part": "high", "text": "REJECTED", "color": "red", "after": 0.6}]}])
b.add("Buyers who chased are now stuck, and their stop losses push price even lower.", candles_to=24,
      camera={"zoom": 1.4, "at": 21, "price": 61},
      sellers={"at": 22, "anchor": "high", "mode": "pushdown", "travel": 1.6},
      show=[{"type": "text", "text": "TRAPPED BUYERS", "color": "red", "y": 470, "until_beat": 8}])
b.add("The fix is simple. Wait for a candle to close and hold above the level before you trust it.", candles_to=27,
      camera={"zoom": 1.0},
      show=[{"type": "bigtext", "text": "CLOSE + HOLD", "color": "green", "size": 110, "y": 470, "until_beat": 8}])
b.cta("Want to see how I avoid traps like this? Comment TRADE, and I'll show you how I trade.")
b.follow("Have you ever been trapped by a fake breakout? Tell me below, and follow for lesson thirteen.", 13,
         sellers={"at": 26, "anchor": "high", "mode": "cheer", "travel": 1.0})
lesson(12, "Fake breakouts:\nthe bull trap", cl, b.beats, 62, ov)

# ===================== 13 Trendlines =====================
pv = [(0, 52), (4, 60), (7, 56.2), (11, 65), (14, 61.2), (18, 70), (21, 66.2), (25, 73.5), (28, 67), (29, 64)]
cl = series(pv, 30, 131)
slope = 5 / 7
line = lambda i: round(55.6 + slope * (i - 7), 2)
ov = {"7": {"l": line(7)}, "14": {"l": line(14)}, "21": {"l": line(21)}, "28": {"o": 70.4, "c": 67, "h": 70.8, "l": 66.6}}
b = B()
b.hook("This is the simplest line on any chart, and pros never ignore it.", "The *simplest* line\non any chart that\npros *never* ignore", 6)
b.add("In an uptrend, find two higher lows.", candles_to=14, mood="bull",
      show=[{"type": "tag", "at": 7, "part": "low", "text": "LOW 1", "dx": 170, "dy": 60, "color": "gold", "layer": "front", "until_beat": 4},
            {"type": "tag", "at": 14, "part": "low", "text": "LOW 2", "dx": 170, "dy": 60, "color": "gold", "layer": "front", "until_beat": 4}])
b.add("Now connect them, and extend the line forward.",
      show=[{"type": "trendline", "p0": [7, line(7)], "p1": [29, line(29)], "color": "blue", "label": "TRENDLINE", "label_dy": 70, "label_at": 10}])
b.add("Price climbs again, then comes back down toward the line.", candles_to=20,
      camera={"zoom": 1.5, "at": 20, "price": 67})
b.quiz("Third touch is coming. A, bounce. Or B, break. Comment your answer!", "BOUNCE", "BREAK", "a")
b.add("Bounce! Buyers defend the trendline again.", candles_to=23, mood="bull",
      camera={"zoom": 1.5, "at": 21, "price": 67},
      buyers={"at": 21, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 0.9, "shout": "HOLD IT!"},
      show=[{"type": "burst", "at": 21, "part": "low", "color": "green", "layer": "front", "delay": 0.4},
            {"type": "bigtext", "text": "3 TOUCHES", "color": "gold", "size": 110, "y": 470, "until_beat": 6}])
b.add("The more touches, the more traders are watching that line, and the more it matters.", candles_to=25,
      camera={"zoom": 1.0})
b.add("But no trendline lasts forever.", candles_to=28, mood="bear",
      buyers={"at": 21, "hide": True},
      camera={"zoom": 1.5, "at": 28, "price": 69},
      sellers={"at": 27, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 1.0, "shout": "BROKEN!"},
      show=[{"type": "burst", "at": 28, "part": "close", "color": "red", "layer": "front", "delay": 1.0}])
b.add("When price closes below it, the uptrend may be ending. Time to be careful.", candles_to=29,
      camera={"zoom": 1.0},
      show=[{"type": "bigtext", "text": "LINE BROKEN", "color": "red", "size": 110, "y": 470, "until_beat": 9}])
b.cta("Want to see how I draw trendlines on real charts? Comment TRADE, and I'll show you.")
b.follow("How many touches do you need before you trust a line? Tell me below, and follow for lesson fourteen.", 14)
lesson(13, "Trendlines: the line\npros never ignore", cl, b.beats, 51, ov)

# ===================== 14 Supply and demand =====================
pv = [(0, 71), (3, 61), (4, 60.6), (5, 61.2), (6, 60.4), (7, 61.0), (8, 64), (11, 76), (14, 71), (18, 62.5), (19, 61.6), (22, 68), (26, 74), (29, 78)]
cl = series(pv, 30, 141)
ov = {"9": {"o": 64.2, "c": 70, "h": 70.4, "l": 64.0}, "19": {"l": 60.0, "o": 62.4, "c": 63.2}}
b = B()
b.hook("Big money leaves footprints on the chart. Here's how to spot them.", "Big money leaves\n*footprints*\non the chart", 3)
b.add("Look here. Price pauses in a tight little base.", candles_to=7, camera={"zoom": 1.6, "at": 5, "price": 61},
      show=[{"type": "text", "text": "TIGHT BASE", "color": "gold", "y": 470, "until_beat": 2}])
b.add("Then it explodes higher.", candles_to=11, mood="bull", camera={"zoom": 1.0},
      show=[{"type": "burst", "at": 9, "part": "close", "color": "green", "layer": "front", "delay": 0.2},
            {"type": "bigtext", "text": "EXPLOSION", "color": "green", "size": 120, "y": 470, "until_beat": 3}])
b.add("That base is a demand zone. Big buyers placed huge orders there.",
      show=[{"type": "zone", "top": 61.9, "bottom": 59.9, "from": 3, "to": 29, "color": "green", "label": "DEMAND ZONE", "label_x": 300}])
b.add("Not all their orders got filled, so many traders expect them to buy again if price returns.",
      show=[{"type": "magnify", "at": 9, "path": [64.2, 64.0, 66, 65.5, 68.5, 70.4, 70], "dur": 4.4, "until_beat": 5,
             "labels": [{"part": "close", "text": "BIG BUYERS", "color": "green", "after": 0.85}]}])
b.add("Now price drifts all the way back down to the zone.", candles_to=18, mood="gold",
      camera={"zoom": 1.5, "at": 18, "price": 64})
b.quiz("What happens at the zone? A, bounce. Or B, crash right through. Comment below!", "BOUNCE", "CRASH", "a")
b.add("Bounce! The buyers were still waiting.", candles_to=21, mood="bull",
      camera={"zoom": 1.5, "at": 19, "price": 63},
      buyers={"at": 19, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 0.8, "shout": "WE'RE BACK!"},
      show=[{"type": "burst", "at": 19, "part": "low", "color": "green", "layer": "front", "delay": 0.3}])
b.add("Supply zones are the same idea, upside down. A tight base before a big drop, where sellers wait.", candles_to=29,
      camera={"zoom": 1.0},
      show=[{"type": "text", "text": "SUPPLY ZONE = SELLERS WAITING", "color": "red", "y": 470, "until_beat": 9}])
b.cta("Want to see how I mark zones on my own charts? Comment TRADE, and I'll show you.")
b.follow("Do you trade zones or exact lines? Tell me below, and follow for lesson fifteen.", 15,
         buyers={"at": 27, "anchor": "low", "mode": "cheer", "travel": 1.2})
lesson(14, "Supply and demand:\nwhere big money waits", cl, b.beats, 72, ov)

# ===================== 15 Moving averages =====================
pv = [(0, 50), (3, 55), (5, 52.5), (8, 58), (10, 56), (13, 63), (15, 60.5), (19, 70), (21, 68), (22, 64.5), (25, 61), (27, 63), (29, 58)]
cl = series(pv, 30, 151)
ov = {"22": {"o": 67.8, "c": 64.5, "h": 68.2, "l": 64.0}}
b = B()
b.hook("One simple line can clean up even the messiest chart.", "One line that\n*cleans up*\na messy chart", 6)
b.add("Price charts are noisy. Up, down, up, down.", candles_to=15)
b.add("A moving average smooths all that noise into one line.", candles_to=19, mood="bull",
      show=[{"type": "ma", "to": 29, "label": "MOVING AVERAGE", "label_x": 760, "label_y": 1380}])
b.add("It's simply the average closing price of the last few candles.",
      show=[{"type": "bigtext", "text": "AVERAGE OF RECENT CLOSES", "color": "blue", "size": 66, "y": 470, "until_beat": 4}])
b.add("When price stays above the line, buyers are in control.", candles_to=21,
      buyers={"at": 19, "anchor": "ma", "mode": "push", "enter_x": -100, "travel": 1.8, "shout": "ABOVE!"})
b.add("Now watch this candle.", candles_to=22, camera={"zoom": 1.6, "at": 22, "price": 66}, mood="gold")
b.quiz("It just closed below the line. A, strength. Or B, weakness. Comment your answer!", "STRENGTH", "WEAKNESS", "b",
       question="CLOSED *BELOW* THE LINE...")
b.add("Weakness. A close below the average is often an early warning that the trend is losing steam.", candles_to=27,
      mood="bear", camera={"zoom": 1.3, "at": 25, "price": 63},
      buyers={"at": 19, "hide": True},
      sellers={"at": 24, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 1.4, "shout": "BELOW!"},
      show=[{"type": "burst", "at": 22, "part": "close", "color": "red", "layer": "front", "delay": 0.4}])
b.add("Popular settings are the twenty, fifty and two hundred period averages.", candles_to=29, camera={"zoom": 1.0},
      show=[{"type": "bigtext", "text": "20 · 50 · 200", "color": "blue", "size": 120, "y": 470, "until_beat": 9}])
b.cta("Want to know which moving average I actually use? Comment TRADE, and I'll show you how I trade.")
b.follow("Which average do you use? Tell me below, and follow for lesson sixteen.", 16)
lesson(15, "Moving averages:\nsee the real trend", cl, b.beats, 49, ov)

# ===================== 16 Pullback to the MA =====================
pv = [(0, 50), (5, 60), (9, 57), (13, 66), (17, 63), (21, 72), (24, 69), (28, 78)]
cl = series(pv, 29, 161)
b = B()
b.hook("Stop chasing green candles. Do this instead.", "Stop *chasing*\ngreen candles.\nDo *this* instead", 5)
b.add("In a strong uptrend, price rarely moves in a straight line.", candles_to=9, mood="bull")
b.add("It runs, pulls back, then runs again.", candles_to=13,
      show=[{"type": "ma", "to": 28, "label": "MOVING AVERAGE", "label_x": 760, "label_y": 1390}])
b.add("And those pullbacks often stop right at the moving average.", camera={"zoom": 1.6, "at": 9, "price": 58},
      buyers={"at": 9, "anchor": "ma", "mode": "push", "enter_x": -100, "travel": 1.2, "shout": "BOUNCE!"},
      show=[{"type": "burst", "at": 9, "part": "low", "color": "green", "layer": "front", "delay": 1.0}])
b.add("Second pullback. Same thing.", candles_to=19, camera={"zoom": 1.6, "at": 17, "price": 64},
      buyers={"at": 17, "anchor": "ma", "mode": "push", "travel": 1.4},
      show=[{"type": "burst", "at": 17, "part": "low", "color": "green", "layer": "front", "delay": 1.0}])
b.add("Now a third pullback is coming.", candles_to=23, camera={"zoom": 1.6, "at": 23, "price": 70}, mood="gold")
b.quiz("What do buyers do here? A, defend the line. Or B, give up. Comment your answer!", "DEFEND", "GIVE UP", "a")
b.add("They defend it again!", candles_to=25, mood="bull", camera={"zoom": 1.5, "at": 24, "price": 70},
      buyers={"at": 24, "anchor": "ma", "mode": "cheer", "travel": 1.0, "shout": "AGAIN!"},
      show=[{"type": "burst", "at": 24, "part": "low", "color": "green", "layer": "front", "delay": 0.3}])
b.add("Instead of chasing the top, patient traders wait for price to come back to the line.", candles_to=28,
      camera={"zoom": 1.0},
      show=[{"type": "arrow", "at": 25, "label": "ENTRY", "color": "green", "layer": "front"},
            {"type": "bigtext", "text": "PATIENCE PAYS", "color": "gold", "size": 110, "y": 470, "until_beat": 9}])
b.add("Stop loss below the pullback, and the next high as a target.",
      show=[{"type": "level", "price": round(cl[24] - 3.5, 2), "from": 20, "to": 28, "dashed": True, "color": "red", "label": "STOP LOSS", "label_x": 860, "label_dy": 50},
            {"type": "level", "price": 78, "from": 22, "to": 28, "dashed": True, "color": "green", "label": "TARGET", "label_x": 860, "label_dy": -50}])
b.cta("Want to see how I trade pullbacks step by step? Comment TRADE, and I'll show you.")
b.follow("Are you a chaser or a waiter? Be honest below, and follow for lesson seventeen.", 17)
lesson(16, "Buy the pullback,\nnot the top", cl, b.beats, 49, {}, {"wick_to_ma": [9, 17, 24]})

# ===================== 17 Pin bar =====================
pv = [(0, 75), (4, 70), (5, 71), (9, 64), (10, 65), (12, 60.5)]
cl = series(pv, 13, 171) + [61.0] + series([(0, 61.0), (3, 64.5), (5, 63.5), (8, 68), (10, 67), (12, 72)], 13, 172)[1:]
ov = {"13": {"o": 60.3, "h": 61.5, "l": 54.0, "c": 61.0}}
b = B()
b.hook("This one candle can flip an entire trend.", "This *one candle*\ncan flip a\nwhole trend", 5)
b.add("Price has been falling hard. Sellers are in control.", candles_to=10, mood="bear",
      sellers={"at": 9, "anchor": "high", "mode": "pushdown", "enter_x": -100, "travel": 1.6, "shout": "DOWN!"})
b.add("Then it reaches a support level.", candles_to=12,
      show=[{"type": "level", "price": 56, "from": 0, "to": 25, "color": "green", "label": "SUPPORT", "label_x": 300, "label_dy": 55}])
b.add("And prints this candle.", candles_to=13, camera={"zoom": 1.7, "at": 13, "price": 58}, mood="gold",
      sellers={"at": 9, "hide": True})
b.add("Let's zoom in. Sellers pushed price way down, but buyers slammed it all the way back up.",
      camera={"zoom": 1.0},
      show=[{"type": "magnify", "at": 13, "path": [60.3, 58.5, 55.0, 54.0, 56.5, 59.5, 61.5, 61.0], "dur": 5.0, "until_beat": 5,
             "labels": [{"part": "low", "text": "LONG WICK", "color": "gold", "after": 0.45},
                        {"part": "close", "text": "CLOSE NEAR TOP", "color": "green", "after": 0.95}]}])
b.add("Long wick, small body near the top. That's a pin bar, and it screams rejection.", focus=[13],
      show=[{"type": "bigtext", "text": "PIN BAR", "color": "gold", "size": 130, "y": 470, "until_beat": 6},
            {"type": "burst", "at": 13, "part": "low", "color": "gold", "layer": "front"}])
b.quiz("What happens next? A, price goes up. Or B, it keeps falling. Comment below!", "UP", "DOWN", "a", focus=[])
b.add("Up! The sellers ran out of steam.", candles_to=19, mood="bull", camera={"zoom": 1.4, "at": 17, "price": 64},
      buyers={"at": 13, "anchor": "low", "mode": "cheer", "enter_x": -100, "travel": 0.9, "shout": "REJECTED!"},
      show=[{"type": "burst", "at": 16, "part": "close", "color": "green", "layer": "front", "delay": 0.4}])
b.add("The best pin bars show up at key levels, not in the middle of nowhere.", candles_to=25, camera={"zoom": 1.0},
      show=[{"type": "text", "text": "LOCATION MATTERS", "color": "gold", "y": 470, "until_beat": 9}])
b.cta("Want to see how I trade pin bars on real charts? Comment TRADE, and I'll show you.")
b.follow("Have you ever spotted a pin bar live? Tell me below, and follow for lesson eighteen.", 18)
lesson(17, "The pin bar:\none candle, big signal", cl, b.beats, 74, ov)

# ===================== 18 Engulfing =====================
cl = series([(0, 74), (4, 69), (5, 70), (9, 64), (10, 64.5), (12, 61.0)], 13, 181) + [64.5] + \
     series([(0, 64.5), (2, 66.5), (4, 65.8), (7, 69.5), (9, 68.8), (12, 73)], 13, 182)[1:]
ov = {"12": {"o": 61.9, "h": 62.3, "l": 60.7, "c": 61.0}, "13": {"o": 60.6, "h": 65.0, "l": 60.2, "c": 64.5}}
b = B()
b.hook("When you see this, sellers are in serious trouble.", "When you see *this*,\nsellers are in\n*trouble*", 6)
b.add("Price is sliding lower. Sellers are in charge.", candles_to=11, mood="bear",
      sellers={"at": 10, "anchor": "high", "mode": "pushdown", "enter_x": -100, "travel": 1.6})
b.add("Here's a small red candle. Sellers still pushing.", candles_to=12, focus=[12],
      camera={"zoom": 1.8, "at": 12.5, "price": 62},
      show=[{"type": "tag", "at": 12, "part": "high", "text": "SMALL RED", "dx": -190, "dy": -50, "side": -1, "color": "red", "layer": "front", "until_beat": 5}])
b.add("Then the next candle opens lower, but closes way above it.", candles_to=13, focus=[12, 13], mood="gold",
      sellers={"at": 10, "hide": True},
      show=[{"type": "tag", "at": 13, "part": "close", "text": "BIG GREEN", "dx": 190, "dy": -40, "color": "green", "layer": "front", "until_beat": 5},
            {"type": "burst", "at": 13, "part": "close", "color": "green", "layer": "front", "delay": 1.6}])
b.add("The green body completely swallows the red one. That's a bullish engulfing.",
      show=[{"type": "bigtext", "text": "ENGULFED!", "color": "green", "size": 130, "y": 470, "until_beat": 5},
            {"type": "zone", "top": 65.4, "bottom": 59.8, "from": 12, "to": 13, "color": "gold", "until_beat": 5}])
b.quiz("Who's in control now? A, buyers. Or B, sellers. Comment your answer!", "BUYERS", "SELLERS", "a",
       question="WHO'S IN *CONTROL* NOW?", focus=[])
b.add("Buyers! They took over in a single candle, and price kept climbing.", candles_to=20, mood="bull",
      camera={"zoom": 1.4, "at": 17, "price": 66},
      buyers={"at": 16, "anchor": "low", "mode": "cheer", "enter_x": -100, "travel": 1.2, "shout": "OURS NOW!"})
b.add("The bearish version is the opposite. A big red candle swallowing a green one, often at resistance.", candles_to=25,
      camera={"zoom": 1.0},
      show=[{"type": "text", "text": "BEARISH ENGULFING = OPPOSITE", "color": "red", "y": 470, "until_beat": 8}])
b.add("Like every pattern, it works best at key levels, with confirmation.",
      show=[{"type": "bigtext", "text": "LEVEL + PATTERN", "color": "gold", "size": 100, "y": 470, "until_beat": 9}])
b.cta("Want to see how I use engulfing candles in my trades? Comment TRADE, and I'll show you.")
b.follow("Bullish or bearish engulfing, which one have you seen more? Tell me below, and follow for lesson nineteen.", 19)
lesson(18, "The engulfing candle:\na takeover", cl, b.beats, 75, ov)

# ===================== 19 Doji =====================
cl = series([(0, 55), (4, 61), (6, 59.5), (10, 66), (11, 65.5), (13, 70)], 14, 191) + [70.25] + \
     series([(0, 70.25), (2, 67), (4, 67.8), (7, 63.5), (9, 64.2), (11, 60)], 12, 192)[1:]
ov = {"14": {"o": 70.2, "h": 72.6, "l": 67.9, "c": 70.25}}
b = B()
b.hook("This candle says nothing. And that's exactly the point.", "This candle says\n*nothing*...\nthat's the point", 6)
b.add("Price has been rising nicely. Buyers look strong.", candles_to=13, mood="bull",
      buyers={"at": 12, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 1.6})
b.add("Then this candle appears.", candles_to=14, camera={"zoom": 1.8, "at": 14, "price": 70}, mood="gold",
      buyers={"at": 12, "hide": True})
b.add("Inside it, price went up, went down, and finished right where it started.", camera={"zoom": 1.0},
      show=[{"type": "magnify", "at": 14, "path": [70.2, 71.6, 68.6, 72.6, 69.0, 67.9, 70.25], "dur": 4.4, "until_beat": 4,
             "labels": [{"part": "open", "text": "OPEN = CLOSE", "color": "gold", "after": 0.95}]}])
b.add("Open and close almost the same. Buyers and sellers ended in a tie. That's a doji.", focus=[14],
      show=[{"type": "bigtext", "text": "DOJI", "color": "gold", "size": 150, "y": 470, "until_beat": 6},
            {"type": "burst", "at": 14, "part": "close", "color": "gold", "layer": "front"}])
b.quiz("What does a doji tell you? A, buyers are strong. Or B, indecision. Comment below!", "STRONG", "INDECISION", "b",
       question="WHAT DOES IT *MEAN?*", a_color="green", b_color="gold", focus=[])
b.add("Indecision. After a strong run, a tie can mean buyers are getting tired.",
      show=[{"type": "text", "text": "BUYERS GETTING TIRED", "color": "gold", "y": 470, "until_beat": 8}])
b.add("And here, sellers took over on the very next candles.", candles_to=25, mood="bear",
      camera={"zoom": 1.4, "at": 19, "price": 66},
      sellers={"at": 17, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 1.2, "shout": "OUR TURN"})
b.add("But a doji alone is not a signal. Wait for the next candle to confirm the direction.", camera={"zoom": 1.0},
      show=[{"type": "bigtext", "text": "WAIT FOR CONFIRMATION", "color": "white", "size": 70, "y": 470, "until_beat": 9}])
b.cta("Want to see what I do when a doji shows up? Comment TRADE, and I'll show you how I trade.")
b.follow("Would you have sold after that doji? Tell me below, and follow for lesson twenty.", 20)
lesson(19, "The doji: when\nnobody wins", cl, b.beats, 54, ov)

# ===================== 20 Waiting for confirmation =====================
cl = series([(0, 72), (5, 64.6), (6, 64.3), (7, 65.2), (10, 58.5), (13, 56.5), (15, 55.6), (16, 55.5)], 17, 201) + \
     [58.6] + series([(0, 58.6), (3, 61.5), (5, 60.8), (8, 64.5), (10, 63.8), (12, 68)], 13, 202)[1:]
ov = {"6": {"l": 63.9}, "8": {"o": 64.6, "c": 61.5, "h": 64.9, "l": 61.2},
      "16": {"o": 55.9, "h": 56.2, "l": 54.6, "c": 55.5}, "17": {"o": 55.6, "h": 59.0, "l": 55.3, "c": 58.6}}
b = B()
b.hook("This one habit can save beginners a lot of money.", "The *number one* habit\nthat saves beginners\n*money*", 4)
b.add("Price falls to a support level.", candles_to=6, mood="neutral",
      show=[{"type": "level", "price": 63.9, "from": 0, "to": 12, "color": "green", "label": "SUPPORT", "label_x": 260, "label_dy": 55, "until_beat": 4}])
b.add("An impatient trader buys the moment it touches.", camera={"zoom": 1.6, "at": 6, "price": 65},
      buyers={"at": 6, "anchor": "low", "mode": "push", "enter_x": -100, "travel": 1.0, "shout": "BUY NOW!"})
b.add("And support breaks. Stopped out.", candles_to=10, mood="bear", camera={"zoom": 1.3, "at": 8, "price": 62},
      buyers={"at": 6, "hide": True},
      sellers={"at": 8, "anchor": "high", "mode": "pushdown", "enter_x": 1180, "travel": 0.9, "shout": "THANKS!"},
      show=[{"type": "burst", "at": 8, "part": "close", "color": "red", "layer": "front", "delay": 0.5},
            {"type": "bigtext", "text": "STOPPED OUT", "color": "red", "size": 110, "y": 470, "until_beat": 4}])
b.add("Now price reaches the next support.", candles_to=16, mood="gold", camera={"zoom": 1.6, "at": 15, "price": 57},
      sellers={"at": 8, "hide": True},
      show=[{"type": "level", "price": 54.6, "from": 10, "to": 29, "color": "green", "label": "SUPPORT 2", "label_x": 860, "label_dy": 55}])
b.quiz("What should you do? A, buy right now. Or B, wait for a strong green close. Comment below!", "BUY NOW", "WAIT", "b",
       question="WHAT DO *YOU* DO?", a_color="red", b_color="green")
b.add("Wait. Let the market prove it first.", candles_to=17, mood="bull", camera={"zoom": 1.6, "at": 17, "price": 57},
      show=[{"type": "burst", "at": 17, "part": "close", "color": "green", "layer": "front", "delay": 0.8},
            {"type": "bigtext", "text": "CONFIRMED", "color": "green", "size": 120, "y": 470, "until_beat": 7}])
b.add("A strong close away from support shows buyers are really stepping in.", camera={"zoom": 1.0},
      show=[{"type": "magnify", "at": 17, "path": [55.6, 55.3, 56.5, 56.0, 58.0, 59.0, 58.6], "dur": 4.2, "until_beat": 8,
             "labels": [{"part": "close", "text": "STRONG CLOSE", "color": "green", "after": 0.9}]}])
b.add("You might miss a few moves. But you'll dodge a lot of traps.", candles_to=29,
      buyers={"at": 27, "anchor": "low", "mode": "cheer", "enter_x": -100, "travel": 1.6, "shout": "PATIENCE!"})
b.cta("Want to see my exact confirmation rules? Comment TRADE, and I'll show you how I trade.")
b.follow("Are you patient, or do you jump in early? Tell me below, and follow for lesson twenty one.", 21)
lesson(20, "Wait for\nconfirmation", cl, b.beats, 73, ov)
