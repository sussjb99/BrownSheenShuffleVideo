"""Render an animated lip-sync video for brown_sheen_shuffle.mp3.

Character: a cute cartoon singer whose face is a butt, singing into a
mic stand on a small stage. Mouth shapes (visemes) are driven by the
word timings in transcript.json; the body bounces with the audio energy.
"""
import json
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
FPS = 24
DUR = 100.05
N_FRAMES = int(DUR * FPS)
OUT = "brownsheen_animated.mp4"
AUDIO = "brown_sheen_shuffle.mp3"

# ---------------------------------------------------------------- transcript
tr = json.load(open("transcript.json"))
VOWELS = "aeiouy"
VISEME = {"a": "wide", "e": "med", "i": "narrow", "o": "round", "u": "pucker", "y": "narrow"}

words = []
for w in tr["words"]:
    clean = w["word"].lower().strip(".,!?;:\"'")
    if clean:
        words.append((w["start"], w["end"], clean))


def word_events(word):
    """Split a word into vowel-driven mouth events (fractions of word duration).

    Events span the whole word: the first event starts at 0, the last ends at 1,
    and boundaries sit at midpoints between consecutive vowels.
    """
    vpos = [i for i, c in enumerate(word) if c in VOWELS]
    n = max(len(word), 1)
    if not vpos:
        return [(0.0, 1.0, "pucker")]
    ev = []
    for k, vp in enumerate(vpos):
        s = 0.0 if k == 0 else (vpos[k - 1] + vp) / 2 / n
        e = 1.0 if k == len(vpos) - 1 else (vp + vpos[k + 1]) / 2 / n
        ev.append((s, e, VISEME[word[vp]]))
    return ev


event_cache = {w: word_events(w) for _, _, w in words}


def mouth_state(t):
    """Return (viseme, openness 0..1) at time t."""
    for s, e, wd in words:
        if s <= t < e:
            evs = event_cache[wd]
            p = (t - s) / max(e - s, 1e-6)
            for es, ee, vis in evs:
                if es <= p < ee:
                    local = (p - es) / max(ee - es, 1e-6)
                    curve = math.sin(math.pi * min(max(local, 0.0), 1.0)) ** 0.7
                    return vis, max(curve, 0.15)
            return "closed", 0.1
    return "closed", 0.0


MOUTH_SHAPES = {
    "wide": (54, 44),
    "med": (42, 30),
    "narrow": (50, 16),
    "round": (26, 34),
    "pucker": (18, 20),
    "closed": (38, 6),
}

# ---------------------------------------------------------------- audio envelope
audio = np.fromfile("audio16k.f32", dtype=np.float32)
win, hop = 1600, 800  # 100 ms window, 50 ms hop @16 kHz
n_win = max(1, (len(audio) - win) // hop)
rms = np.sqrt(np.array([np.mean(audio[i * hop : i * hop + win] ** 2) for i in range(n_win)]))
ref = np.percentile(rms, 95)
env = np.clip(rms / ref, 0, 1)
# smooth
k = np.ones(5) / 5
env = np.convolve(env, k, mode="same")


def energy_at(t):
    i = int(t * 16000 / hop)
    return float(env[min(i, len(env) - 1)])


# ---------------------------------------------------------------- background cache
def _load_font(candidates, size):
    """Load the first available TrueType font; fall back to Pillow's default."""
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)  # Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()


FONT_TITLE = _load_font([
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",          # Linux (Debian/Ubuntu)
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",  # Linux (RHEL/Fedora)
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",             # macOS
    "C:\\Windows\\Fonts\\arialbd.ttf",                               # Windows
], 44)
FONT_SMALL = _load_font([
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
], 22)


def make_background():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    # vertical gradient
    top = np.array([26, 16, 48])
    bot = np.array([58, 30, 84])
    for y in range(H):
        f = y / H
        c = tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    # spotlight glow behind character
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W // 2 - 330, 40, W // 2 + 330, 640], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    img.paste((120, 90, 160), (0, 0), glow)
    # stage floor
    d.rectangle([0, 620, W, H], fill=(46, 28, 52))
    d.line([(0, 620), (W, 620)], fill=(90, 60, 110), width=4)
    # curtains on the sides
    for x0, x1 in [(0, 110), (W - 110, W)]:
        d.rectangle([x0, 0, x1, 640], fill=(122, 31, 43))
        for fx in range(x0 + 18, x1, 34):
            d.line([(fx, 0), (fx, 640)], fill=(96, 22, 33), width=8)
        d.rectangle([x0, 600, x1, 648], fill=(88, 20, 30))
    # title
    title = "BROWN SHEEN SHUFFLE"
    tb = d.textbbox((0, 0), title, font=FONT_TITLE)
    d.text(((W - (tb[2] - tb[0])) // 2, 26), title, font=FONT_TITLE, fill=(255, 214, 130))
    sub = "live at the Brown Sheen Club"
    sb = d.textbbox((0, 0), sub, font=FONT_SMALL)
    d.text(((W - (sb[2] - sb[0])) // 2, 82), sub, font=FONT_SMALL, fill=(200, 170, 220))
    return img


BG = make_background()

# ---------------------------------------------------------------- character drawing
SKIN = (244, 197, 152)
SKIN_DARK = (196, 140, 92)
SHIRT = (64, 160, 150)
PANTS = (52, 58, 92)
SHOE = (30, 30, 36)
MOUTH_DARK = (92, 32, 44)
TONGUE = (214, 96, 106)


def draw_note(d, x, y, s, alpha_col):
    """Simple eighth note: head + stem + flag."""
    r = 9 * s
    d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=alpha_col)
    d.line([(x + r * 0.85, y - r * 0.2), (x + r * 0.85, y - 34 * s)], fill=alpha_col, width=max(2, int(3 * s)))
    d.polygon(
        [(x + r * 0.85, y - 34 * s), (x + r * 0.85 + 14 * s, y - 26 * s), (x + r * 0.85, y - 18 * s)],
        fill=alpha_col,
    )


NOTES = [  # (x_base, phase, speed, size, side)
    (220, 0.0, 0.16, 1.0, -1),
    (330, 2.1, 0.13, 0.8, 1),
    (980, 1.2, 0.15, 0.9, -1),
    (1080, 3.4, 0.12, 1.1, 1),
    (430, 4.5, 0.17, 0.7, -1),
    (870, 5.6, 0.14, 0.85, 1),
]


def draw_frame(t):
    img = BG.copy()
    d = ImageDraw.Draw(img, "RGBA")

    # floating notes (behind character)
    for xb, ph, spd, s, side in NOTES:
        cyc = (t * spd + ph) % 1.0
        y = 560 - cyc * 420
        x = xb + math.sin(cyc * 6.28 + ph) * 26 * side
        alpha = int(200 * math.sin(math.pi * cyc))
        if alpha > 8:
            draw_note(d, x, y, s, (255, 224, 150, alpha))

    env = energy_at(t)
    bob = -16 * env
    sway = 7 * math.sin(2 * math.pi * 0.45 * t) + 4 * env
    cx = 640 + sway
    cy = 292 + bob

    # ---------------- body ----------------
    # legs
    d.rounded_rectangle([cx - 58, cy + 250, cx - 12, cy + 330], radius=16, fill=PANTS)
    d.rounded_rectangle([cx + 12, cy + 250, cx + 58, cy + 330], radius=16, fill=PANTS)
    d.ellipse([cx - 74, cy + 318, cx - 4, cy + 344], fill=SHOE)
    d.ellipse([cx + 4, cy + 318, cx + 74, cy + 344], fill=SHOE)
    # arms (swing gently with the beat)
    a1 = 0.5 * math.sin(2 * math.pi * 0.8 * t) + env * 0.5
    a2 = 0.5 * math.sin(2 * math.pi * 0.8 * t + math.pi) + env * 0.5
    for side, ang in [(-1, a1), (1, a2)]:
        sx, sy = cx + side * 78, cy + 130
        ex, ey = sx + side * (60 + 26 * ang), sy + 96 + 10 * ang
        d.line([(sx, sy), (ex, ey)], fill=SHIRT, width=22)
        d.ellipse([ex - 13, ey - 13, ex + 13, ey + 13], fill=SKIN)
    # torso
    d.rounded_rectangle([cx - 88, cy + 96, cx + 88, cy + 268], radius=58, fill=SHIRT)
    d.rounded_rectangle([cx - 30, cy + 96, cx + 30, cy + 128], radius=12, fill=(48, 128, 120))
    # neck
    d.rectangle([cx - 22, cy + 66, cx + 22, cy + 108], fill=SKIN)

    # ---------------- butt face ----------------
    # outer silhouette (outline pass) then fill pass
    for rr, col in [(98, SKIN_DARK), (92, SKIN)]:
        d.ellipse([cx - 52 - rr, cy - rr, cx - 52 + rr, cy + rr], fill=col)
        d.ellipse([cx + 52 - rr, cy - rr, cx + 52 + rr, cy + rr], fill=col)
    # crease
    d.arc([cx - 14, cy - 70, cx + 14, cy + 86], start=250, end=290, fill=SKIN_DARK, width=6)
    d.line([(cx, cy - 66), (cx, cy + 80)], fill=SKIN_DARK, width=5)
    # blush
    d.ellipse([cx - 96, cy + 2, cx - 56, cy + 30], fill=(240, 150, 150))
    d.ellipse([cx + 56, cy + 2, cx + 96, cy + 30], fill=(240, 150, 150))
    # eyes (blink every ~3.1 s)
    blinking = (t % 3.1) < 0.16
    for side in (-1, 1):
        ex, ey = cx + side * 50, cy - 36 - env * 4
        if blinking:
            d.line([(ex - 16, ey), (ex + 16, ey)], fill=(60, 40, 30), width=5)
        else:
            d.ellipse([ex - 19, ey - 23, ex + 19, ey + 23], fill=(255, 255, 255), outline=(60, 40, 30), width=3)
            px = ex - side * 4  # look slightly toward center
            d.ellipse([px - 8, ey - 8 + 3, px + 8, ey + 8 + 3], fill=(40, 28, 24))
            d.ellipse([px - 3, ey - 6, px + 3, ey], fill=(255, 255, 255))
        # eyebrow
        d.arc([ex - 20, ey - 44 - env * 6, ex + 20, ey - 16 - env * 6], start=200, end=340, fill=(90, 60, 40), width=5)

    # mouth (viseme-driven), centered on the crease
    vis, openv = mouth_state(t)
    mw, mh = MOUTH_SHAPES[vis]
    mw *= 0.4 + 0.6 * openv
    mh = max(6, mh * openv)
    mx, my = cx, cy + 46
    d.ellipse([mx - mw / 2, my - mh / 2, mx + mw / 2, my + mh / 2], fill=MOUTH_DARK, outline=(70, 24, 34), width=3)
    if openv > 0.45 and vis in ("wide", "med", "round"):
        d.ellipse([mx - mw * 0.28, my + mh * 0.05, mx + mw * 0.28, my + mh * 0.42], fill=TONGUE)

    # ---------------- microphone stand (in front) ----------------
    d.rectangle([634, 402, 646, 648], fill=(150, 154, 162), outline=(90, 92, 100), width=2)
    d.ellipse([584, 636, 696, 662], fill=(70, 72, 80))
    d.ellipse([596, 640, 684, 658], fill=(110, 112, 122))
    # mic clip + capsule
    d.rounded_rectangle([628, 398, 652, 424], radius=6, fill=(80, 82, 90))
    d.rounded_rectangle([618, 348, 662, 406], radius=20, fill=(52, 54, 62), outline=(30, 31, 36), width=3)
    for gy in range(356, 398, 8):
        d.line([(624, gy), (656, gy)], fill=(88, 90, 100), width=2)
    d.ellipse([622, 352, 658, 388], outline=(120, 122, 132), width=2)

    return img


def main():
    only = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if only is not None:
        draw_frame(only / FPS).save(f"preview_{only:04d}.png")
        print(f"saved preview_{only:04d}.png")
        return

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", AUDIO,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", OUT,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        t = i / FPS
        frame = draw_frame(t)
        proc.stdin.write(frame.tobytes())
        if i % 240 == 0:
            print(f"frame {i}/{N_FRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("done:", OUT, "rc=", proc.returncode)


if __name__ == "__main__":
    main()