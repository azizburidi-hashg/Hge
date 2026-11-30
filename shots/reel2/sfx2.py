"""Sound effects only (no music, no tonal bed): whooshes on transitions, pops on cards, hits on big words,
key clicks for the outro handle. Writes shots/reel2/src/sfx.wav (48 kHz stereo)."""
import json
import wave

import numpy as np

SR = 48000
T = json.load(open("shots/reel2/src/timing.json"))
SPEECH = T["dur"]
DUR = SPEECH + 3.6
n = int(DUR * SR) + SR
rng = np.random.default_rng(5)
L, R = np.zeros(n), np.zeros(n)


def add(sig, t, gain, pan=0.0):
    i = int(t * SR)
    if i < 0 or i >= n:
        return
    j = min(n, i + len(sig))
    L[i:j] += sig[:j - i] * gain * (1 - max(0, pan))
    R[i:j] += sig[:j - i] * gain * (1 + min(0, pan))


def onepole(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    from itertools import accumulate
    y = np.fromiter(accumulate(x, lambda acc, v: (1 - a) * v + a * acc), float, len(x))
    return y


def whoosh(d=0.5):
    t = np.arange(int(d * SR)) / SR
    x = rng.standard_normal(len(t))
    k = t / d
    sig = onepole(x, 500) * (1 - k) + (x - onepole(x, 2200)) * k * 0.7
    env = np.sin(np.pi * k) ** 2 * k ** 1.3
    s = sig * env
    return s / (np.abs(s).max() + 1e-9)


def pop(f=820, d=0.09):
    t = np.arange(int(d * SR)) / SR
    s = np.sin(2 * np.pi * (f + 500 * np.exp(-t * 60)) * t) * np.exp(-t * 45)
    s += rng.standard_normal(len(t)) * np.exp(-t * 300) * 0.3
    return s / np.abs(s).max()


def hit(d=1.0):
    t = np.arange(int(d * SR)) / SR
    f = 45 + 55 * np.exp(-t * 20)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4)
    s += onepole(rng.standard_normal(len(t)) * np.exp(-t * 70), 2500) * 0.6
    return s / np.abs(s).max()


def click():
    t = np.arange(int(0.025 * SR)) / SR
    s = rng.standard_normal(len(t)) * np.exp(-t * 400)
    s = s - onepole(s, 1500)
    return s / np.abs(s).max()


for c in (10.03, 11.70, 20.20, 27.60, 36.28, 44.20, SPEECH):          # into inserts / maps / outro
    add(whoosh(0.55), c - 0.45, 0.30, -0.25)
    add(whoosh(0.55), c - 0.45, 0.30, 0.25)
for c in (13.70, 16.63, 23.73, 24.90, 32.73, 34.70, 42.77, 47.10, 48.20, 53.40):   # framing changes
    add(whoosh(0.35), c - 0.3, 0.12)
for c in (10.85, 21.30, 28.75, 37.40, 45.20):                        # speaker slides in over an insert
    add(whoosh(0.3), c - 0.05, 0.10)
for c, f in ((0.1, 760), (0.35, 900), (12.95, 820), (14.75, 900), (17.9, 820), (19.8, 900), (24.9, 700), (25.7, 820),
             (26.4, 900), (28.8, 760), (33.95, 980), (38.9, 820), (49.3, 760), (50.0, 840), (51.4, 920), (52.6, 1000),
             (53.45, 820), (SPEECH + 1.2, 820), (SPEECH + 1.6, 900)):
    add(pop(f), c, 0.22)
for c in (4.75, 7.9, 33.45, 46.15):                                  # big words land
    add(hit(), c, 0.42)
add(whoosh(1.0) * np.linspace(0.4, 1, int(1.0 * SR)), 6.3, 0.12)      # the bridge line draws
for k in range(13):                                                  # typing the handle
    add(click(), SPEECH + 0.15 + k * 1.1 / 13, 0.18, (k % 3 - 1) * 0.2)

mix = np.stack([L, R], 1)
mix /= max(1.0, np.abs(mix).max() / 0.9)
with wave.open("shots/reel2/src/sfx.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print("sfx ok", round(DUR, 2))
