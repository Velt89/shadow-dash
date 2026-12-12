#!/usr/bin/env python3
"""Dead Stop music v11: real sampled instruments (gleitz midi-js-soundfonts, FluidR3 GM, MIT).
Original composition: 130 BPM, E major, I-V-vi-IV. Piano hook, e-piano stabs,
string ensemble pads, electric bass, synth drums (kick/clap/hat), hey chants.
Gate: bar-line RMS >= 0.88x median, peak -1.5 dBFS."""
import subprocess, wave, json, math, os
import numpy as np

SR = 44100
BPM = 130
BEAT = 60.0 / BPM
BAR = BEAT * 4
BARS = 8
LOOP = BAR * BARS
N = int(SR * LOOP)
rng = np.random.default_rng(11)
ROOT_MIDI = 40  # E2
names = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

def note_name(midi):
    return names[midi % 12] + str(midi // 12 - 1)

_cache = {}
def sample(inst, midi):
    key = (inst, midi)
    if key in _cache:
        return _cache[key]
    p = f"samples/{inst}/{note_name(midi)}.mp3"
    if not os.path.exists(p):
        _cache[key] = None
        return None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(float)
    # trim leading silence
    idx = np.argmax(np.abs(x) > 0.01)
    x = x[idx:]
    _cache[key] = x
    return x

music = np.zeros(N)
def add_wrap(sig, at, gain=1.0, dur=None):
    if sig is None:
        return
    s = sig * gain
    if dur:
        m = int(SR * dur)
        if len(s) > m:
            fade = int(SR * 0.03)
            s = s[:m].copy()
            s[-fade:] *= np.linspace(1, 0, fade)
    i = int(SR * at) % N
    j = i + len(s)
    if j <= N:
        music[i:j] += s
    else:
        music[i:] += s[:N - i]
        music[:j - N] += s[N - i:]

bass_notes = [0, 0, 7, 7, 9, 9, 5, 5]           # E B C#m A (I-V-vi-IV)
chords = {0: [0, 4, 7], 7: [7, 11, 14], 9: [9, 12, 16], 5: [5, 9, 12]}
riff = [31, 28, 24, 28, 26, 28, 31, 33, 36, 33, 31, 28, 31, 26, 28, 24]
counter = [24, 26, 28, 26, 31, 28, 26, 24]

# string ensemble pads: chord tones each bar, soft attack via gain envelope in sample tail overlap
for bar in range(BARS):
    for semi in chords[bass_notes[bar]]:
        add_wrap(sample("string_ensemble_1", ROOT_MIDI + 12 + semi), bar * BAR, gain=0.16, dur=BAR * 1.1)
# electric bass: root on beats, octave hops
for bar in range(BARS):
    for beat in range(4):
        semi = bass_notes[bar] + (12 if beat in (1, 3) else 0)
        add_wrap(sample("electric_bass_finger", ROOT_MIDI + semi), bar * BAR + beat * BEAT, gain=0.5, dur=BEAT * 0.95)
    for step in range(16):
        if step % 4 == 2:
            add_wrap(sample("electric_bass_finger", ROOT_MIDI + bass_notes[bar] + 12),
                     bar * BAR + step * BEAT / 4, gain=0.22, dur=BEAT / 4)
# piano hook (the melody) + counter-melody
for bar in range(BARS):
    for step in range(8):
        semi = riff[(bar % 2) * 8 + step]
        add_wrap(sample("acoustic_grand_piano", ROOT_MIDI + semi), bar * BAR + step * BEAT / 2, gain=0.55, dur=BEAT * 0.9)
    for i, step in enumerate((2, 6)):
        add_wrap(sample("acoustic_grand_piano", ROOT_MIDI + counter[(bar * 2 + i) % 8]),
                 bar * BAR + step * BEAT / 2, gain=0.3, dur=BEAT * 0.7)
# e-piano chord stabs on offbeats
for bar in range(BARS):
    for step in (1, 3, 5, 7):
        for semi in chords[bass_notes[bar]]:
            add_wrap(sample("electric_piano_1", ROOT_MIDI + 24 + semi), bar * BAR + step * BEAT / 2, gain=0.14, dur=BEAT * 0.45)
# drums: synth kick four-floor, claps 2&4, hat ticks
def tone(f, dur, decay):
    t = np.arange(int(SR * dur)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t / decay)
for bar in range(BARS):
    for beat in range(4):
        t = np.arange(int(SR * 0.25)) / SR
        f = 120 * np.exp(-t / 0.03) + 45
        kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)
        add_wrap(kick, bar * BAR + beat * BEAT, gain=0.65)
    for beat in (1, 3):
        n = int(SR * 0.12); t = np.arange(n) / SR
        clap = np.convolve(rng.standard_normal(n), np.ones(8) / 8, mode="same") * np.exp(-t / 0.035)
        add_wrap(clap, bar * BAR + beat * BEAT, gain=0.35)
    for step in range(8):
        n = int(SR * 0.03); t = np.arange(n) / SR
        burst = np.convolve(rng.standard_normal(n), np.ones(6) / 6, mode="same") * np.exp(-t / 0.006)
        add_wrap(burst, bar * BAR + step * BEAT / 2, gain=0.05 if step % 2 else 0.028)
# hey chants bars 4-7
def chant(f0=220):
    t = np.arange(int(SR * 0.16)) / SR
    env = np.minimum(1, t / 0.02) * np.exp(-t / 0.09)
    sig = np.zeros_like(t)
    for formant, g in [(730, 1.0), (1090, 0.6), (2440, 0.3)]:
        sig += g * np.sin(2 * np.pi * formant * t) * (0.5 + 0.5 * np.sin(2 * np.pi * f0 * t))
    return sig * env
for bar in range(4, BARS):
    for beat in (1, 3):
        add_wrap(chant(), bar * BAR + beat * BEAT, gain=0.16)
# bar-8 rising piano run
for step, semi in enumerate([24, 26, 28, 31, 33, 36, 38, 40]):
    add_wrap(sample("acoustic_grand_piano", ROOT_MIDI + semi), 7 * BAR + step * BEAT / 2, gain=0.4, dur=BEAT * 0.6)

# gentle glue saturation + normalize
music = np.tanh(music * 1.3) / np.tanh(1.3)
music *= (10 ** (-1.5 / 20)) / np.abs(music).max()

# gate
ratios = []
for b in range(BARS):
    c = int(b * BAR * SR)
    win = music[max(0, c - int(SR * 0.05)):c + int(SR * 0.05)]
    ratios.append(float(np.sqrt(np.mean(win ** 2))))
med = float(np.median(ratios))
ratios = [round(r / med, 3) for r in ratios]
X = np.abs(np.fft.rfft(music * np.hanning(N))); f = np.fft.rfftfreq(N, 1 / SR)
report = {"bpm": BPM, "bar_line_ratios": ratios, "min_bar_ratio": min(ratios),
          "gate_pass": min(ratios) >= 0.88, "centroid_hz": round(float((f * X).sum() / X.sum()))}
print(json.dumps(report, indent=1))
out = (music * 32767).astype(np.int16)
w = wave.open("game-loop-v11.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(out.tobytes()); w.close()
