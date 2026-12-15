# Daily routine (one lesson per day, posted 7:00 PM Kampala time)

0. First call getScheduledPosts in Metricool (blogId 8266014) for today. If a trading lesson is already scheduled or published today, stop and do nothing.
1. Find the next unticked lesson in `curriculum.md`.
2. Copy `lessons/lesson_01.json` as a model and write `lessons/lesson_NN.json` for the new topic:
   - `kicker`: "Trading course · Lesson NN", `title`: short, 2 lines with `\n`.
   - `closes`: 12 to 28 closing prices that act out the idea (trend, level, pattern).
     `candle_overrides` shapes single candles ({"7": {"o":..,"h":..,"l":..}}); `wick_to_ma` makes wicks touch the moving average.
   - 10 to 11 `beats`. Each beat: `say` (one short spoken sentence, max ~10 words), optional `candles_to`
     (reveal candles up to that index), `focus` (indexes to highlight, [] = all), `show` (overlays),
     `buyers` / `sellers` ({at, anchor: low|high|ma, mode: push|pushdown|cheer, hide, enter_x, travel}).
   - Overlay types: level (price, label, color, dashed, from, to), zone (top, bottom, from, to, label),
     ma (label, label_x, label_y), trendline (p0:[i,price], p1:[i,price], label), circle (at, price, r),
     tag (at, part: open|high|low|close or price, text, dx, dy, side), arrow (at, price, label, from_above), text,
     magnify (at, path:[prices the candle travels through], dur, labels:[{part,text,color,after}]): giant zoom-in candle that builds live,
     burst (at, part or price, color): impact flash, bigtext (text, color, size, x, y): pop-up headline word.
   - Use plenty of graphics: at least one magnify, burst or bigtext per lesson, plus tags, levels and stickmen.
   - Check the day: 0. step below also skips if a lesson is already scheduled for today OR a later day.
     `until_beat` removes an overlay when that beat starts; `layer: "front"` draws over candles.
   - Colors: green, red, blue, gold, white, purple. Last beat ends with "Follow for lesson NN+1."
   - Total spoken text: see Viral format below (120 to 140 words).
   - Good models: lessons/lesson_04.json to lesson_10.json. Trendlines take label_at; zones take label_pos "above" and label_x; bigtext takes y.
   - Stickmen hide automatically while a magnify panel is up.
3. Render the stills sheet, look at it, fix overlaps (labels on candles, captions over 3 lines), then render the video.
4. Commit the json + mp4, tick the lesson in `curriculum.md`, push to main.
5. Schedule it in Metricool (brand kenon.joshua) at 19:00 Africa/Kampala with the raw URL
   https://raw.githubusercontent.com/Kenonjoshua-blip/Trading-lessons/main/videos/lesson_NN.mp4
   on every connected network (TikTok, YouTube short, Instagram REEL if connected), with AI-generated flags set.
   Caption, lesson 21 onward, one item per line:
   - the hook question, using the search words (e.g. "Where does your stop loss go? 🤔")
   - "Lesson NN: <topic in search words>" (e.g. "Lesson 21: How to set a stop loss")
   - one or two short sentences that repeat the search words
   - the quiz: "A or B? Comment below 👇"
   - "Save this for your next trade 📌"
   - "Comment TRADE to see how I trade."
   - "Follow for Lesson NN+1 tomorrow 📈"
   - "Not financial advice. Education only."
   - 4 or 5 hashtags that match the topic, not 8 generic ones (e.g. #stoploss #riskmanagement #forexforbeginners #tradingforbeginners #trading)
   YouTube title: the search phrase first, e.g. "How to set a stop loss | Trading Lesson 21 #shorts".


## Viral format (lesson 11 onward) - REQUIRED
Use `tools_lesson_builder.py` as the model: its `B` class builds beats with `hook`, `quiz`, `cta` and `follow`.
Every lesson must have, in this order:
1. HOOK beat (b.hook), lesson 21 onward: open with a QUESTION the viewer answers in their head in the first second.
   - The first spoken words are the question. No greeting, no "in this lesson", no intro.
     Good: "Buy or sell? You have three seconds." / "Where does your stop loss go? Most beginners get this wrong."
   - The hook text on screen (3 short lines, gold *highlights*) must name the topic in the words people type in search,
     e.g. "*stop loss*", "*candlestick*", "*forex for beginners*", "*risk management*".
   - Set the hook `sub` to "ANSWER BEFORE IT ENDS" (not "WATCH TILL THE END").
   - `title` (shown at the top all video) uses the same search words, e.g. "How to set a\nstop loss".
2. Teaching beats with camera moves (`"camera": {"zoom": 1.4-1.8, "at": idx, "price": p}`, reset with {"zoom": 1.0}),
   `mood` (bull, bear, gold, neutral), stickmen with `shout` speech bubbles, bursts, bigtext, magnify zoom panel.
3. QUIZ beat (b.quiz): "What happens next? A ... or B ... Comment your answer!" Candles stop before the answer.
4. REVEAL beat right after the quiz: reveal candles, burst, bigtext, stickmen reacting.
5. More teaching (risk, stop loss, the key lesson).
6. CTA beat (b.cta): first a SAVE ask, then the comment ask. Example spoken line:
   "Save this before your next trade. And comment TRADE, and I'll show you how I trade."
7. FOLLOW beat (b.follow): ask a question people answer with ONE word or letter (A or B, yes or no, a number), then "follow for lesson NN+1".
Length: 120 to 140 spoken words, 11 to 12 beats (about 50 to 60 seconds). Captions over 3 lines shrink automatically,
but keep each sentence short. Bigtext/text that should not overlap a quiz must end (until_beat) before the quiz beat.
Sound effects and music are added automatically by engine.py.
