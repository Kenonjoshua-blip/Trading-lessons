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
   - Total spoken text 95 to 115 words so the video is 40 to 48 seconds long (Kenon wants at least 40 seconds).
   - Good models: lessons/lesson_04.json to lesson_10.json. Trendlines take label_at; zones take label_pos "above" and label_x; bigtext takes y.
   - Stickmen hide automatically while a magnify panel is up.
3. Render the stills sheet, look at it, fix overlaps (labels on candles, captions over 3 lines), then render the video.
4. Commit the json + mp4, tick the lesson in `curriculum.md`, push to main.
5. Schedule it in Metricool (brand kenon.joshua) at 19:00 Africa/Kampala with the raw URL
   https://raw.githubusercontent.com/Kenonjoshua-blip/Trading-lessons/main/videos/lesson_NN.mp4
   on every connected network (TikTok, YouTube short, Instagram REEL if connected), with a caption,
   hashtags, "Not financial advice. Education only.", and AI-generated flags set.
