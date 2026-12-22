"""Sound for stick-figure explainers: cartoon SFX and a playful underscore, all synthesised in code (copyright-free).

build_mix(vo_wav, out_wav, whips, cues, mood) writes the voice + music + SFX mix (44.1 kHz mono, not yet loudness-normalised).
"""
import numpy as np
import soundfile as sf
from scipy import signal

SR = 44100
rng = np.random.default_rng(3)


def T(n): return np.arange(n) / SR


def place(buf, x, at, g=1.0):
    i = int(at * SR); j = min(len(buf), i + len(x))
    if i < 0 or i >= len(buf): return
    buf[i:j] += x[:j - i] * g


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi / (SR / 2), .99)], 'band'); return signal.lfilter(b, a, x)


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), 'low'); return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), 'high'); return signal.lfilter(b, a, x)


# ---------------- SFX ----------------
def whoosh(dur=.35, up=True):
    n = int(dur * SR); x = rng.standard_normal(n); t = T(n)
    lo, hi = bp(x, 250, 1200), bp(x, 1500, 6000); k = np.linspace(0, 1, n) if up else np.linspace(1, 0, n)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return (lo * (1 - k) + hi * k) * e * 1.6


def thud(f0=70, dur=.35, g=1):
    n = int(dur * SR); t = T(n); f = f0 * (1 + 1.5 * np.exp(-t * 30))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 12)
    x += lp(rng.standard_normal(n), 900) * np.exp(-t * 40) * .6
    return x * g


def clang(f0=520, dur=1.0):
    n = int(dur * SR); t = T(n); x = np.zeros(n)
    for k, (r, a, d) in enumerate([(1, 1, 5), (2.76, .6, 7), (5.4, .4, 10), (8.9, .25, 14), (1.5, .5, 6)]):
        x += a * np.sin(2 * np.pi * f0 * r * t + k) * np.exp(-t * d)
    x += hp(rng.standard_normal(n), 2000) * np.exp(-t * 60) * .8
    return x * .5 + thud(90, dur, .7)[:n]


def pluck(f, dur=.5):
    n = int(dur * SR); p = max(2, int(SR / f)); buf = rng.uniform(-1, 1, p); out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]; buf[i % p] = .5 * (buf[i % p] + buf[(i + 1) % p]) * .995
    return out


def chime(f=1760, dur=.8):
    n = int(dur * SR); t = T(n)
    return (np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 2.01 * t) + .3 * np.sin(2 * np.pi * f * 3 * t)) * np.exp(-t * 6) * np.minimum(1, t / .003) * .5


def sparkle():
    out = np.zeros(int(.7 * SR))
    for i, f in enumerate([2093, 2637, 3136, 4186]): place(out, chime(f, .5) * .5, i * .05)
    return out


def tick():
    n = int(.04 * SR); t = T(n)
    return hp(rng.standard_normal(n), 3000) * np.exp(-t * 200) * .8 + np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 150) * .4


def pop(f=600):
    n = int(.12 * SR); t = T(n); fr = f * (1 + 2 * t * 10); return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 40)


def boing(f=220, dur=.5):
    n = int(dur * SR); t = T(n); fr = f * (1 + .35 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 3)) * (1 + t)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 5) * .6


def tweet():
    out = np.zeros(int(1.2 * SR))
    for i in range(4):
        n = int(.1 * SR); t = T(n); fr = 3200 + 900 * np.sin(2 * np.pi * 30 * t)
        place(out, np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.sin(np.pi * t / .1) * .25, i * .25)
    return out


def scribble(dur=.18):
    n = int(dur * SR); t = T(n); return bp(rng.standard_normal(n), 1500, 6000) * (0.5 + .5 * np.sin(2 * np.pi * 30 * t)) * np.sin(np.pi * t / dur) * .5


def riser(dur=2.0):
    n = int(dur * SR); t = T(n); f = 200 * (2 ** (t / dur * 2.5))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * .3 + bp(rng.standard_normal(n), 800, 5000) * .3 * (t / dur)
    return x * (t / dur) ** 2


def heartbeat():
    out = np.zeros(int(.8 * SR)); place(out, thud(55, .3, .8), 0); place(out, thud(50, .3, .6), .22); return out


SFX = {
    'pop': lambda: pop(550), 'whoosh': lambda: whoosh(.4), 'boing': lambda: boing(260, .45), 'thud': lambda: thud(65, .4),
    'clang': lambda: clang(480), 'chime': lambda: chime(1320, 1.0) * .7, 'sparkle': sparkle, 'tick': tick,
    'scribble': lambda: scribble(), 'riser': lambda: riser(1.6), 'heartbeat': heartbeat, 'tweet': tweet,
}
SFX_GAIN = {'pop': .5, 'whoosh': .35, 'boing': .4, 'thud': .6, 'clang': .45, 'chime': .35, 'sparkle': .35, 'tick': .4,
            'scribble': .5, 'riser': .4, 'heartbeat': .5, 'tweet': .45}


# ---------------- music: a light pizzicato + glockenspiel underscore ----------------
def midi(m): return 440 * 2 ** ((m - 69) / 12)


_cache = {}


def pizz(m, dur=.45, g=1.0):
    k = ('pz', m, round(dur, 2))
    if k not in _cache:
        x = pluck(midi(m), dur); n = len(x); t = T(n)
        x = bp(x, 180, 3500) * np.exp(-t * 7) + bp(rng.standard_normal(n), 1500, 5000) * np.exp(-t * 300) * .15
        _cache[k] = x / (np.max(np.abs(x)) + 1e-9)
    return _cache[k] * g


def glock(m, dur=1.2, g=1.0):
    n = int(dur * SR); t = T(n); f = midi(m)
    x = (np.sin(2 * np.pi * f * t) + .35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 6) + .15 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 12))
    return x * np.exp(-t * 3.5) * np.minimum(1, t / .002) * .5 * g


PROGS = {
    'curious': [(38, (62, 65, 69)), (43, (62, 67, 71)), (38, (62, 65, 69)), (45, (61, 64, 67))],   # Dm G Dm A7
    'bright': [(38, (62, 66, 69)), (43, (62, 67, 71)), (45, (61, 64, 69)), (38, (62, 66, 69))],    # D G A D
}
MOTIF = [(0, 74), (.5, 77), (1, 81), (2, 79), (2.5, 77), (3, 76)]


def underscore(dur, mood='curious', bpm=104):
    music = np.zeros(int((dur + 2) * SR)); beat = 60 / bpm; prog = PROGS.get(mood, PROGS['curious'])
    t, bar = 0.0, 0
    while t < dur:
        root, ch = prog[bar % 4]
        place(music, pizz(root, .5, .9), t); place(music, pizz(root + 7, .5, .7), t + 2 * beat)
        for bt in (1, 3):
            for m in ch: place(music, pizz(m - 12, .3, .28), t + bt * beat)
        if bar % 2 == 1:
            for (bt, m) in MOTIF:
                mm = m if mood == 'curious' else m + (1 if m % 12 == 5 else 0)
                place(music, glock(mm, 1.0, .3), t + bt * beat)
        t += 4 * beat; bar += 1
    return music


def build_mix(vo_wav, out_wav, whips=(), cues=(), mood='curious', tail=0.8, music_gain=.16, voice=True):
    vo, sr = sf.read(str(vo_wav), dtype='float32')
    if vo.ndim > 1: vo = vo.mean(1)
    if sr != SR:
        n = int(len(vo) * SR / sr); vo = np.interp(np.linspace(0, len(vo) - 1, n), np.arange(len(vo)), vo).astype(np.float32)
    if not voice: vo = vo * 0
    dur = len(vo) / SR + tail; N = int(dur * SR)
    voice_bus = np.zeros(N); voice_bus[:len(vo)] = vo
    sfx = np.zeros(N)
    for w in whips: place(sfx, whoosh(.36), max(0, w - .22), .35)
    for (at, name) in cues:
        if name in SFX: place(sfx, SFX[name](), max(0, at), SFX_GAIN[name] * .8)
    music = underscore(dur, mood)[:N]
    # duck the music under the voice (a smooth envelope of the voice level)
    env = np.abs(voice_bus); win = int(.25 * SR); cs = np.concatenate([[0], np.cumsum(env)])
    env = (cs[np.minimum(np.arange(N) + win // 2, N)] - cs[np.maximum(np.arange(N) - win // 2, 0)]) / win   # moving average, fast
    env = env / (env.max() + 1e-9); duck = 1 - .55 * np.clip(env * 3, 0, 1)
    fade = np.minimum(1, np.arange(N) / (.4 * SR)) * np.minimum(1, (N - np.arange(N)) / (.8 * SR))
    gain = music_gain if voice else music_gain * 3.2
    mix = voice_bus + sfx * (1 if voice else 1.4) + music * duck * fade * gain
    peak = np.max(np.abs(mix)) + 1e-9
    if peak > .95: mix = mix * .95 / peak
    sf.write(str(out_wav), mix.astype(np.float32), SR)
    return dur
