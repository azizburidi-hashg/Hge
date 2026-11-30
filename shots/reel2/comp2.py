"""Obhur bridge reel: dark cinematic explainer composite.
Layers: background (graded room plate / map images / AI inserts / charcoal void) -> graphics behind the speaker
-> speaker cutout -> floating cards -> word-by-word captions -> grade, grain. Then the brand outro.
  python shots/reel2/comp2.py                 full render to src/video_noaudio.mp4
  python shots/reel2/comp2.py --stills 1,8.5  stills to shots/reel2/reel2-still-<sec>.png
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
R = "shots/reel2/"
T = json.load(open(R + "src/timing.json"))
SPEECH = T["dur"]                     # 55.43 s of speech
OUTRO = 3.6
DUR = SPEECH + OUTRO
N = round(DUR * FPS)
FONT_XB = R + "fonts/Tajawal-ExtraBold.ttf"
FONT_B = R + "fonts/Tajawal-Bold.ttf"
WHITE, RED, CHAR = (255, 255, 255), (229, 50, 59), (42, 44, 48)
FACE = (600, 1260)                    # face centre in the source frame (measured from the matte)

# ---------------------------------------------------------------- helpers
_fc = {}


def font(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    return _fc[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = clamp(t)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def text_img(txt, size, color=WHITE, path=FONT_XB, pad=20, shadow=True, stroke=0):
    f = font(path, size)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), txt, font=f, direction="rtl", language="ar", stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=f, fill=color + (255,), direction="rtl", language="ar",
                            stroke_width=stroke, stroke_fill=(10, 10, 12, 255))
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(max(4, size // 10))).point(lambda v: int(v * 0.65)))
        sh = sh.transform(sh.size, Image.AFFINE, (1, 0, 0, 0, 1, -4))
        sh.alpha_composite(im)
        im = sh
    return im


def big_number(txt, size):
    """White figure with a red copy offset behind it (+8, +10), the fake-extrusion look."""
    w = text_img(txt, size, WHITE, shadow=False)
    r = text_img(txt, size, RED, shadow=False)
    out = Image.new("RGBA", (w.width + 12, w.height + 14), (0, 0, 0, 0))
    out.alpha_composite(r, (10, 12))
    out.alpha_composite(w, (0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sh.putalpha(out.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.6)))
    sh.alpha_composite(out)
    return sh


def pill(txt, size=46, fill=(20, 21, 24, 225), outline=WHITE, color=WHITE, path=FONT_XB):
    t = text_img(txt, size, color, path, pad=4, shadow=False)
    w, h = t.width + 64, t.height + 30
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), h // 2, fill=fill, outline=outline + (200,), width=3)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.6)))
    sh.alpha_composite(im)
    sh.alpha_composite(t, (20 + (w - t.width) // 2, 20 + (h - t.height) // 2))
    return sh


def card(w, h, fill=(18, 19, 22, 230), outline=(255, 255, 255, 60)):
    im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 30, 30 + w, 30 + h), 28, fill=fill, outline=outline, width=2)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.7)))
    sh.alpha_composite(im)
    return sh


def paste(dst, im, cx, cy, alpha=1.0, scale=1.0, blur=0.0):
    """Composite RGBA im centred at (cx, cy) onto float RGB dst."""
    if alpha <= 0.004 or scale <= 0.02:
        return
    if abs(scale - 1) > 0.003:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if blur > 0.3:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im, np.float32) / 255
    x0, y0 = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + im.width), min(H, y0 + im.height)
    if xa >= xb or ya >= yb:
        return
    s = a[ya - y0:yb - y0, xa - x0:xb - x0]
    al = s[..., 3:4] * alpha
    dst[ya:yb, xa:xb] = dst[ya:yb, xa:xb] * (1 - al) + s[..., :3] * al


def pop(dst, im, cx, cy, t, t_in, t_out=None, float_amp=6):
    """Card entrance: scale 0.85 -> 1 and un-blur over 0.25 s, gentle float, fade out."""
    if t < t_in or (t_out is not None and t > t_out + 0.25):
        return
    k = ease_out((t - t_in) / 0.25)
    a = k
    if t_out is not None and t > t_out:
        a *= 1 - (t - t_out) / 0.25
    fy = math.sin((t - t_in) * 2.2) * float_amp
    paste(dst, im, cx, cy + fy + 10 * (1 - k), a, 0.85 + 0.15 * k, blur=(1 - k) * 8)


# ---------------------------------------------------------------- framing (source -> output crop)
def crop_box(z):
    cw, ch = W / z, H / z
    x0 = clamp(FACE[0] - cw / 2, 0, W - cw)
    y0 = clamp(FACE[1] - ch * 0.55, 0, H - ch)
    return (x0, y0, x0 + cw, y0 + ch)


def reframe(arr, z):
    """arr uint8 (H, W, C) -> cropped/zoomed float32 0..1."""
    im = Image.fromarray(arr)
    im = im.resize((W, H), Image.BICUBIC, box=crop_box(z))
    return np.asarray(im, np.float32) / 255


# ---------------------------------------------------------------- backgrounds
def cover(img, z=1.0, cx=0.5, cy=0.5):
    """Scale an image to cover 1080x1920 times z, centred at (cx, cy) of the image."""
    s = max(W / img.width, H / img.height) * z
    cw, ch = W / s, H / s
    x0 = clamp(cx * img.width - cw / 2, 0, img.width - cw)
    y0 = clamp(cy * img.height - ch / 2, 0, img.height - ch)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


MAP1 = Image.open(R + "img/map_sharm.jpg").convert("RGB")
MAP2 = Image.open(R + "img/map_bridge.jpg").convert("RGB")
# the bridge line across the sharm, in map_sharm.jpg pixels (shore to shore at one narrow point)
BR_A, BR_B = (296, 585), (652, 585)


def map1_frame(t):
    im = MAP1.copy()
    d = ImageDraw.Draw(im)
    if t > 6.4:                                   # red bridge line draws across the water
        k = ease_out((t - 6.4) / 1.2)
        xb = BR_A[0] + (BR_B[0] - BR_A[0]) * k
        d.line((BR_A[0], BR_A[1], xb, BR_B[1]), fill=RED, width=9)
        for p in (BR_A,) + (((xb, BR_B[1]),) if k > 0.98 else ()):
            d.ellipse((p[0] - 12, p[1] - 12, p[0] + 12, p[1] + 12), fill=WHITE, outline=RED, width=5)
    if t < 5.6:
        z, cy = 1.0 + 0.10 * (t / 5.6), 0.45
    else:
        k = ease_out((t - 5.6) / 2.5)
        z, cy = 1.10 + 0.25 * k, 0.45 + 0.03 * k
    return np.asarray(cover(im, z, 0.47, cy), np.float32) / 255


def map2_frame(t, t0):
    return np.asarray(cover(MAP2, 1.0 + 0.08 * (t - t0) / 2.0, 0.45, 0.45), np.float32) / 255


VOID = None


def void():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top, bot = np.array([0x1A, 0x1C, 0x1F], np.float32) / 255, np.array([0x0D, 0x0E, 0x10], np.float32) / 255
    g = top * (1 - y) + bot * y
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    spot = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - 520) / 640) ** 2))[..., None] * 0.07
    return np.broadcast_to(g, (H, W, 3)) + spot


class Insert:
    """Sequential reader for an AI insert, stretched to fill [t0, t1]."""

    def __init__(self, path, t0, t1):
        self.path, self.t0, self.t1 = path, t0, t1
        self.p = None
        self.n = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                     "stream=nb_read_frames", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip() or 0)
        self.k, self.cur = -1, None

    def frame(self, t):
        if self.p is None:
            self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.path, "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        want = min(self.n - 1, max(0, int((t - self.t0) / (self.t1 - self.t0) * self.n)))
        while self.k < want:
            b = self.p.stdout.read(W * H * 3)
            if len(b) < W * H * 3:
                break
            self.cur = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            self.k += 1
        return self.cur.astype(np.float32) / 255


# ---------------------------------------------------------------- timeline
CUT = [s["cut"] for s in T["segs"] if "cut" in s] + [SPEECH]
# (start, end, background, zoom, speaker-enter time or None = from start)
TL = [
    (0.00, 10.03, "map1", 1.30, None),
    (10.03, 11.70, "ins1", 1.30, 10.85),
    (11.70, 13.70, "map2", 1.30, None),
    (13.70, 16.63, "room", 1.55, None),
    (16.63, 20.20, "room", 1.30, None),
    (20.20, 23.73, "ins2", 1.30, 21.30),
    (23.73, 24.90, "room", 1.30, None),
    (24.90, 27.60, "room", 1.55, None),
    (27.60, 32.73, "ins3", 1.30, 28.75),
    (32.73, 34.70, "room", 1.55, None),
    (34.70, 36.28, "room", 1.30, None),
    (36.28, 42.77, "ins4", 1.30, 37.40),
    (42.77, 44.20, "room", 1.55, None),
    (44.20, 47.10, "ins5", 1.30, 45.20),
    (47.10, 48.20, "room", 1.55, None),
    (48.20, 53.40, "room", 1.30, None),
    (53.40, SPEECH, "room", 1.55, None),
]
INS = {}


def seg_at(t):
    for s in TL:
        if s[0] <= t < s[1]:
            return s
    return TL[-1]


def grade_room(v, a):
    """Moody plate: desaturate and darken the room much more than the speaker."""
    g = v.mean(axis=2, keepdims=True)
    bg = (v * 0.45 + g * 0.55) * 0.32 * np.array([0.95, 0.98, 1.05], np.float32)
    return bg * (1 - a) + v * a


def grade_speaker(v):
    v = np.clip((v - 0.5) * 1.10 + 0.5 - 0.035, 0, 1)
    g = v.mean(axis=2, keepdims=True)
    v = v * 0.85 + g * 0.15
    return v * np.array([1.02, 1.0, 0.97], np.float32)


def background(name, t, s0):
    if name == "map1":
        bg = map1_frame(t)
        return bg * 0.55 * np.array([0.95, 1.0, 1.05], np.float32)
    if name == "map2":
        return map2_frame(t, s0) * 0.55
    if name.startswith("ins"):
        return INS[name].frame(t) * 0.95
    return None


# ---------------------------------------------------------------- captions (word by word, keyword line in red)
WORDS = [  # (time, word) as spoken; Whisper fixes: الكورنيش, الأمير عبدالله الفيصل
    (0.05, "أهل"), (0.2, "جدة"), (0.6, "يشوفون"), (1.4, "المسافة"), (2.0, "بين"), (2.2, "أبحر"), (2.6, "الجنوبية"),
    (3.3, "وأبحر"), (4.1, "الشمالية"), (4.8, "بعيدة"),
    (5.65, "والحقيقة"), (6.5, "إن"), (7.0, "المسافة"), (7.7, "بينهم"), (8.1, "300"), (8.4, "متر"), (9.4, "فقط"),
    (10.08, "تخيّلوا"), (10.5, "لو"), (10.7, "الجسر"), (11.2, "موجود"), (11.7, "راح"), (12.4, "يربط"), (12.8, "طريق"),
    (13.2, "الكورنيش"), (13.7, "مع"), (14.3, "طريق"), (14.8, "الأمير"), (15.3, "عبدالله"), (15.7, "الفيصل"),
    (16.05, "الله"), (16.25, "يرحمه"),
    (16.68, "واليوم"), (17.2, "سكان"), (17.9, "أبحر"), (18.4, "الشمالية"), (19.1, "عشان"), (19.5, "يوصل"), (19.8, "جدة"),
    (20.2, "يضطر"), (21.2, "يلف"), (21.4, "الشرم"), (22.0, "كامل"), (22.4, "والعكس"), (23.2, "صحيح"),
    (23.78, "وهذا"), (24.3, "بدون"), (24.6, "شك"), (24.9, "يزيد"), (25.7, "المسافة"), (26.4, "والوقت"),
    (27.65, "ورسالتي"), (28.4, "اليوم"), (28.8, "إلى"), (29.4, "معالي"), (30.0, "أمين"), (30.3, "جدة"), (30.6, "ورجال"),
    (31.9, "الأعمال"),
    (32.78, "بضرورة"), (33.5, "تنفيذ"), (34.0, "الجسر"),
    (34.87, "والذي"), (35.4, "سيخلق"), (36.28, "نقلة"), (36.75, "نوعية"), (38.05, "في"), (38.9, "أبحر"), (40.5, "الشمالية"),
    (42.82, "وبدون"), (43.2, "شك"), (43.5, "لو"), (44.0, "تم"), (44.2, "تنفيذ"), (44.8, "الجسر"), (45.2, "بيكون"), (46.0, "له"),
    (46.2, "تأثير"), (46.7, "عالي"), (47.1, "على"), (47.2, "أبحر"), (47.6, "الشمالية"), (48.2, "من"), (48.8, "ناحية"),
    (49.3, "اجتماعية"), (50.0, "اقتصادية"), (51.4, "عقارية"), (52.6, "استثمارية"),
    (53.4, "وانتو"), (54.4, "ايش"), (54.8, "رأيكم؟"),
]
# phrases: (first word index, n words in white line, n words in red line, end time)
PHRASES = [
    (0, 3, 1, 2.0), (4, 3, 2, 4.78), (9, 0, 1, 5.6),
    (10, 4, 0, 8.05), (14, 0, 3, 10.03),
    (17, 2, 2, 11.65), (21, 3, 1, 13.65), (25, 2, 3, 16.0), (30, 2, 0, 16.63),
    (32, 2, 2, 19.05), (36, 3, 0, 20.15), (39, 1, 3, 22.35), (43, 2, 0, 23.73),
    (45, 3, 0, 24.85), (48, 1, 2, 27.6),
    (51, 2, 0, 28.75), (53, 2, 2, 30.55), (57, 1, 1, 32.73),
    (59, 1, 2, 34.7),
    (62, 2, 2, 38.0), (66, 1, 2, 42.77),
    (69, 4, 2, 45.15), (75, 2, 2, 47.05), (79, 1, 2, 48.15), (82, 2, 0, 49.25),
    (84, 0, 1, 49.95), (85, 0, 1, 51.35), (86, 0, 1, 52.55), (87, 0, 1, 53.35),
    (88, 1, 2, SPEECH),
]
CAP_SIZE, CAP_Y1, CAP_Y2, CAP_GAP = 76, 1350, 1448, 20
_wc = {}


def word_img(w, red):
    k = (w, red)
    if k not in _wc:
        _wc[k] = text_img(w, CAP_SIZE, RED if red else WHITE, FONT_XB, pad=14, stroke=5)
    return _wc[k]


def draw_line(dst, words, y, red, t):
    ims = [word_img(w, red) for _, w in words]
    tot = sum(i.width for i in ims) - 28 * len(ims) + CAP_GAP * (len(ims) - 1)
    x = W / 2 + tot / 2                                  # RTL: first word on the right
    for (tw, _), im in zip(words, ims):
        wv = im.width - 28
        k = ease_out((t - tw) / 0.14)
        if t >= tw:
            paste(dst, im, x - wv / 2, y + 14 * (1 - k), k, 0.9 + 0.1 * k)
        x -= wv + CAP_GAP


def captions(dst, t):
    for i0, nw, nr, end in PHRASES:
        ws = WORDS[i0:i0 + nw + nr]
        if not (ws[0][0] - 0.02 <= t < end):
            continue
        if nw and nr:
            draw_line(dst, ws[:nw], CAP_Y1, False, t)
            draw_line(dst, ws[nw:], CAP_Y2, True, t)
        else:
            draw_line(dst, ws, (CAP_Y1 + CAP_Y2) / 2, nr > 0, t)


# ---------------------------------------------------------------- graphics
G = {}


def build_graphics():
    G["south"] = pill("أبحر الجنوبية", 48)
    G["north"] = pill("أبحر الشمالية", 48)
    G["far"] = big_number("بعيدة؟", 200)
    G["300"] = big_number("300", 330)
    G["metre"] = text_img("متر فقط", 96, RED)
    G["illus"] = text_img("خط توضيحي", 30, (200, 200, 200), FONT_B)
    G["kurnaysh"] = pill("طريق الكورنيش", 50)
    G["faisal"] = pill("طريق الأمير عبدالله الفيصل", 50)
    G["obhur_n"] = pill("أبحر الشمالية", 50, outline=RED)
    G["jeddah"] = pill("جدة", 50)
    G["distance"] = pill("المسافة +", 52, fill=(20, 21, 24, 230), outline=RED, color=WHITE, path=FONT_XB)
    G["time"] = pill("الوقت +", 52, fill=(20, 21, 24, 230), outline=RED, color=WHITE, path=FONT_XB)
    G["to1"] = text_img("إلى معالي أمين جدة", 70, WHITE)
    G["to2"] = text_img("ورجال الأعمال", 70, WHITE)
    G["exec"] = big_number("تنفيذ الجسر", 170)
    G["check"] = pill("ضرورة", 54, fill=(229, 50, 59, 235), outline=WHITE)
    G["place"] = text_img("أبحر الشمالية — جدة", 84, WHITE)
    G["impact"] = big_number("تأثير عالي", 160)
    for k, w in (("social", "اجتماعية"), ("econ", "اقتصادية"), ("realty", "عقارية"), ("invest", "استثمارية")):
        G[k] = pill(w, 56)
        G[k + "_on"] = pill(w, 56, fill=(229, 50, 59, 240), outline=WHITE)


def clock_img(t, t0):
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((20, 20, 280, 280), fill=(18, 19, 22, 235), outline=WHITE, width=6)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        d.line((150 + 105 * math.sin(a), 150 - 105 * math.cos(a), 150 + 118 * math.sin(a), 150 - 118 * math.cos(a)),
               fill=WHITE, width=5)
    sweep = (t - t0) * 2.6                                  # the minute hand races: time adds up
    d.line((150, 150, 150 + 70 * math.sin(sweep / 12), 150 - 70 * math.cos(sweep / 12)), fill=WHITE, width=9)
    d.line((150, 150, 150 + 100 * math.sin(sweep), 150 - 100 * math.cos(sweep)), fill=RED, width=7)
    d.ellipse((138, 138, 162, 162), fill=RED)
    return im


def bubble_img(t):
    im = Image.new("RGBA", (420, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 400, 180), 50, fill=(245, 245, 245, 245))
    d.polygon([(300, 175), (350, 175), (330, 225)], fill=(245, 245, 245, 245))
    for k in range(3):
        on = int(t * 4) % 3 == k
        c = RED if on else (120, 120, 125)
        d.ellipse((130 + k * 70, 80, 170 + k * 70, 120), fill=c + (255,))
    return im


def behind_graphics(out, t):
    """Graphics placed behind the speaker cutout."""
    if t < 4.75:
        k = ease_back((t - 0.1) / 0.4)
        paste(out, G["south"], 780 + 300 * (1 - clamp((t - 0.1) / 0.4)), 330, clamp((t - 0.1) / 0.2), 0.9 + 0.1 * k)
        k = ease_back((t - 0.35) / 0.4)
        paste(out, G["north"], 300 - 300 * (1 - clamp((t - 0.35) / 0.4)), 330, clamp((t - 0.35) / 0.2), 0.9 + 0.1 * k)
        if t > 0.7:                                          # the gap between them, a red dashed line
            k = ease_out((t - 0.7) / 0.5)
            for x in range(450, 640, 34):
                if (x - 450) / 190 <= k:
                    out[326:336, x:x + 20] = np.array(RED, np.float32) / 255
    if 4.75 <= t < 5.6:                                      # "بعيدة؟" slams in behind the head
        k = ease_back((t - 4.75) / 0.35)
        paste(out, G["far"], 540, 860, clamp((t - 4.75) / 0.15), 0.6 + 0.4 * k)
    if 7.9 <= t < 10.03:                                     # 300 behind the head, slides in from the side
        k = ease_out((t - 7.9) / 0.35)
        paste(out, G["300"], 540 + 420 * (1 - k), 470, clamp((t - 7.9) / 0.15), 1.0, blur=(1 - k) * 14)
        if t > 8.35:
            paste(out, G["metre"], 540, 700, clamp((t - 8.35) / 0.2), 0.85 + 0.15 * ease_back((t - 8.35) / 0.3))
    if 6.5 <= t < 10.03:
        paste(out, G["illus"], 920, 1860, 0.8)
    if 32.73 <= t < 34.7 and t > 33.45:                     # تنفيذ الجسر behind the head
        k = ease_back((t - 33.45) / 0.4)
        paste(out, G["exec"], 540, 760, clamp((t - 33.45) / 0.15), 0.6 + 0.4 * k)
    if 44.2 <= t < 47.1 and t > 46.15:
        k = ease_back((t - 46.15) / 0.4)
        paste(out, G["impact"], 540, 640, clamp((t - 46.15) / 0.15), 0.6 + 0.4 * k)


def front_graphics(out, t):
    """Floating cards on the empty sides, above the speaker."""
    # Corniche / Prince Abdullah Al-Faisal link
    if 12.9 <= t < 16.63:
        pop(out, G["kurnaysh"], 760, 330 if t < 13.7 else 300, t, 12.95, 16.4)
    if 14.7 <= t < 16.63:
        pop(out, G["faisal"], 540, 470, t, 14.75, 16.4)
        k = ease_out((t - 14.9) / 0.5)
        if k > 0:
            out[360:360 + int(70 * k), 536:544] = np.array(RED, np.float32) / 255
    # North Obhur residents -> Jeddah
    if 17.85 <= t < 20.2:
        pop(out, G["obhur_n"], 760, 420, t, 17.9, 19.95)
    if 19.75 <= t < 20.2:
        pop(out, G["jeddah"], 300, 420, t, 19.8, 19.95)
    # distance and time grow
    if 24.85 <= t < 27.6:
        c = clock_img(t, 24.9)
        pop(out, c, 260, 560, t, 24.9, 27.35)
        pop(out, G["time"], 260, 780, t, 26.4, 27.35)
        pop(out, G["distance"], 820, 600, t, 25.7, 27.35)
    # the letter
    if 28.75 <= t < 32.73:
        if t > 28.8:
            c = card(820, 260)
            pop(out, c, 540, 470, t, 28.8, 32.5, 3)
            paste(out, G["to1"], 540, 430, clamp((t - 29.4) / 0.25))
            paste(out, G["to2"], 540, 530, clamp((t - 30.6) / 0.25))
            k = ease_out((t - 29.0) / 0.6)
            out[565:571, int(540 - 300 * k):int(540 + 300 * k)] = np.array(RED, np.float32) / 255
    if 33.45 <= t < 34.7:
        pop(out, G["check"], 860, 560, t, 33.95, 34.55)
    # North Obhur district label with a red underline
    if 38.85 <= t < 42.77:
        pop(out, G["place"], 540, 330, t, 38.9, 42.5, 3)
        k = ease_out((t - 39.1) / 0.5)
        out[388:396, int(540 - 260 * k):int(540 + 260 * k)] = np.array(RED, np.float32) / 255
    # four effects
    if 49.2 <= t < 53.4:
        spots = (("social", 790, 380, 49.3), ("econ", 290, 380, 50.0), ("realty", 790, 560, 51.4), ("invest", 290, 560, 52.6))
        for i, (k, x, y, ts) in enumerate(spots):
            nxt = spots[i + 1][3] if i + 1 < len(spots) else 53.4
            on = ts <= t < nxt
            pop(out, G[k + "_on"] if on else G[k], x, y, t, ts, 53.15, 4)
    if 53.4 <= t < SPEECH:
        pop(out, bubble_img(t), 540, 520, t, 53.45, SPEECH - 0.2, 5)


# ---------------------------------------------------------------- outro
OUT = {}


def outro(t):
    """Brand card on the charcoal void: search pill typing the handle, phone, FAL licence."""
    if not OUT:
        OUT["phone"] = text_img("0555282922", 96, WHITE, FONT_XB)
        OUT["fal"] = text_img("رخصة فال 1200049985", 52, (200, 200, 205), FONT_B)
        OUT["handle_f"] = font(FONT_XB, 74)
    u = t - SPEECH
    out = VOID.copy()
    handle = "@samatalsakan"
    n = int(clamp(u / 1.1) * len(handle) + 0.999) if u > 0.15 else 0
    k = ease_out(u / 0.35)
    bar = Image.new("RGBA", (900, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(bar)
    d.rounded_rectangle((20, 20, 880, 150), 65, fill=(245, 245, 247, 255))
    d.ellipse((60, 55, 120, 115), outline=(40, 40, 45, 255), width=8)            # magnifier
    d.line((112, 107, 138, 133), fill=(40, 40, 45, 255), width=9)
    d.text((170, 85), handle[:n] + ("|" if int(u * 3) % 2 == 0 and n < len(handle) else ""), font=OUT["handle_f"],
           fill=(20, 20, 22, 255), anchor="lm")
    d.rounded_rectangle((690, 45, 855, 125), 40, fill=RED + (255,))
    paste(out, bar, 540, 760, k, 0.9 + 0.1 * k)
    paste(out, OUT["phone"], 540, 960, clamp((u - 1.2) / 0.3), 0.9 + 0.1 * ease_out((u - 1.2) / 0.3))
    paste(out, OUT["fal"], 540, 1070, clamp((u - 1.6) / 0.3))
    if u > OUTRO - 0.4:
        out *= clamp((OUTRO - u) / 0.4)
    return out


# ---------------------------------------------------------------- frame
VIG = None
BAND = None
_rng = np.random.default_rng(1)


def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2)
    return np.clip(1.12 - r * 0.62, 0.35, 1.0)[..., None]


def comp_at(t, v, a):
    s0, s1, bgname, z, enter = seg_at(t)
    vz = reframe(v, z)
    az = reframe(a, z)[..., :1]
    room = grade_room(vz, az)
    bg = background(bgname, t, s0)
    out = room if bg is None else bg
    # blur-dissolve from the previous segment over 7 frames
    if t - s0 < 7 / FPS and s0 > 0:
        prev = seg_at(s0 - 0.001)
        pbg = background(prev[2], s0 - 0.001, prev[0])
        pv = grade_room(reframe(v, prev[3]), reframe(a, prev[3])[..., :1]) if pbg is None else pbg
        k = (t - s0) / (7 / FPS)
        out = pv * (1 - k) + out * k
    behind_graphics(out, t)
    # speaker
    if bgname == "room":
        spk_a = az
    else:
        spk_a = az.copy()
        if enter is not None:
            if t < enter:
                spk_a = None
            else:
                k = ease_out((t - enter) / 0.3)
                shift = int(140 * (1 - k))
                if shift:
                    spk_a = np.zeros_like(az)
                    spk_a[shift:] = az[:-shift] * k
                    vz = np.vstack([np.zeros((shift, W, 3), np.float32), vz[:-shift]])
    if spk_a is not None:
        # soft dark shadow under the cutout separates it from busy inserts
        if bgname != "room":
            small = Image.fromarray((spk_a[..., 0] * 255).astype(np.uint8)).resize((W // 4, H // 4))
            gl = np.asarray(small.filter(ImageFilter.GaussianBlur(8)).resize((W, H)), np.float32)[..., None] / 255
            out = out * (1 - gl * 0.45)
        out = out * (1 - spk_a) + grade_speaker(vz) * spk_a
    front_graphics(out, t)
    out = out * BAND
    captions(out, t)
    return out


def frame(n, v, a):
    t = n / FPS
    if t >= SPEECH:
        out = outro(t)
    else:
        out = comp_at(t, v, a)
        # punch-in on segment changes in the room (hard cut feel) is the framing itself; add a short flash on the 300 hit
        if 7.9 <= t < 8.05:
            out = out + 0.18 * (1 - (t - 7.9) / 0.15)
    out = out * VIG
    out = out + _rng.standard_normal((H // 2, W // 2, 1)).astype(np.float32).repeat(2, 0).repeat(2, 1) * 0.018
    if t < 0.2:
        out = out * (t / 0.2)
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)


def reader(path, fmt, ch):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", fmt, "-"], stdout=subprocess.PIPE)
    size = W * H * ch
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            return
        yield np.frombuffer(b, np.uint8).reshape(H, W, ch)


def main():
    global VIG, VOID
    VIG = vignette()
    global BAND
    yb = np.arange(H, dtype=np.float32)
    BAND = (1 - 0.5 * np.clip((yb - 1150) / 180, 0, 1) * np.clip((1760 - yb) / 240, 0, 1))[:, None, None]
    VOID = void().astype(np.float32)
    build_graphics()
    for s in TL:
        if s[2].startswith("ins") and s[2] not in INS:
            p = R + f"ai/{s[2]}.mp4"
            INS[s[2]] = Insert(p, s[0], s[1]) if os.path.exists(p) else None
    for k, v in list(INS.items()):
        if v is None:
            print("missing insert", k, "(placeholder)")
            INS[k] = type("P", (), {"frame": lambda self, t: VOID})()
    stills = None
    if "--stills" in sys.argv:
        stills = {round(float(x) * FPS): float(x) for x in sys.argv[sys.argv.index("--stills") + 1].split(",")}
    else:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                                "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
                                R + "src/video_noaudio.mp4"], stdin=subprocess.PIPE)
    vr, ar = reader(R + "src/master.mp4", "rgb24", 3), reader(R + "src/alpha.mkv", "gray", 1)
    lastv = lasta = None
    for n in range(N):
        if n / FPS < SPEECH:
            try:
                v, a = next(vr), next(ar)
                if stills is not None and n not in stills:
                    lastv, lasta = v, None
                    continue
                a = np.asarray(Image.fromarray(a[..., 0]).filter(ImageFilter.MinFilter(5)))
                a = np.clip((a.astype(np.float32) / 255 - 0.1) / 0.85, 0, 1)
                a = (a * 255).astype(np.uint8)[..., None].repeat(3, 2)
                lastv, lasta = v, a
            except StopIteration:
                v, a = lastv, lasta
        else:
            v, a = lastv, lasta
        if stills is not None:
            if n in stills:
                Image.fromarray(frame(n, v, a)).save(R + f"reel2-still-{stills[n]:05.2f}.png")
            if n > max(stills):
                break
            continue
        enc.stdin.write(frame(n, v, a).tobytes())
        if n % 90 == 0:
            print("frame", n, "of", N, flush=True)
    if stills is None:
        enc.stdin.close()
        enc.wait()
    print("done")


if __name__ == "__main__":
    main()
