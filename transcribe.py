import json, sys
import numpy as np
from faster_whisper import WhisperModel

model_size = sys.argv[1] if len(sys.argv) > 1 else "base"
model = WhisperModel(model_size, device="cpu", compute_type="int8")

audio = np.fromfile("audio16k.f32", dtype=np.float32)

segments, info = model.transcribe(
    audio,
    word_timestamps=True,
    vad_filter=True,
)

words = []
lines = []
for seg in segments:
    line = {"start": seg.start, "end": seg.end, "text": seg.text.strip()}
    lines.append(line)
    if seg.words:
        for w in seg.words:
            words.append({"start": w.start, "end": w.end, "word": w.word.strip()})

out = {"language": info.language, "duration": info.duration, "lines": lines, "words": words}
with open("transcript.json", "w") as f:
    json.dump(out, f, indent=1)

print(f"language={info.language} duration={info.duration:.1f}s words={len(words)}")
for l in lines:
    print(f"[{l['start']:7.2f} - {l['end']:7.2f}] {l['text']}")