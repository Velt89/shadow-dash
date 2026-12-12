#!/usr/bin/env python3
"""Render Dead Stop game SFX (tonal only, no noise beds) + extract the 8-bar music loop.
Emits deadstop-audio.js with base64 WAV data URIs."""
import base64, json, math, os, wave
import numpy as np

SR = 22050
rng = np.random.default_rng(11)
ROOT = os.path.expanduser("~/workspace/cloud9-event-mini-game")

def tone(freq, dur, kind="sine", attack=0.004, decay=None):
    t = np.arange(int(SR * dur)) / SR
    if kind == "sine":
        y = np.sin(2 * np.pi * freq * t)
    elif kind == "tri":
        y = 2 * np.abs(2 * (freq * t - np.floor(freq * t + 0.5))) - 1
    env = np.ones_like(t)
    a = int(SR * attack)
    env[:a] = np.linspace(0, 1, a)
    env *= np.exp(-t / max(decay if decay is not None else dur, 1e-4))
    return y * env

def add(buf, sig, at):
    i = int(SR * at)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i]

def ping(v):
    f = 880 * (1 + 0.03 * (v - 1))
    y = 0.5 * tone(f, 0.16, "sine", decay=0.05)
    add(y, 0.25 * tone(f * 2, 0.12, "sine", decay=0.04), 0)
    return y

def brake(v):
    # short tire chirp + stop thud + paw click (never a long sweep)
    t = np.arange(int(SR * 0.22)) / SR
    f = (720 + 40 * v) * np.exp(-t * 14) + 240
    ph = np.cumsum(f) / SR
    y = 0.30 * np.sin(2 * np.pi * ph) * np.exp(-t / 0.055)
    add(y, 0.34 * tone(90, 0.16, "sine", decay=0.05), 0.02)
    add(y, 0.12 * tone(1800, 0.03, "sine", decay=0.008), 0)
    return y

def perfect(v):
    base = 523.25 * (1 + 0.02 * (v - 1))
    y = np.zeros(int(SR * 0.5))
    for i, semi in enumerate([0, 4, 7, 12]):
        add(y, 0.32 * tone(base * 2 ** (semi / 12), 0.3, "sine", decay=0.12), i * 0.045)
    return y

def good(v):
    base = 440 * (1 + 0.02 * (v - 1))
    y = np.zeros(int(SR * 0.3))
    for i, semi in enumerate([0, 7]):
        add(y, 0.3 * tone(base * 2 ** (semi / 12), 0.22, "sine", decay=0.09), i * 0.05)
    return y

def spray(v):
    # spray miss: dull tonal splat (pitch drop thock + low buzz tri, no noise)
    t = np.arange(int(SR * 0.25)) / SR
    f = 300 * np.exp(-t * 18) + 90
    ph = np.cumsum(f) / SR
    y = 0.34 * np.sin(2 * np.pi * ph) * np.exp(-t / 0.07)
    add(y, 0.14 * tone(140 + 10 * v, 0.18, "tri", decay=0.06), 0.01)
    return y

def crystal_hit(v):
    # glassy crack: bright partial cluster + deep thump
    y = np.zeros(int(SR * 0.45))
    base = 1560 * (1 + 0.04 * (v - 1))
    for i, mult in enumerate([1.0, 1.34, 1.98, 2.71]):
        add(y, 0.22 * tone(base * mult, 0.3, "sine", decay=0.08), i * 0.012)
    add(y, 0.4 * tone(70, 0.3, "sine", decay=0.09), 0)
    return y

def mapread(v):
    # crowd-gasp sting: rising two-note horn-ish (additive, warm)
    y = np.zeros(int(SR * 0.6))
    for i, semi in enumerate([0, 7, 12]):
        f = 392 * 2 ** (semi / 12) * (1 + 0.015 * (v - 1))
        t = np.arange(int(SR * 0.35)) / SR
        sig = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2 * t)
               + 0.15 * np.sin(2 * np.pi * f * 3 * t)) * np.exp(-t / 0.16)
        a = int(SR * 0.02); sig[:a] *= np.linspace(0, 1, a)
        add(y, 0.26 * sig, i * 0.07)
    return y

def dash(v):
    # dash whoosh substitute: quick rising tonal blip (no noise)
    t = np.arange(int(SR * 0.18)) / SR
    f = 240 + 500 * (t / 0.18) ** 1.5
    ph = np.cumsum(f) / SR
    return 0.2 * np.sin(2 * np.pi * ph) * np.sin(np.pi * t / 0.18) ** 2

def feintping(v):
    # hollow ping: lower, duller, two short blips (unconfirmed)
    f = 587 * (1 + 0.03 * (v - 1))
    y = np.zeros(int(SR * 0.3))
    add(y, 0.34 * tone(f, 0.1, "tri", decay=0.04), 0)
    add(y, 0.26 * tone(f * 0.89, 0.12, "tri", decay=0.05), 0.13)
    return y

def flash(v):
    # camera-flash pop + sparkle cluster (no rising sweep)
    y = np.zeros(int(SR * 0.4))
    base = 1900 + 90 * v
    add(y, 0.3 * tone(base, 0.1, "sine", decay=0.03), 0)
    add(y, 0.22 * tone(base * 1.5, 0.12, "sine", decay=0.04), 0.015)
    add(y, 0.16 * tone(base * 2.0, 0.16, "sine", decay=0.06), 0.03)
    add(y, 0.2 * tone(120, 0.12, "sine", decay=0.04), 0)
    return y

def fizzle(v):
    # feint fizzle: descending dull blip pair
    y = np.zeros(int(SR * 0.3))
    f = 440 * (1 + 0.03 * (v - 1))
    add(y, 0.26 * tone(f, 0.09, "tri", decay=0.04), 0)
    add(y, 0.2 * tone(f * 0.75, 0.12, "tri", decay=0.05), 0.1)
    return y

SFX = {"ping": ping, "brake": brake, "perfect": perfect, "good": good,
       "spray": spray, "crystal": crystal_hit, "mapread": mapread, "dash": dash,
       "feintping": feintping, "flash": flash, "fizzle": fizzle}

def wav_bytes(sig):
    peak = np.max(np.abs(sig)) + 1e-9
    sig = sig * (10 ** (-3 / 20)) / peak
    import io
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    return buf.getvalue()

audio = {}
for name, fn in SFX.items():
    audio[name] = ["data:audio/wav;base64," + base64.b64encode(wav_bytes(fn(v))).decode() for v in range(3)]
    print(name, "3 variants")

# music loop: first 8 bars of the approved proof render (136 BPM)
LOOP_LEN = 60.0 / 136 * 4 * 8
src = os.path.join(ROOT, "audio-proof", "audio-proof.wav")
with wave.open(src) as w:
    sr0 = w.getframerate()
    raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32767
loop = raw[: int(sr0 * LOOP_LEN)]
# resample 44100 -> 22050 by decimation (proof is mono, band-limited enough)
loop22 = loop[::2][: int(SR * LOOP_LEN)]
audio["music"] = "data:audio/wav;base64," + base64.b64encode(wav_bytes(loop22 * 0.9)).decode()
print(f"music loop {LOOP_LEN:.3f}s extracted")

js = "const DS_AUDIO = " + json.dumps(audio) + ";\n"
open(os.path.join(ROOT, "deadstop-audio.js"), "w").write(js)
print(f"deadstop-audio.js written, {len(js)//1024} KB")
