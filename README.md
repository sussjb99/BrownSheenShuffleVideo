# Brown Sheen Shuffle — Animated Lip-Sync Video

![Preview frame](preview.jpg)

Generates an animated music video (`brownsheen_animated.mp4`) from a single
audio track (`brown_sheen_shuffle.mp3`). The video features a cartoon singer
whose face is a butt, singing into a mic on a stage. The mouth is
**lip-synced** using word-level speech recognition timings, and the character
**bounces and sways** in sync with the music's energy envelope.

## Pipeline Overview

```
brown_sheen_shuffle.mp3
        │
        ├─► ffmpeg ──► audio16k.f32  (raw 16 kHz mono float32 PCM)
        │
        ├─► transcribe.py ──► transcript.json  (word timings via faster-whisper)
        │
        └─► render.py ──► brownsheen_animated.mp4  (animation + audio mux)
```

1. **Extract raw audio** — decode the MP3 to raw float32 samples so Python can
   analyze it with numpy.
2. **Transcribe** — run Whisper to get a word-by-word transcript with start/end
   timestamps. These timings drive the mouth shapes.
3. **Render** — draw each frame with Pillow and pipe raw video frames into
   ffmpeg, which encodes video (libx264) and muxes the original audio (AAC).

## Requirements

- Python 3.12 (or compatible)
- `numpy`, `Pillow`, `faster-whisper` (pinned versions in `requirements.txt`)
- `ffmpeg` (on PATH)
- A TrueType font for the title (DejaVu on Linux, Arial on macOS/Windows).
  Any of these work; the renderer falls back to Pillow's built-in font if none
  are found.

```bash
pip install -r requirements.txt
```

## Step-by-Step

### 1. Extract raw audio for processing

Both the transcriber and the renderer read audio from a raw float32 file at
16 kHz mono:

```bash
ffmpeg -y -i brown_sheen_shuffle.mp3 -ac 1 -ar 16000 -f f32le audio16k.f32
```

### 2. Transcribe the song (word-level timestamps)

```bash
python3 transcribe.py          # uses the "base" Whisper model
python3 transcribe.py small    # or any other model size for better accuracy
```

Outputs `transcript.json` containing detected language, duration, lines, and
per-word start/end times. On CPU, the model runs with int8 quantization.

### 3. Render the video

```bash
python3 render.py
```

This draws ~2,400 frames (100.05 s × 24 fps at 1280×720) and pipes them to
ffmpeg, which writes `brownsheen_animated.mp4` with the original audio.
Progress is printed every 240 frames.

To preview a single frame without rendering the whole video:

```bash
python3 render.py 240   # saves preview_0240.png (frame number / FPS)
```

### 4. Result

`brownsheen_animated.mp4` — H.264 (CRF 20) + AAC 192k, trimmed to the audio
length (`-shortest`).

## How the Animation Works

| Element | Driven by |
|---|---|
| **Mouth shape (visemes)** | Word timings from `transcript.json`. Each word is split into vowel-driven mouth events (`wide`, `med`, `narrow`, `round`, `pucker`); openness follows a sine curve across each event. |
| **Body bob / sway** | RMS energy envelope of the audio (100 ms windows, 50 ms hop, smoothed) — louder passages make the character bounce higher. |
| **Arm swing, eyebrow raises** | Audio energy + a slow sine oscillator (~0.45 Hz sway, ~0.8 Hz arm swing). |
| **Blinking** | Time-based — eyes close briefly every ~3.1 seconds. |
| **Floating music notes** | Time-based animation with sine-wave horizontal drift and fade in/out. |
| **Background** | Static stage: purple gradient, spotlight glow, curtains, floor, and the title "BROWN SHEEN SHUFFLE / live at the Brown Sheen Club". |

## License

GPL-3.0-only — see [LICENSE](LICENSE).
Copyright (C) 2026 sussjb99.

## Files

| File | Purpose |
|---|---|
| `brown_sheen_shuffle.mp3` | Source audio track |
| `audio16k.f32` | Intermediate raw audio (16 kHz mono float32) — regenerated in step 1 |
| `transcribe.py` | Whisper transcription with word timestamps |
| `transcript.json` | Word-level timing data used for lip-sync |
| `render.py` | Frame drawing + ffmpeg encoding |
| `brownsheen_animated.mp4` | Final output video |
| `README.md` | This file |

## Tuning

- **Resolution / framerate / duration**: edit `W`, `H`, `FPS`, `DUR` in
  `render.py`.
- **Viseme shapes**: adjust the width/height pairs in `MOUTH_SHAPES`.
- **Bob intensity**: change the `16 * env` bob amplitude in `draw_frame`.
- **Quality**: tweak ffmpeg's `-crf` / `-preset` in the render command.