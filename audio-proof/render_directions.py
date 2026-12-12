"""Dead Stop music-direction proofs: 3 alternatives, same gates as render_proof.py."""
import json, math, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(11)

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

def add_wrap(buf, sig, at):
    i = int(SR * at) % len(buf)
    j = i + len(sig)
    if j <= len(buf):
        buf[i:j] += sig
    else:
        buf[i:] += sig[: len(buf) - i]
        buf[: j - len(buf)] += sig[len(buf) - i:]

def build(bpm, bars, root, layer_fn):
    beat = 60.0 / bpm
    bar = beat * 4
    loop = bar * bars
    n = int(SR * loop)
    m = np.zeros(n)
    def qf(f):
        return round(f * loop) / loop
    t = np.arange(n) / SR
    # engine floor + periodic air bed (gate insurance, same as proof)
    m += 0.08 * np.sin(2 * np.pi * qf(root) * t) + 0.05 * np.sin(2 * np.pi * qf(root * 1.5) * t)
    spec = np.zeros(n // 2 + 1, dtype=complex)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    band = (freqs > 300) & (freqs < 4000)
    spec[band] = np.exp(1j * rng.uniform(0, 2 * np.pi, band.sum())) / np.sqrt(freqs[band] / 300)
    air = np.fft.irfft(spec, n)
    m += air * (0.04 / np.max(np.abs(air)))
    # broadband bar-line anchors
    for b in range(bars):
        nn = rng.standard_normal(int(SR * beat * 1.6))
        nn = np.convolve(nn, np.ones(24) / 24, mode="same")
        tt = np.arange(len(nn)) / SR
        env = np.sin(np.pi * tt / (beat * 1.6)) ** 2
        add_wrap(m, 0.5 * nn * env / (np.max(np.abs(nn)) + 1e-9), b * bar - beat * 0.8)
    layer_fn(m, beat, bar, bars, root, qf)
    return m, beat, bar, loop

def measure(m, bar, bars):
    def rms(x):
        return float(np.sqrt(np.mean(x ** 2)))
    win = int(SR * 0.05)
    ratios = []
    vals = []
    for b in range(bars):
        c = int(SR * b * bar)
        vals.append(rms(m[max(0, c - win): c + win]))
    med = float(np.median(vals))
    ratios = [v / med for v in vals]
    seam = abs(float(m[-1] - m[0]))
    return {"min_bar_ratio": round(min(ratios), 3), "bar_gate_pass": bool(min(ratios) >= 0.88),
            "bar_line_ratios": [round(r, 3) for r in ratios], "seam_delta": round(seam, 5)}

def save(name, m):
    total = np.concatenate([m, m.copy()])
    peak = np.max(np.abs(total))
    total *= (10 ** (-1.5 / 20)) / peak
    pcm = (total * 32767).astype(np.int16)
    with wave.open(f"{name}.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())

# ---- B: lo-fi rooftop jazz, 84 BPM ----
def lofi(m, beat, bar, bars, root, qf):
    chords = [[0, 3, 7, 10], [-2, 2, 5, 9], [-4, 0, 3, 7], [-2, 2, 5, 9]]
    for b in range(bars):
        ch = chords[b % 4]
        for semi in ch:  # Rhodes-ish: sine + soft harmonic, long decay, wrapped
            f = root * 2 ** ((semi + 12) / 12)
            add_wrap(m, 0.10 * tone(f, bar * 1.1, "sine", attack=0.02, decay=bar * 0.7), b * bar)
            add_wrap(m, 0.04 * tone(f * 2.01, bar * 1.1, "sine", attack=0.02, decay=bar * 0.5), b * bar)
        # lazy kick on 1 and 3.5, brushed hats
        for at in (0, beat * 2.5):
            add_wrap(m, 0.35 * tone(55, 0.22, "sine", decay=0.07), b * bar + at)
        for s in range(8):
            add_wrap(m, 0.05 * noise(0.04, 0.012), b * bar + s * beat / 2 + 0.01 * rng.random())
        # walking-ish bass
        for bt, semi in enumerate([ch[0] - 12, ch[0] - 5, ch[1] - 12, ch[0] - 12]):
            add_wrap(m, 0.16 * tone(root * 2 ** (semi / 12), beat * 0.9, "tri", decay=beat * 0.5), b * bar + bt * beat)

# ---- C: cinematic strings pulse, 112 BPM ----
def cine(m, beat, bar, bars, root, qf):
    prog = [0, -4, 3, -2]
    for b in range(bars):
        base = prog[b % 4]
        # string ostinato: 8ths, saw softened by tri mix, accent pattern
        for s in range(8):
            semi = base + [0, 0, 7, 0, 3, 0, 7, 10][s]
            f = root * 2 ** ((semi + 12) / 12)
            g = 0.10 if s % 2 == 0 else 0.07
            add_wrap(m, g * tone(f, beat * 0.55, "tri", attack=0.01, decay=beat * 0.3), b * bar + s * beat / 2)
            add_wrap(m, g * 0.5 * tone(f * 1.003, beat * 0.55, "saw", attack=0.01, decay=beat * 0.3), b * bar + s * beat / 2)
        # horn-ish lead on bar starts (bars 0,2,4,6)
        if b % 2 == 0:
            f = root * 2 ** ((base + 19) / 12)
            add_wrap(m, 0.13 * tone(f, bar * 1.05, "tri", attack=0.08, decay=bar * 0.8), b * bar)
        # timpani-ish downbeats
        add_wrap(m, 0.30 * tone(root / 2, 0.4, "sine", decay=0.15), b * bar)
        add_wrap(m, 0.18 * tone(root / 2, 0.3, "sine", decay=0.1), b * bar + beat * 2)

# ---- D: phonk / esports energy, 140 BPM ----
def phonk(m, beat, bar, bars, root, qf):
    prog = [0, 0, 3, 5]
    for b in range(bars):
        base = prog[b % 4]
        # 808-ish bass: sine with pitch drop, beats 0, 1.5, 2, 3.5
        for at in (0, beat * 1.5, beat * 2, beat * 3.5):
            t = np.arange(int(SR * 0.4)) / SR
            f = root * 2 ** (base / 12) * np.exp(-t * 2.2) + root * 2 ** (base / 12) * 0.5
            ph = np.cumsum(f) / SR
            add_wrap(m, 0.34 * np.sin(2 * np.pi * ph) * np.exp(-t / 0.18), b * bar + at)
        # cowbell-ish lead riff
        riff = [12, 15, 12, 10, 12, 19, 15, 12]
        for s in range(8):
            f = root * 2 ** ((base + riff[s]) / 12) * 2
            add_wrap(m, 0.07 * tone(f, 0.16, "sine", decay=0.05), b * bar + s * beat / 2)
            add_wrap(m, 0.05 * tone(f * 1.51, 0.12, "sine", decay=0.04), b * bar + s * beat / 2)
        # hats 16ths with accents
        for s in range(16):
            g = 0.09 if s % 4 == 2 else 0.05
            add_wrap(m, g * noise(0.03, 0.008), b * bar + s * beat / 4)
        # snare-ish clap on 2 and 4
        for at in (beat, beat * 3):
            add_wrap(m, 0.16 * noise(0.12, 0.03), b * bar + at)

out = {}
for name, bpm, fn in [("music-b-lofi", 84, lofi), ("music-c-cinematic", 112, cine), ("music-d-phonk", 140, phonk)]:
    m, beat, bar, loop = build(bpm, 8, 110.0, fn)
    out[name] = {"bpm": bpm, **measure(m, bar, 8)}
    save(name, m)
    print(name, json.dumps(out[name]))
with open("music-directions-report.json", "w") as f:
    json.dump(out, f, indent=2)
