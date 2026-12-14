"""Sintetiza efectos de sonido y cama musical (sin samples externos)."""
import numpy as np, wave

SR = 44100
rng = np.random.default_rng(7)


def env(n, a=0.005, d=None, curve=4.0):
    t = np.linspace(0, 1, n)
    att = max(1, int(a * SR))
    e = np.exp(-curve * t)
    e[:att] *= np.linspace(0, 1, att)
    return e


def lp(x, a):  # one-pole lowpass, a in (0,1)
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x):
        acc += a * (v - acc); y[i] = acc
    return y


def lp_fast(x, k):  # moving-average lowpass
    k = max(1, int(k))
    return np.convolve(x, np.ones(k) / k, mode="same")


def whoosh(dur=0.45, up=True):
    n = int(dur * SR); t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    # sweep: mix of smoothed noises
    lo = lp_fast(noise, 40); hi = noise - lp_fast(noise, 6)
    sweep = t if up else 1 - t
    x = lo * (1 - sweep) * 3 + hi * sweep * 0.6
    shape = np.sin(np.pi * t) ** 1.6
    return x * shape * 0.5


def impact(dur=0.9, f0=110, f1=38, gain=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 18)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 4.5)
    click = rng.standard_normal(n) * np.exp(-t * 90) * 0.6
    sub = np.sin(2 * np.pi * 45 * t) * np.exp(-t * 3) * 0.5
    x = np.tanh((body + click + sub) * 1.8) * 0.9
    return x * gain


def tick(f=2200, dur=0.05, gain=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 160) + rng.standard_normal(n) * np.exp(-t * 400) * 0.3) * gain


def pop(f=880, dur=0.14, gain=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    fr = f * (1 + 0.6 * np.exp(-t * 60))
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 30) * gain


def riser(dur=1.6, gain=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    f = 200 + 1400 * u ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    noise = (rng.standard_normal(n) - lp_fast(rng.standard_normal(n), 3)) * 0.25
    return (tone + noise) * u ** 2.2 * gain


def chime(gain=0.45, dur=2.2):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n)
    for f, a in [(1318.5, 1), (1975.5, .6), (2637, .4), (987.8, .5), (3951, .2)]:
        x += a * np.sin(2 * np.pi * f * t) * np.exp(-t * (2.2 + f / 2000))
    return x / 2.5 * gain


def swipe_cash(gain=0.5):  # "ka-ching" suave
    a = chime(gain * 0.7, 1.2)
    b = tick(4000, 0.06, gain * 0.6)
    out = np.zeros(len(a)); out[:len(b)] += b; out += a
    return out


def heartbeat(gain=0.6):
    def thump(f=55):
        n = int(0.22 * SR); t = np.arange(n) / SR
        return np.sin(2 * np.pi * f * t) * np.exp(-t * 18)
    n = int(0.6 * SR); x = np.zeros(n)
    a = thump(); x[:len(a)] += a
    b = thump(50) * 0.7; s = int(0.22 * SR); x[s:s + len(b)] += b
    return x * gain


def error_buzz(gain=0.35):
    n = int(0.22 * SR); t = np.arange(n) / SR
    x = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.5 + np.sin(2 * np.pi * 147 * t) * 0.5
    return lp_fast(x, 6) * np.exp(-t * 10) * gain


def glitch(dur=0.18, gain=0.4):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    blocks = np.repeat(rng.choice([0, 1], n // 400 + 1), 400)[:n]
    return x * blocks * np.exp(-np.arange(n) / SR * 12) * gain


def pad_bed(total, sections):
    """Cama musical: acordes suaves (pad) con bajo. sections=[(t0,t1,mood)]"""
    n = int(total * SR); out = np.zeros(n); t = np.arange(n) / SR
    chords = {  # frecuencias (Hz)
        'Am': [110, 220, 261.6, 329.6], 'F': [87.3, 174.6, 220, 261.6],
        'C': [130.8, 196, 261.6, 329.6], 'G': [98, 196, 246.9, 293.7],
        'Dm': [73.4, 146.8, 174.6, 220], 'E': [82.4, 164.8, 207.7, 246.9],
    }
    prog = ['Am', 'F', 'C', 'G']
    bar = 60 / 76 * 4  # 76 bpm
    i = 0; s = 0.0
    while s < total:
        ch = chords[prog[i % 4]]; e = min(total, s + bar)
        a, b = int(s * SR), int(e * SR); tt = t[a:b] - s
        seg = np.zeros(b - a)
        for k, f in enumerate(ch):
            for det in (-0.6, 0.6):
                seg += np.sin(2 * np.pi * (f + det) * tt + k) * (0.5 if k == 0 else 0.22)
        fade = np.minimum(1, np.minimum(tt / 0.6, (e - s - tt) / 0.6 + 0.05))
        out[a:b] += seg * np.clip(fade, 0, 1)
        s = e; i += 1
    # pulso suave (latido musical) en corcheas
    beat = 60 / 76 / 2
    for k in range(int(total / beat)):
        p = int(k * beat * SR); m = int(0.12 * SR)
        if p + m < n:
            tt = np.arange(m) / SR
            out[p:p + m] += np.sin(2 * np.pi * 880 * tt) * np.exp(-tt * 40) * (0.10 if k % 2 == 0 else 0.05)
    out = out / np.max(np.abs(out))
    # automatización de volumen por sección
    gain = np.zeros(n)
    for t0, t1, g in sections:
        gain[int(t0 * SR):int(t1 * SR)] = g
    gain = lp_fast(gain, int(0.4 * SR))
    return out * gain


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    st = (x * 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())


def build(events, total, sections, path):
    lib = {
        'whoosh': lambda: whoosh(0.45, True), 'whoosh_dn': lambda: whoosh(0.5, False),
        'impact': lambda: impact(), 'impact_soft': lambda: impact(0.8, 90, 40, 0.55),
        'tick': lambda: tick(), 'pop': lambda: pop(), 'pop_hi': lambda: pop(1320, 0.12, 0.45),
        'riser': lambda: riser(), 'chime': lambda: chime(), 'cash': lambda: swipe_cash(),
        'heart': lambda: heartbeat(), 'error': lambda: error_buzz(), 'glitch': lambda: glitch(),
    }
    n = int(total * SR); out = np.zeros(n)
    for t0, name, g in events:
        s = lib[name]() * g
        a = int(t0 * SR)
        if name == 'riser':  # termina en t0
            a = int(t0 * SR) - len(s)
        a = max(0, a); b = min(n, a + len(s))
        out[a:b] += s[:b - a]
    bed = pad_bed(total, sections)
    write_wav(path.replace('.wav', '_sfx.wav'), out * 0.55)
    write_wav(path.replace('.wav', '_bed.wav'), bed * 0.9)
