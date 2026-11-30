"""Synthesise the reel's sound design (no samples, no downloads): a low drone bed, whooshes into the 3D sections
and deep hits on the big text pops. Writes shots/reel/src/sfx.wav (48 kHz stereo)."""
import json
import wave

import numpy as np

SR = 48000
T = json.load(open("shots/reel/src/timing.json"))
DUR = T["dur"]
CUT = [s["cut"] for s in T["segs"] if "cut" in s]
n = int(DUR * SR) + SR
rng = np.random.default_rng(3)
L = np.zeros(n)
R = np.zeros(n)


def add(sig, t, gain, pan=0.0):
    i = int(t * SR)
    j = min(n, i + len(sig))
    if i < 0 or i >= n:
        return
    L[i:j] += sig[:j - i] * gain * (1 - max(0, pan))
    R[i:j] += sig[:j - i] * gain * (1 + min(0, pan))


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for k in range(len(x)):
        acc = (1 - a) * x[k] + a * acc
        y[k] = acc
    return y


def whoosh(d=0.6):
    t = np.arange(int(d * SR)) / SR
    noise = rng.standard_normal(len(t))
    # sweep: blend a dark and a bright filtered copy over time, swelling then cut
    dark, bright = lowpass(noise, 400), noise - lowpass(noise, 2500)
    k = t / d
    sig = dark * (1 - k) + bright * k * 0.6
    env = np.sin(np.pi * np.clip(k, 0, 1)) ** 2 * (k ** 1.5)
    return sig * env / (np.abs(sig * env).max() + 1e-9)


def hit(d=1.4):
    t = np.arange(int(d * SR)) / SR
    f = 42 + 50 * np.exp(-t * 18)                         # pitch drops: a sub "boom"
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    click = rng.standard_normal(len(t)) * np.exp(-t * 60) * 0.35
    s = sub + lowpass(click, 3000)
    return s / np.abs(s).max()


def riser(d=0.5):
    t = np.arange(int(d * SR)) / SR
    noise = rng.standard_normal(len(t))
    s = (noise - lowpass(noise, 1500)) * (t / d) ** 3
    return s / np.abs(s).max()


# drone bed: low fifths with a slow swell, quiet under the voice
t = np.arange(n) / SR
bed = (np.sin(2 * np.pi * 55 * t) * 0.5 + np.sin(2 * np.pi * 82.4 * t) * 0.3 + np.sin(2 * np.pi * 110.2 * t) * 0.15)
bed *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
fade = np.clip(t / 1.5, 0, 1) * np.clip((DUR - t) / 1.0, 0, 1)
L += bed * fade * 0.0  # no tonal bed: no music
R += bed * fade * 0.0

for c in (CUT[1], CUT[3], CUT[5]):                         # into the street, the summary, the finished building
    add(whoosh(), c - 0.55, 0.32, -0.3)
    add(whoosh(), c - 0.55, 0.32, 0.3)
for c in (CUT[2], CUT[4], CUT[6]):                         # softer whoosh on the other cuts
    add(whoosh(0.4), c - 0.38, 0.16)
for h in (1.55, 7.0, 22.75, 33.45):                        # big words land
    add(hit(), h, 0.55)
for h in (15.3, 18.5, 21.4):                               # the three cards
    add(hit(0.8), h, 0.32)
    add(riser(0.35), h - 0.35, 0.10)
add(riser(0.6), 0.85 - 0.6, 0.12)

mix = np.stack([L, R], 1)
mix = mix / max(1.0, np.abs(mix).max() / 0.9)
with wave.open("shots/reel/src/sfx.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print("sfx ok", round(DUR, 2), "s")
