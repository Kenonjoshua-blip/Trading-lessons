# Trading Made Simple

Daily 50 to 60 second trading lessons (see the Viral format in DAILY.md): moving candles, buyer and seller stickmen, AI voiceover and word-by-word captions. Vertical 1080x1920 for TikTok, YouTube Shorts and Instagram Reels.

- `curriculum.md`: the 45-lesson course, ticked as lessons are posted
- `lessons/lesson_NN.json`: one spec per lesson (candles, what the voice says, labels, stickmen)
- `videos/lesson_NN.mp4`: finished videos
- `engine.py`: turns a lesson spec into a video
- `DAILY.md`: the daily routine

## Setup (once per machine)
```
pip install --break-system-packages kokoro-onnx soundfile numpy pillow
mkdir -p tts
curl -L -o tts/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -L -o tts/voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

## Make a lesson
```
python3 engine.py lessons/lesson_02.json preview.png --stills   # quick contact sheet, one frame per beat
python3 engine.py lessons/lesson_02.json videos/lesson_02.mp4   # full voiced video (~1.5 min)
```
