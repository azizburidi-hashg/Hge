"""Composite the reel: background -> 3D inserts / text behind the speaker -> speaker cutout (with glow) -> captions.
python shots/reel/comp.py [--stills 1,2,3 seconds]   (stills go to shots/reel/reel-still-<sec>.png)
"""
import json
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
R = "shots/reel/"
T = json.load(open(R + "src/timing.json"))
DUR = T["dur"]
N = round(DUR * FPS)
CUT = [s["cut"] for s in T["segs"] if "cut" in s] + [DUR]   # clip starts: 0, 2.433, 12.4, 22.733, 26.0, 28.533, 32.133
FB = R + "fonts/Tajawal-Black.ttf"
FX = R + "fonts/Tajawal-ExtraBold.ttf"
RED = (229, 57, 53)
AMBER = (255, 170, 60)
WHITE = (255, 255, 255)

# words as said, with Whisper's one misspelling fixed (لأنهاء -> لإنهاء)
FIX = {"لأنهاء": "لإنهاء"}
KEY = {"شوهت", "عماير", "عظم", "التكاليف", "الجدوى", "التصميم", "الخلاصة", "تضافر", "الأمانات", "العقار", "عاجلة", "تشوه"}


def ease_out(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = min(max(t, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def text_img(txt, size, color=WHITE, path=FB, stroke=0, stroke_color=(0, 0, 0), glow=None, pad=40):
    """RGBA image of one RTL Arabic line; optional coloured glow."""
    f = font(path, size)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), txt, font=f, direction="rtl", language="ar", stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=f, fill=color + (255,), direction="rtl", language="ar",
                            stroke_width=stroke, stroke_fill=stroke_color + (255,))
    if glow:
        g = Image.new("RGBA", im.size, glow + (0,))
        g.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(size * 0.18)).point(lambda v: min(255, int(v * 1.6))))
        g.alpha_composite(im)
        im = g
    return im


def rich_line(words, size, keys, base=WHITE, hot=RED, stroke=6, gap=0.28):
    """Caption line: words right-to-left, keywords in red, black stroke, soft shadow."""
    ims = [text_img(w, size, hot if w in keys else base, FB, stroke, (0, 0, 0), pad=10) for w in words]
    sp = int(size * gap)
    wtot = sum(i.width for i in ims) + sp * (len(ims) - 1)
    hmax = max(i.height for i in ims)
    out = Image.new("RGBA", (wtot + 60, hmax + 60), (0, 0, 0, 0))
    x = out.width - 30
    for i in ims:                       # RTL: first word on the right
        x -= i.width
        out.alpha_composite(i, (x, 30 + (hmax - i.height) // 2))
        x -= sp
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sh.putalpha(out.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.7)))
    sh.alpha_composite(out)
    return sh


def card(txt, h=150, accent=AMBER):
    """Dark glass card with a glowing amber border and a red mark, sized to its text."""
    t = text_img(txt, 60, WHITE, FB, pad=6)
    w = t.width + 190
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, 40 + w, 40 + h), 28, fill=(14, 12, 10, 215), outline=accent + (255,), width=5)
    glow = Image.new("RGBA", im.size, accent + (0,))
    glow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.8)))
    glow.alpha_composite(im)
    glow.alpha_composite(t, (40 + w - 40 - t.width, 40 + (h - t.height) // 2))
    m = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    md = ImageDraw.Draw(m)
    md.ellipse((4, 4, 92, 92), fill=RED + (255,))
    md.line((30, 30, 66, 66), fill=WHITE + (255,), width=10)
    md.line((66, 30, 30, 66), fill=WHITE + (255,), width=10)
    glow.alpha_composite(m, (40 + 34, 40 + (h - 96) // 2))
    return glow


def pill(txt, color):
    t = text_img(txt, 76, WHITE, FB, pad=6)
    w, h = t.width + 90, t.height + 50
    im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 30, 30 + w, 30 + h), h // 2, fill=color + (235,))
    g = Image.new("RGBA", im.size, color + (0,))
    g.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(20)))
    g.alpha_composite(im)
    g.alpha_composite(t, (30 + (w - t.width) // 2, 30 + (h - t.height) // 2))
    return g


def paste(dst, im, cx, cy, alpha=1.0, scale=1.0):
    """Alpha-composite im centred at (cx, cy) on float RGB dst (H, W, 3) 0..1."""
    if alpha <= 0.003 or scale <= 0.01:
        return
    scale = min(scale, (W - 40) / im.width)
    if abs(scale - 1) > 0.002:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255
    x0, y0 = int(cx - im.width / 2), int(cy - im.height / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + im.width), min(H, y0 + im.height)
    if xa >= xb or ya >= yb:
        return
    s = a[ya - y0:yb - y0, xa - x0:xb - x0]
    al = s[..., 3:4] * alpha
    dst[ya:yb, xa:xb] = dst[ya:yb, xa:xb] * (1 - al) + s[..., :3] * al


# ---------------------------------------------------------------- pre-built layers
L = {}
L["hook1"] = text_img("شوّهت", 230, WHITE, FB, glow=RED)
L["hook2"] = text_img("مدننا", 360, WHITE, FB, glow=RED)
L["hook_sub"] = text_img("عقارات", 120, RED, FB, glow=(0, 0, 0))
L["azm"] = text_img("عماير عظم", 190, RED, FB, glow=(0, 0, 0))
L["years"] = text_img("على شوارع رئيسية من سنوات", 66, WHITE, FX, glow=(0, 0, 0))
L["why"] = text_img("لماذا؟", 200, WHITE, FB, glow=RED)
L["c1"] = card("أخطاء في دراسة التكاليف")
L["c2"] = card("أخطاء في دراسة الجدوى")
L["c3"] = card("أخطاء في دراسة التصميم")
L["khul"] = text_img("الخلاصة", 230, AMBER, FB, glow=(120, 50, 0))
L["tadafur"] = text_img("ضرورة تضافر الجهود", 96, WHITE, FB, glow=(0, 0, 0))
L["amanat"] = pill("الأمانات", (32, 88, 170))
L["mullak"] = pill("ملاك العقار", (176, 98, 20))
L["plus"] = text_img("+", 150, WHITE, FB, glow=AMBER)
L["hulul"] = text_img("حلول عاجلة", 170, AMBER, FB, glow=(0, 0, 0))
L["end1"] = text_img("حتى لا تشوّه", 170, WHITE, FB, glow=RED)
L["end2"] = text_img("مدننا", 360, WHITE, FB, glow=RED)

# captions: group words into short lines (max 3 words, break at clip cuts)
words = [dict(w, w=FIX.get(w["w"], w["w"])) for w in T["words"]]
for w in words:                                   # Whisper starts a clip's first word early: clamp to the clip start + 0.05
    w["s"] = max(w["s"], CUT[w["clip"] - 1] + 0.05)
groups, cur = [], []
for w in words:
    if cur and (len(cur) == 3 or w["clip"] != cur[-1]["clip"]):
        groups.append(cur)
        cur = []
    cur.append(w)
groups.append(cur)
CAP = []
for g in groups:
    clip_end = CUT[g[-1]["clip"]]
    CAP.append({"s": g[0]["s"], "e": clip_end - 0.02 if g is groups[-1] or True else g[-1]["e"],
                "img": rich_line([x["w"] for x in g], 92, KEY), "words": g})
for i in range(len(CAP) - 1):                     # each line lasts until the next one starts
    CAP[i]["e"] = min(CAP[i]["e"], CAP[i + 1]["s"])

# ---------------------------------------------------------------- video readers
def reader(path, fmt, ch):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         stdout=subprocess.PIPE)
    size = W * H * ch
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            return
        yield np.frombuffer(b, np.uint8).reshape(H, W, ch)


def load_clip(path):
    import os
    if not os.path.exists(path):
        print("missing", path, "(placeholder)")
        return [np.full((H, W, 3), 40, np.uint8)]
    return [f for f in reader(path, "rgb24", 3)]


SKEL = FIN = None


def clip_frame(frames, t, t0, t1):
    """Frame of an insert stretched to fill [t0, t1]."""
    k = int((t - t0) / (t1 - t0) * len(frames))
    return frames[min(max(k, 0), len(frames) - 1)].astype(np.float32) / 255


VIG = None


def vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W * 0.75)) ** 2 + ((y - H * 0.45) / (H * 0.62)) ** 2)
    return np.clip(1.15 - r * 0.75, 0.25, 1.0)[..., None]


def grade_room(v, dark):
    """Room background: desaturate, cool, darken by `dark` (0 = original, 1 = very dark)."""
    g = v.mean(axis=2, keepdims=True)
    v = v * (1 - 0.55 * dark) + g * 0.55 * dark
    v = v * np.array([0.9, 0.95, 1.05]) * (1 - 0.72 * dark)
    return v


def grade_speaker(v, night):
    """Speaker: a touch of contrast and warmth; darker and warmer on the night street."""
    v = np.clip((v - 0.5) * 1.08 + 0.5, 0, 1)
    v = v * np.array([1.04, 1.0, 0.95])
    return v * (1 - 0.18 * night) + np.array([0.06, 0.03, 0.0]) * night


def sec(t):
    for i in range(len(CUT) - 1):
        if CUT[i] <= t < CUT[i + 1]:
            return i
    return len(CUT) - 2


def frame(n, v, a):
    t = n / FPS
    s = sec(t)
    v = v.astype(np.float32) / 255
    a = np.asarray(Image.fromarray(a).filter(ImageFilter.MinFilter(5)), np.float32)
    a = np.clip((a[..., None] / 255 - 0.1) / 0.85, 0, 1)
    night = 0.0
    # ---------------- background
    if s == 1 or (s == 2 and t < CUT[2] + 0.35):
        bg = clip_frame(SKEL, t, CUT[1], CUT[2])
        night = 1.0
        if s == 2:                                  # dissolve back to the dark room
            k = (t - CUT[2]) / 0.35
            bg = bg * (1 - k) + grade_room(v, 1.0) * k
            night = 1 - k
        if t < CUT[1] + 0.3:                        # dissolve in from the room
            k = (t - CUT[1]) / 0.3
            bg = grade_room(v, 0.8) * (1 - k) + bg * k
    elif s == 5:
        bg = clip_frame(FIN, t, CUT[5], CUT[6])
        night = 1.0
        if t < CUT[5] + 0.3:
            k = (t - CUT[5]) / 0.3
            bg = grade_room(v, 1.0) * (1 - k) + bg * k
    else:
        dark = {0: 0.8, 2: 1.0, 3: 1.0, 4: 1.0, 6: 0.9}[s]
        if s == 0 and t < 0.25:
            dark *= t / 0.25
        bg = grade_room(v, dark)
    out = bg.copy()

    # ---------------- behind the speaker
    if s == 0:
        k = ease_back((t - 0.15) / 0.45)
        paste(out, L["hook_sub"], 520, 560, min(1, (t - 0.1) / 0.2), 0.6 + 0.4 * k)
        k2 = ease_back((t - 0.85) / 0.45)
        paste(out, L["hook1"], 520, 770, min(1, max(0, (t - 0.85) / 0.2)), 0.5 + 0.5 * k2)
        k3 = ease_back((t - 1.55) / 0.45)
        paste(out, L["hook2"], 540, 1060, min(1, max(0, (t - 1.55) / 0.2)), 0.5 + 0.5 * k3)
    if s == 1:
        if t > 7.0:
            k = ease_back((t - 7.0) / 0.5)
            paste(out, L["azm"], 540, 560, min(1, (t - 7.0) / 0.2), 0.5 + 0.5 * k)
        if t > 9.3:
            paste(out, L["years"], 540, 740, min(1, (t - 9.3) / 0.3), 1.0)
    if s == 2:
        k = ease_back((t - 12.5) / 0.45)
        why_a = min(1, max(0, (t - 12.5) / 0.2)) * (1 - min(1, max(0, (t - 14.9) / 0.4)) * 0.75)
        paste(out, L["why"], 500, 330, why_a, 0.6 + 0.4 * k * (1 - 0.35 * min(1, max(0, (t - 14.9) / 0.4))))
        for key, ts, y in (("c1", 15.3, 560), ("c2", 18.5, 760), ("c3", 21.4, 960)):
            if t > ts:
                k = ease_out((t - ts) / 0.4)
                paste(out, L[key], 450 - 260 * (1 - k), y, min(1, (t - ts) / 0.25), 0.92)
    if s == 3:
        k = ease_back((t - CUT[3] - 0.05) / 0.5)
        paste(out, L["khul"], 540, 980, min(1, (t - CUT[3]) / 0.15), 0.5 + 0.5 * k)
        if t > 23.6:
            paste(out, L["tadafur"], 540, 700, min(1, (t - 23.6) / 0.3), 0.85 + 0.15 * ease_out((t - 23.6) / 0.4))
    if s == 4:
        ka = ease_back((t - 26.15) / 0.45)
        paste(out, L["amanat"], 300, 520, min(1, max(0, (t - 26.15) / 0.2)), ka)
        kb = ease_back((t - 27.0) / 0.45)
        paste(out, L["mullak"], 760, 720, min(1, max(0, (t - 27.0) / 0.2)), kb)
        if t > 27.5:
            paste(out, L["plus"], 540, 615, min(1, (t - 27.5) / 0.2), ease_back((t - 27.5) / 0.4))
    if s == 5 and t > 29.2:
        k = ease_back((t - 29.2) / 0.45)
        paste(out, L["hulul"], 460, 330, min(1, (t - 29.2) / 0.2), 0.5 + 0.5 * k)
    if s == 6:
        k = ease_back((t - 32.3) / 0.5)
        paste(out, L["end1"], 540, 770, min(1, max(0, (t - 32.3) / 0.25)), 0.6 + 0.4 * k)
        k = ease_back((t - 33.45) / 0.45)
        paste(out, L["end2"], 540, 1060, min(1, max(0, (t - 33.45) / 0.2)), 0.5 + 0.5 * k)

    # ---------------- speaker: warm outer glow on 3D sections, then the cutout
    if night > 0:
        small = Image.fromarray((a[..., 0] * 255).astype(np.uint8)).resize((W // 4, H // 4))
        gl = np.asarray(small.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR), np.float32)[..., None] / 255
        out = out + gl * (1 - a) * np.array([1.0, 0.55, 0.2]) * 0.35 * night
    out = out * (1 - a) + grade_speaker(v, night) * a

    # ---------------- punch-in zoom at each clip start and on key hits
    z = 1.0
    for c in CUT[:-1] + [7.2, 15.3, 18.5, 21.4]:
        if c <= t < c + 0.5:
            z = max(z, 1.0 + 0.07 * (1 - ease_out((t - c) / 0.5)))
    z *= 1.0 + 0.04 * ((t - CUT[s]) / (CUT[s + 1] - CUT[s]))      # slow push through each clip
    if z > 1.001:
        im = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
        cw, ch = W / z, H / z
        x0, y0 = (W - cw) * 0.6, (H - ch) * 0.45
        im = im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        out = np.asarray(im, np.float32) / 255

    # ---------------- flash on hard section changes
    for c in (CUT[1], CUT[3], CUT[5]):
        if c <= t < c + 0.2:
            out = out + (1 - (t - c) / 0.2) * 0.35

    # ---------------- captions (pop in)
    for c in CAP:
        if c["s"] <= t < c["e"]:
            k = ease_back((t - c["s"]) / 0.18)
            paste(out, c["img"], W / 2, 1530, min(1, (t - c["s"]) / 0.08), 0.85 + 0.15 * k)

    # ---------------- finish: vignette, grain, fade out
    out = out * VIG
    out = out + (np.random.default_rng(n).standard_normal((H // 2, W // 2, 1)).astype(np.float32)
                 .repeat(2, 0).repeat(2, 1) * 0.022)
    if t > DUR - 0.35:
        out = out * max(0, (DUR - t) / 0.35)
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)


def main():
    global SKEL, FIN, VIG
    VIG = vignette()
    SKEL = load_clip(R + "skel.mp4")
    FIN = load_clip(R + "fin.mp4")
    stills = None
    if "--stills" in sys.argv:
        stills = [float(x) for x in sys.argv[sys.argv.index("--stills") + 1].split(",")]
        want = {round(s * FPS): s for s in stills}
    else:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                                "-pix_fmt", "yuv420p", R + "src/video_noaudio.mp4"], stdin=subprocess.PIPE)
    vr, ar = reader(R + "src/master.mp4", "rgb24", 3), reader(R + "src/alpha.mkv", "gray", 1)
    for n, (v, a) in enumerate(zip(vr, ar)):
        if stills is not None:
            if n in want:
                Image.fromarray(frame(n, v, a[..., 0])).save(R + f"reel-still-{want[n]:05.2f}.png")
            if n > max(want):
                break
            continue
        enc.stdin.write(frame(n, v, a[..., 0]).tobytes())
        if n % 60 == 0:
            print("frame", n, "of", N, flush=True)
    if stills is None:
        enc.stdin.close()
        enc.wait()
    print("done")


if __name__ == "__main__":
    main()
