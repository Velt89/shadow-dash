"""Dead Stop audio proof: pre-rendered seamless loop + SFX variants, measured.
Standard: bar-line RMS >= 0.88x median, loop seam clean, peak <= -1 dBFS.
"""
import json, math, wave
import numpy as np

SR = 44100
BPM = 130
BEAT = 60.0 / BPM
BAR = BEAT * 4
BARS = 8
LOOP_LEN = BAR * BARS
rng = np.random.default_rng(7)

def tone(freq, dur, kind="sine", attack=0.005, decay=None):
    t = np.arange(int(SR * dur)) / SR
    if kind == "sine":
        y = np.sin(2 * np.pi * freq * t)
    elif kind == "tri":
        y = 2 * np.abs(2 * (freq * t - np.floor(freq * t + 0.5))) - 1
    elif kind == "saw":
        y = 2 * (freq * t - np.floor(freq * t + 0.5))
    env = np.ones_like(t)
    a = int(SR * attack)
    env[:a] = np.linspace(0, 1, a)
    d = decay if decay is not None else dur
    env *= np.exp(-t / max(d, 1e-4))
    return y * env

def noise(dur, decay=0.05):
    t = np.arange(int(SR * dur)) / SR
    return rng.standard_normal(len(t)) * np.exp(-t / decay)

def add(buf, sig, at):
    i = int(SR * at)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i]

# ---- music loop: minor pulse, hold-through pads (no bar-line dips) ----
N = int(SR * LOOP_LEN)
music = np.zeros(N)
root = 82.41  # E2 (user video track key family)
scale = [0, 2, 4, 7, 9, 12]  # major pentatonic (happy)

def qf(f):
    """Quantize freq to integer cycles over the loop -> seamless wrap."""
    return round(f * LOOP_LEN) / LOOP_LEN

def add_wrap(buf, sig, at):
    i = int(SR * at) % len(buf)
    j = i + len(sig)
    if j <= len(buf):
        buf[i:j] += sig
    else:
        buf[i:] += sig[: len(buf) - i]
        buf[: j - len(buf)] += sig[len(buf) - i:]

# pad: continuous chord tones, cycle-quantized, 2-bar swell (periodic over 8 bars)
t = np.arange(N) / SR
for semi, gain in [(0, 0.16), (4, 0.11), (7, 0.12), (12, 0.06), (16, 0.05)]:
    f = qf(root * 2 ** (semi / 12))
    swell = 0.92 + 0.08 * np.sin(2 * np.pi * t / (BAR * 2) + semi)
    music += gain * np.sin(2 * np.pi * f * t) * swell
# constant engine floor: unswelled root+fifth so no bar line can dip
music += 0.10 * np.sin(2 * np.pi * qf(root) * t) + 0.06 * np.sin(2 * np.pi * qf(root * 1.5) * t)
# tonal fill instead of broadband noise: detuned pairs break phase nulls without hiss/wind
for mult, gain in [(2.002, 0.045), (3.001, 0.03), (4.003, 0.02)]:
    music += gain * np.sin(2 * np.pi * qf(root * mult) * t + mult)
# bass pulse on every beat, wrapped tails overlap bar lines
bass_notes = [0, 0, 7, 7, 9, 9, 5, 5]  # I-V-vi-IV happy progression
for bar in range(BARS):
    for beat in range(4):
        at = bar * BAR + beat * BEAT
        semi = bass_notes[bar] if beat in (0, 2) else bass_notes[bar] + 12
        f = root * 2 ** (semi / 12)
        add_wrap(music, 0.30 * tone(f, BEAT * 1.2, "tri", decay=BEAT * 0.5), at)
# downbeat anchor: phase-aligned sine swell (matches pad root phase at the bar line -> adds, never cancels; zero noise)
def anchor_sig(bar):
    dur = BEAT * 1.6
    t = np.arange(int(SR * dur)) / SR
    f = qf(root)
    phase_at_line = 2 * np.pi * f * (bar * BAR)
    phase_start = phase_at_line - 2 * np.pi * f * (BEAT * 0.8)
    env = np.sin(np.pi * t / dur) ** 2
    return 0.38 * np.sin(2 * np.pi * f * t + phase_start) * env
for bar in range(BARS):
    add_wrap(music, anchor_sig(bar), bar * BAR - BEAT * 0.8)
# hat ticks on offbeats: pure sine ticks (electronic, zero hiss)
def hat():
    y = 0.06 * tone(5200, 0.05, "sine", decay=0.01)
    add(y, 0.02 * tone(7800, 0.03, "sine", decay=0.006), 0)
    return y
for bar in range(BARS):
    for beat in range(4):
        add_wrap(music, hat(), bar * BAR + beat * BEAT + BEAT / 2)
# arp sparkle, wrapped
for bar in range(BARS):
    for step in range(8):
        if rng.random() < 0.55:
            semi = scale[rng.integers(len(scale))] + 24
            f = root * 2 ** (semi / 12)
            add_wrap(music, (0.08 + 0.05 * rng.random()) * tone(f, 0.18, "sine", decay=0.08),
                     bar * BAR + step * BEAT / 2)

# ---- electronic character layer (all tonal, zero noise) ----
def additive(f, dur, harmonics, attack=0.005, decay=None):
    t = np.arange(int(SR * dur)) / SR
    y = np.zeros_like(t)
    for h, g in harmonics:
        y += g * np.sin(2 * np.pi * f * h * t)
    env = np.ones_like(t)
    a = int(SR * attack)
    env[:a] = np.linspace(0, 1, a)
    env *= np.exp(-t / max(decay if decay is not None else dur, 1e-4))
    return y * env

# kick: sine pitch-drop four-on-the-floor (upbeat drive)
for bar in range(BARS):
    for beat in (0, 1, 2, 3):
        t = np.arange(int(SR * 0.25)) / SR
        f = 55 + 110 * np.exp(-t * 30)
        ph = np.cumsum(f) / SR
        add_wrap(music, 0.42 * np.sin(2 * np.pi * ph) * np.exp(-t / 0.09), bar * BAR + beat * BEAT)
# synth bass: additive saw (harmonic rolloff = warm, no buzz) on 8ths
for bar in range(BARS):
    for step in range(8):
        semi = bass_notes[bar] + (12 if step in (3, 6) else 0)
        f = root * 2 ** (semi / 12)
        add_wrap(music, 0.13 * additive(f, BEAT * 0.5, [(1, 1.0), (2, 0.5), (3, 0.28), (4, 0.16), (5, 0.09)], decay=BEAT * 0.3),
                 bar * BAR + step * BEAT / 2)
# lead riff: square-ish additive melody, 2-bar phrase x4 (the memorable hook)
riff = [31, 28, 24, 28, 26, 28, 31, 33, 36, 33, 31, 28, 31, 26, 28, 24]  # original hook (not the CapCut melody)
for bar in range(BARS):
    for step in range(8):
        semi = riff[(bar % 2) * 8 + step]
        if semi is None:
            continue
        f = root * 2 ** (semi / 12)
        sig = 0.11 * additive(f, BEAT * 0.55, [(1, 1.0), (3, 0.33), (5, 0.12)], decay=BEAT * 0.35)
        at = bar * BAR + step * BEAT / 2
        add_wrap(music, sig, at)
        add_wrap(music, sig * 0.35, at + BEAT * 0.75)  # dotted echo
# arp echo: quiet repeat of sparkle steps at +3/16
for bar in range(BARS):
    for step in range(8):
        if rng.random() < 0.4:
            semi = scale[rng.integers(len(scale))] + 24
            f = root * 2 ** (semi / 12)
            add_wrap(music, 0.04 * tone(f, 0.14, "sine", decay=0.06), bar * BAR + step * BEAT / 2 + BEAT * 0.75)

# ---- happy fullness layer: marimba chord stabs + whistle harmony (fills the emptiness) ----
chords = {0: [0, 4, 7], 7: [7, 11, 14], 9: [9, 12, 16], 5: [5, 9, 12]}
for bar in range(BARS):
    chord = chords[bass_notes[bar]]
    for step in (1, 3, 5, 7):  # offbeat 8ths
        for semi in chord:
            f = root * 2 ** ((semi + 24) / 12)
            t = np.arange(int(SR * 0.22)) / SR
            sig = 0.055 * (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 4 * t)) * np.exp(-t / 0.07)
            add_wrap(music, sig, bar * BAR + step * BEAT / 2)
# whistle harmony a third above the riff
for bar in range(BARS):
    for step in range(8):
        semi = riff[(bar % 2) * 8 + step]
        if semi is None:
            continue
        f = root * 2 ** ((semi + 4) / 12)
        add_wrap(music, 0.045 * tone(f, BEAT * 0.5, "sine", decay=BEAT * 0.3), bar * BAR + step * BEAT / 2)
# bouncy octave bass hops on 16ths (adds groove fullness)
for bar in range(BARS):
    for step in range(16):
        if step % 4 == 2:
            f = root * 2 ** ((bass_notes[bar] + 12) / 12)
            add_wrap(music, 0.07 * tone(f, 0.09, "tri", decay=0.04), bar * BAR + step * BEAT / 4)

# ---- v8 fullness: strings, counter-melody, chants, tambourine, octave riff ----
def string_tone(f, dur):
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, t / 0.08) * np.exp(-t / (dur * 0.9))
    sig = np.zeros_like(t)
    for h, g in [(1, 1.0), (2, 0.5), (3, 0.28), (4, 0.16), (5, 0.09), (6, 0.05)]:
        sig += g * np.sin(2 * np.pi * f * h * t + h * 0.7)
    return 0.028 * sig * env
for bar in range(BARS):
    for semi in chords[bass_notes[bar]]:
        f = root * 2 ** ((semi + 12) / 12)
        add_wrap(music, string_tone(f, BAR * 1.05), bar * BAR)
# counter-melody answering the riff (call-response, steps 2 and 6)
counter = [24, 26, 28, 26, 31, 28, 26, 24]
for bar in range(BARS):
    for i, step in enumerate((2, 6)):
        f = root * 2 ** (counter[(bar * 2 + i) % 8] / 12)
        add_wrap(music, 0.05 * tone(f, BEAT * 0.45, "sine", decay=BEAT * 0.25), bar * BAR + step * BEAT / 2)
# octave-up riff sparkle
for bar in range(BARS):
    for step in range(8):
        semi = riff[(bar % 2) * 8 + step]
        if semi is None:
            continue
        f = root * 2 ** ((semi + 12) / 12)
        add_wrap(music, 0.022 * tone(f, BEAT * 0.4, "sine", decay=BEAT * 0.2), bar * BAR + step * BEAT / 2)
# "hey" chants: formant vowel bursts on beats 2 and 4, bars 4-7 (happy pop lift)
def chant(f0=220):
    t = np.arange(int(SR * 0.16)) / SR
    env = np.minimum(1, t / 0.02) * np.exp(-t / 0.09)
    sig = np.zeros_like(t)
    for formant, g in [(730, 1.0), (1090, 0.6), (2440, 0.3)]:
        sig += g * np.sin(2 * np.pi * formant * t) * (0.5 + 0.5 * np.sin(2 * np.pi * f0 * t))
    return 0.05 * sig * env
for bar in range(4, BARS):
    for beat in (1, 3):
        add_wrap(music, chant(), bar * BAR + beat * BEAT)
# tambourine: short high tonal ticks on 16ths
for bar in range(BARS):
    for step in range(16):
        f = 4300 if step % 2 else 3600
        t = np.arange(int(SR * 0.03)) / SR
        add_wrap(music, 0.006 * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.008), bar * BAR + step * BEAT / 4)
# rising arp run in bar 8 (loop lift)
for step in range(8):
    semi = [24, 26, 28, 31, 33, 36, 38, 40][step]
    f = root * 2 ** (semi / 12)
    add_wrap(music, 0.04 * tone(f, BEAT * 0.5, "sine", decay=BEAT * 0.3), 7 * BAR + step * BEAT / 2)

# ---- v10 realism: Karplus-Strong plucked melody + short hat ticks + bright sparkle ----
def ks_pluck(f, dur=0.5, bright=0.5):
    n = int(SR * dur); period = max(2, int(SR / f))
    buf = rng.standard_normal(period)
    out = np.zeros(n); idx = 0
    for i in range(n):
        out[i] = buf[idx]
        nxt = buf[(idx + 1) % period]
        buf[idx] = bright * 0.5 * (buf[idx] + nxt) + (1 - bright) * 0.5 * (buf[idx] + nxt)
        buf[idx] *= 0.996
        idx = (idx + 1) % period
    return out * np.exp(-np.arange(n) / (SR * 0.35))
for bar in range(BARS):
    for step in range(8):
        semi = riff[(bar % 2) * 8 + step]
        if semi is None:
            continue
        f = root * 2 ** (semi / 12)
        add_wrap(music, 0.13 * ks_pluck(f), bar * BAR + step * BEAT / 2)
# short hat ticks (30ms bursts, percussive not a wind bed) on 8ths, accent offbeats
for bar in range(BARS):
    for step in range(8):
        n = int(SR * 0.03); t = np.arange(n) / SR
        burst = rng.standard_normal(n) * np.exp(-t / 0.006)
        # gentle smoothing keeps hats in the 3-6k presence zone, not ultrasonic fizz
        burst = np.convolve(burst, np.ones(6) / 6, mode="same")
        g = 0.018 if step % 2 else 0.01
        add_wrap(music, g * burst, bar * BAR + step * BEAT / 2)
# bright sparkle arp an octave up, 16ths at low gain
for bar in range(BARS):
    for step in range(16):
        if rng.random() < 0.55:
            semi = scale[rng.integers(len(scale))] + 24
            f = root * 2 ** (semi / 12)
            add_wrap(music, 0.018 * tone(f, 0.12, "sine", decay=0.05), bar * BAR + step * BEAT / 4)

# ---- reference-match layer: claps, kick click, pump, saturation, brighter arp ----
# claps on beats 2 & 4: three tight 25ms bursts (percussive, not wind)
def clap():
    y = np.zeros(int(SR * 0.18))
    for off in (0.0, 0.012, 0.024):
        n = rng.standard_normal(int(SR * 0.03))
        n = np.diff(n, prepend=0)  # brighten
        t = np.arange(len(n)) / SR
        add(y, 0.24 * n * np.exp(-t / 0.01) / (np.max(np.abs(n)) + 1e-9), off)
    return y
for bar in range(BARS):
    for beat in (1, 3):
        add_wrap(music, clap(), bar * BAR + beat * BEAT)
# kick click transient
for bar in range(BARS):
    for beat in (0, 2):
        add_wrap(music, 0.10 * tone(3200, 0.02, "sine", decay=0.004), bar * BAR + beat * BEAT)
# brighter arp: octave sparkle layer on every bar
for bar in range(BARS):
    for step in range(8):
        if rng.random() < 0.55:
            semi = scale[rng.integers(len(scale))] + 36
            f = root * 2 ** (semi / 12)
            add_wrap(music, 0.075 * tone(f, 0.12, "sine", decay=0.05), bar * BAR + step * BEAT / 2)
# 16th shaker ticks (tonal, bright drive like the reference)
for bar in range(BARS):
    for step in range(16):
        g = 0.035 if step % 2 == 0 else 0.02
        add_wrap(music, g * tone(7200, 0.03, "sine", decay=0.006), bar * BAR + step * BEAT / 4)
# sidechain-style pump: duck the whole music briefly after each beat 0/2 kick
t_all = np.arange(len(music)) / SR
pump = np.ones(len(music))
for bar in range(BARS):
    for beat in (0, 2):
        t0 = bar * BAR + beat * BEAT
        idx = (t_all >= t0) & (t_all < t0 + BEAT * 0.9)
        pump[idx] *= 1 - 0.22 * np.exp(-(t_all[idx] - t0) / (BEAT * 0.25))
music *= pump
# mild saturation for punch
music = np.tanh(music * 1.5) / np.tanh(1.5) * 0.92
# warmth: one-pole lowpass blend toward the reference's warm production (centroid ~2982Hz)
_lp = np.zeros_like(music); _a = 0.22; _y = 0.0
for _i in range(len(music)):
    _y += _a * (music[_i] - _y); _lp[_i] = _y
music = 0.62 * music + 0.58 * _lp

# ---- SFX variants (>=3 each, pitch jitter) ----
def ping_solid(v):
    f = 880 * (1 + 0.03 * (v - 1))
    y = 0.5 * tone(f, 0.16, "sine", decay=0.05)
    add(y, 0.25 * tone(f * 2, 0.12, "sine", decay=0.04), 0)
    return y

def ping_feint(v):
    f = 660 * (1 + 0.03 * (v - 1))
    return 0.35 * tone(f, 0.14, "tri", decay=0.05)

def brake(v):
    # tire chirp + thump: short pitch bend (not a long robot sweep) + low stop thud
    t = np.arange(int(SR * 0.22)) / SR
    f = (720 + 40 * v) * np.exp(-t * 14) + 240
    ph = np.cumsum(f) / SR
    y = 0.30 * np.sin(2 * np.pi * ph) * np.exp(-t / 0.055)
    add(y, 0.34 * tone(90, 0.16, "sine", decay=0.05), 0.02)  # stop thud
    add(y, 0.12 * tone(1800, 0.03, "sine", decay=0.008), 0)  # paw-grip click
    return y

def perfect(v):
    base = 523.25 * (1 + 0.02 * (v - 1))
    y = np.zeros(int(SR * 0.5))
    for i, semi in enumerate([0, 4, 7, 12]):
        add(y, 0.32 * tone(base * 2 ** (semi / 12), 0.3, "sine", decay=0.12), i * 0.045)
    return y

def flash(v):
    # camera-flash pop + sparkle: short bright cluster, no rising robot sweep
    y = np.zeros(int(SR * 0.4))
    base = 1900 + 90 * v
    add(y, 0.30 * tone(base, 0.10, "sine", decay=0.03), 0)
    add(y, 0.22 * tone(base * 1.5, 0.12, "sine", decay=0.04), 0.015)
    add(y, 0.16 * tone(base * 2.0, 0.16, "sine", decay=0.06), 0.03)
    add(y, 0.20 * tone(120, 0.12, "sine", decay=0.04), 0)  # pop body
    return y

sfx = {"ping_solid": ping_solid, "ping_feint": ping_feint, "brake": brake,
       "perfect_stop": perfect, "flash": flash}

# ---- assemble proof: 2 loops with SFX demo over second loop ----
total = np.concatenate([music, music.copy()])
demo = [(LOOP_LEN + 0.5, "ping_solid", 0), (LOOP_LEN + 1.6, "brake", 1),
        (LOOP_LEN + 2.0, "perfect_stop", 0), (LOOP_LEN + 3.4, "ping_feint", 2),
        (LOOP_LEN + 4.6, "ping_solid", 2), (LOOP_LEN + 5.6, "brake", 0),
        (LOOP_LEN + 6.0, "perfect_stop", 2), (LOOP_LEN + 7.2, "flash", 1),
        (LOOP_LEN + 8.6, "ping_solid", 1), (LOOP_LEN + 9.6, "brake", 2),
        (LOOP_LEN + 10.0, "perfect_stop", 1)]
for at, name, v in demo:
    add(total, sfx[name](v), at)

peak = np.max(np.abs(total))
target = 10 ** (-1.5 / 20)
total *= target / peak

# ---- measure music loop bar lines + seam ----
def rms(x):
    return float(np.sqrt(np.mean(x ** 2)))

win = int(SR * 0.05)
bar_rms = []
for bar in range(BARS):
    c = int(SR * bar * BAR)
    seg = music[max(0, c - win): c + win]
    bar_rms.append(rms(seg))
med = float(np.median(bar_rms))
ratios = [r / med for r in bar_rms]
seam = abs(float(music[-1] - music[0]))
typical = float(np.median(np.abs(np.diff(music))))
report = {
    "bpm": BPM, "bars": BARS,
    "bar_line_ratios": [round(r, 3) for r in ratios],
    "min_bar_ratio": round(min(ratios), 3), "gate": 0.88,
    "bar_gate_pass": bool(min(ratios) >= 0.88),
    "seam_delta": round(seam, 5), "typical_step": round(typical, 5),
    "peak_dbfs": round(20 * math.log10(float(np.max(np.abs(total)))), 2),
    "sfx_variants": {k: 3 for k in sfx},
}
print(json.dumps(report, indent=2))

pcm = (total * 32767).astype(np.int16)
with wave.open("audio-proof.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
with open("audio-proof-report.json", "w") as f:
    json.dump(report, f, indent=2)
