"""The film kit's sound: instruments, UI sounds, buses and a master chain, so
that the audio.py of each film builds its own score from them.

    import sound as S
    sc = S.Score(10.0)
    sc.put('MUS', S.santoor(S.NT['D5']), 1.2, 0.12, pan=0.2)
    S.write(S.master(sc))

Every random draw comes from one generator seeded 7 (S.rng), in call order, so a
score is deterministic: the same calls in the same order give the same file.
audio.ts runs the audio.py of a film inside .venv with this folder on
PYTHONPATH and the output folder of the film as the working directory.
"""
import os
import subprocess

import numpy as np
from scipy import signal as sig
from scipy.io import wavfile

SR = 48000
rng = np.random.default_rng(7)


def reseed(seed=7):
    """Restart the shared generator (a film's audio.py normally never needs this)."""
    global rng
    rng = np.random.default_rng(seed)


def m2f(m): return 440.0 * 2 ** ((m - 69) / 12)


NT = {'D2': 38, 'A2': 45, 'B2': 47, 'G2': 43, 'E2': 40, 'F#2': 42, 'D3': 50, 'E3': 52, 'F#3': 54, 'G3': 55, 'A3': 57, 'B3': 59, 'C#4': 61,
      'D4': 62, 'E4': 64, 'F#4': 66, 'G4': 67, 'A4': 69, 'B4': 71, 'C#5': 73, 'D5': 74, 'E5': 76, 'F#5': 78, 'G5': 79, 'A5': 81, 'B5': 83,
      'D6': 86, 'E6': 88, 'F#6': 90, 'A6': 93, 'B6': 95, 'D7': 98}

# The chords are in D, with a pentatonic colour: (pad voicing, arpeggio notes, bass).
CH = {
    'D': (['D3', 'A3', 'D4', 'F#4'], ['D4', 'A4', 'D5', 'F#5'], 'D2'),
    'Bm': (['B2', 'F#3', 'B3', 'D4'], ['B3', 'F#4', 'B4', 'D5'], 'B2'),
    'G': (['G2', 'D3', 'A3', 'B3'], ['G3', 'D4', 'A4', 'B4'], 'G2'),
    'A': (['A2', 'E3', 'A3', 'D4'], ['A3', 'E4', 'A4', 'D5'], 'A2'),
    'Em': (['E3', 'B3', 'D4', 'G4'], ['E4', 'B4', 'D5', 'G4'], 'E2'),
    'DF': (['F#3', 'A3', 'D4', 'E4'], ['F#4', 'A4', 'D5', 'E5'], 'F#2'),
    'Dadd9': (['D3', 'A3', 'E4', 'F#4'], ['D4', 'A4', 'E5', 'F#5'], 'D2'),
}
PENT = ['D5', 'E5', 'F#5', 'A5', 'B5', 'D6', 'E6', 'F#6', 'A6']


def tt(d): return np.arange(int(d * SR)) / SR


# ---------------- instruments ----------------

def santoor(m, dur=2.8, bright=1.0):
    f = m2f(m); t = tt(dur); out = np.zeros_like(t)
    for det in (-3.0, 0.0, 3.2):
        ff = f * 2 ** (det / 1200)
        for n in range(1, 14):
            fn = ff * n * (1 + 0.00035 * n * n)
            if fn > 15000: break
            a = (1 / n ** 1.25) * (1 + bright * 0.7 * np.exp(-((n - 3) ** 2) / 5))
            tau = 1.9 / (1 + 0.55 * (n - 1)) * (1.0 if f < 700 else 0.75)
            out += a * np.exp(-t / tau) * np.sin(2 * np.pi * fn * t + rng.uniform(0, 6.28))
    atk = np.minimum(1, t / 0.0025); out *= atk
    hn = rng.standard_normal(int(0.012 * SR)) * np.exp(-np.arange(int(0.012 * SR)) / (0.002 * SR))
    hn = sig.lfilter(*sig.butter(2, [min(f * 2, 9000) / (SR / 2), min(f * 8, 20000) / (SR / 2)], 'band'), hn)
    out[:len(hn)] += hn * 0.25
    return out / (np.max(np.abs(out)) + 1e-9)


def tanpura(m, dur=5.0):
    f = m2f(m); t = tt(dur); out = np.zeros_like(t)
    c = 2 + 14 * (1 - np.exp(-t / 1.4))
    env = np.exp(-t / 3.2) * np.minimum(1, t / 0.012)
    for n in range(1, 36):
        fn = f * n
        if fn > 11000: break
        a = (1 / n ** 0.85) * (0.3 + 1.1 * np.exp(-((n - c) ** 2) / (2 * 3.2 ** 2)))
        out += a * np.sin(2 * np.pi * fn * t * (1 + 0.0002 * np.sin(2 * np.pi * 0.3 * t)) + rng.uniform(0, 6.28))
    out *= env
    return out / (np.max(np.abs(out)) + 1e-9)


def pad(ms, dur, att=1.4, rel=1.8):
    t = tt(dur + rel); out = np.zeros_like(t)
    for m in ms:
        f = m2f(m)
        for d in (-7, 0, 7):
            ff = f * 2 ** (d / 1200)
            for n in range(1, 12):
                if ff * n > 7000: break
                out += (1 / n) * np.exp(-n / 3.2) * np.sin(2 * np.pi * ff * n * t + rng.uniform(0, 6.28))
    env = np.minimum(1, t / att) * np.clip((dur + rel - t) / rel, 0, 1)
    env = env ** 1.5
    lfo = 1 + 0.08 * np.sin(2 * np.pi * 0.23 * t)
    return out * env * lfo / (np.max(np.abs(out)) + 1e-9)


def bass(m, dur, att=0.08):
    f = m2f(m); t = tt(dur + 0.6)
    y = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    env = np.minimum(1, t / att) * np.exp(-t / (dur * 0.9)) * np.clip((dur + 0.6 - t) / 0.6, 0, 1)
    return y * env * 0.6


def bell(m, dur=4.0):
    f = m2f(m); t = tt(dur); out = np.zeros_like(t)
    for r, a, d in [(1, 1, 3.2), (2.0, .45, 2.2), (2.76, .32, 1.5), (4.07, .18, 1.0), (5.4, .1, .7), (0.5, .25, 3.5)]:
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * f * r * t + rng.uniform(0, 6.28))
    out *= np.minimum(1, t / 0.002)
    return out / (np.max(np.abs(out)) + 1e-9)


def flute(phrase, glide=0.07):
    """A bansuri-like flute, a lead voice. phrase: [(start, dur, midi)]; returns (signal, t0)."""
    t0 = phrase[0][0]; t1 = phrase[-1][0] + phrase[-1][1] + 0.5
    t = tt(t1 - t0); pitch = np.zeros_like(t); amp = np.zeros_like(t)
    for k, (s, d, m) in enumerate(phrase):
        i0 = int((s - t0) * SR); i1 = int((s - t0 + d) * SR)
        pitch[i0:] = m
        loc = np.arange(i1 - i0) / SR
        a = np.minimum(1, loc / 0.07) * (0.85 + 0.15 * np.sin(np.pi * np.clip(loc / d, 0, 1)))
        amp[i0:i1] = np.maximum(amp[i0:i1], a)
    last_end = int((phrase[-1][0] + phrase[-1][1] - t0) * SR)
    rl = np.arange(len(t) - last_end) / SR
    amp[last_end:] = np.exp(-rl / 0.18)
    pitch = sig.lfilter([1 - np.exp(-1 / (glide * SR))], [1, -np.exp(-1 / (glide * SR))], pitch - pitch[0]) + pitch[0]
    vib = np.zeros_like(t)
    for s, d, m in phrase:
        i0 = int((s - t0) * SR); i1 = min(len(t), int((s - t0 + d) * SR))
        loc = np.arange(i1 - i0) / SR
        vib[i0:i1] = 0.16 * np.clip((loc - 0.18) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.3 * loc)
    f = m2f(pitch + vib)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.22 * np.sin(2 * ph + .4) + 0.07 * np.sin(3 * ph + 1.1) + 0.03 * np.sin(4 * ph)
    br = rng.standard_normal(len(t)); br = sig.lfilter(*sig.butter(2, [900 / (SR / 2), 5000 / (SR / 2)], 'band'), br)
    amp_s = sig.lfilter([1 - np.exp(-1 / (0.012 * SR))], [1, -np.exp(-1 / (0.012 * SR))], amp)
    out = (y + 0.035 * br) * amp_s
    return out / (np.max(np.abs(out)) + 1e-9), t0


# ---------------- UI sounds ----------------

def pop(f0=750, f1=1350, d=0.07):
    """A chat pop. (420, 700) is a mic press, (700, 1500) a send, (1500, 1800, .04) a read tick."""
    t = tt(d); f = np.linspace(f0, f1, len(t)); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t / 0.022) * np.minimum(1, t / 0.002)


def click(f=2600):
    t = tt(0.03); n = rng.standard_normal(len(t)) * np.exp(-t / 0.0025)
    n = sig.lfilter(*sig.butter(2, 1500 / (SR / 2), 'high'), n)
    return 0.5 * n + 0.3 * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.006)


def tick():
    """One key of typing."""
    t = tt(0.025); n = rng.standard_normal(len(t)) * np.exp(-t / 0.003)
    lo, hi = rng.uniform(2500, 3500), rng.uniform(6000, 8000)
    return sig.lfilter(*sig.butter(2, [lo / (SR / 2), hi / (SR / 2)], 'band'), n)


def whoosh(d, lo=300, hi=3500, rise=True, shape=2.0):
    t = tt(d); n = rng.standard_normal(len(t))
    a = sig.lfilter(*sig.butter(2, [lo / (SR / 2), (lo * 3) / (SR / 2)], 'band'), n)
    b = sig.lfilter(*sig.butter(2, [hi / 3 / (SR / 2), hi / (SR / 2)], 'band'), n)
    x = t / d
    mix = x if rise else 1 - x
    env = np.sin(np.pi * np.clip(x, 0, 1)) ** shape
    return (a * (1 - mix) + b * mix) * env


def swell(d):
    """The riser into the logo."""
    t = tt(d); n = rng.standard_normal(len(t))
    n = sig.lfilter(*sig.butter(2, [400 / (SR / 2), 9000 / (SR / 2)], 'band'), n)
    return n * (t / d) ** 3


def thud(f0=95, f1=48, d=0.45):
    """The book closing, the bars landing."""
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t / 0.05); ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.12)
    n = sig.lfilter(*sig.butter(2, 700 / (SR / 2)), rng.standard_normal(len(t))) * np.exp(-t / 0.03)
    return y + 0.6 * n


def paper():
    """A page or card tapping down."""
    t = tt(0.12); n = rng.standard_normal(len(t)) * np.exp(-t / 0.018)
    n = sig.lfilter(*sig.butter(2, [300 / (SR / 2), 2400 / (SR / 2)], 'band'), n)
    return n + 0.5 * np.sin(2 * np.pi * 140 * t) * np.exp(-t / 0.03)


# ---------------- the score ----------------

BUSES = ('MUS', 'SFX', 'DRONE', 'LOW', 'LEAD', 'VOX')


class Score:
    """Six stereo buses: MUS (santoor, bells), SFX, DRONE (tanpura), LOW (pads, bass),
    LEAD (bansuri) and VOX (narration). shift maps picture time to score time
    (for example to insert a beat); put(..., raw=True) skips it."""

    def __init__(self, dur, tail=0.2, shift=None):
        self.dur = dur
        self.N = int(SR * (dur + tail))
        self.sh = shift or (lambda x: x)
        for b in BUSES: setattr(self, b, np.zeros((2, self.N)))

    def put(self, bus, x, t0, gain=1.0, pan=0.0, raw=False):
        B = getattr(self, bus) if isinstance(bus, str) else bus
        i = int(round((t0 if raw else self.sh(t0)) * SR))
        if i >= self.N: return
        if i < 0: x = x[-i:]; i = 0
        n = min(len(x), self.N - i)
        a = (pan + 1) * np.pi / 4
        B[0, i:i + n] += x[:n] * gain * np.cos(a) * 1.4142
        B[1, i:i + n] += x[:n] * gain * np.sin(a) * 1.4142

    # --- beds, as helpers ---

    def drone(self, until=None, cyc=2.4, gain=0.07, ramp=2.5):
        """The tanpura cycle (Pa, Sa, Sa, low Sa) from 0 to `until`, fading in over `ramp`."""
        until = self.dur if until is None else until
        for k in range(int(until / cyc) + 1):
            base = k * cyc
            for off, m in [(0, 'A2'), (0.6, 'D3'), (1.2, 'D3'), (1.8, 'D2')]:
                t0 = base + off
                if t0 > until: break
                g = gain * min(1, (t0 + 0.2) / ramp)
                self.put('DRONE', tanpura(NT[m]), t0, g, pan=-0.35 if m != 'D2' else 0.2, raw=True)

    def chords(self, plan, level=lambda s, c: 0.05, bass_level=lambda s, c: 0.045):
        """Pads and bass per chord: plan [(t, chord name), ..., (end, None)]."""
        for (s, c), (e, _) in zip(plan[:-1], plan[1:]):
            ms, arp, b = CH[c]
            self.put('LOW', pad([NT[x] for x in ms], e - s + 0.3, att=1.0), s - 0.25, level(s, c), 0, raw=True)
            self.put('LOW', bass(NT[b], e - s), s, bass_level(s, c), 0, raw=True)

    def arpeggio(self, plan, t0, t1, level, step=0.3, pat=(0, 1, 2, 3, 2, 1, 2, 1)):
        """Santoor eighths (100 bpm) over the chord plan; level(t) 0 rests."""
        k = 0
        while t0 < t1:
            c = [x for s, x in plan if s <= t0 + 1e-6 and x][-1]
            arp = CH[c][1]
            lv = level(t0)
            if lv > 0:
                m = NT[arp[pat[k % len(pat)]]]
                acc = 1.0 if k % 4 == 0 else 0.72
                self.put('MUS', santoor(m, 2.2, bright=0.8), t0 + rng.uniform(-0.004, 0.004), lv * acc, pan=0.35 * np.sin(k * 0.9), raw=True)
            t0 += step; k += 1


# ---------------- reverb and master ----------------

def ir(d=2.6, pre=0.018):
    t = tt(d); out = np.zeros((2, len(t)))
    for ch in range(2):
        n = rng.standard_normal(len(t))
        lo = sig.lfilter(*sig.butter(2, 2500 / (SR / 2)), n) * np.exp(-t / 0.62)
        hi = sig.lfilter(*sig.butter(2, 2500 / (SR / 2), 'high'), n) * np.exp(-t / 0.28)
        out[ch] = (lo + 0.5 * hi) * np.minimum(1, t / 0.01)
    p = int(pre * SR); out = np.concatenate([np.zeros((2, p)), out], axis=1)
    return out / np.sqrt(np.sum(out ** 2) / 2)


def hp(x, fc): return sig.lfilter(*sig.butter(2, fc / (SR / 2), 'high'), x, axis=1)
def lp(x, fc): return sig.lfilter(*sig.butter(2, fc / (SR / 2)), x, axis=1)


def curve(sc, pts):
    """A gain curve over the score from (t, gain) points."""
    xs, ys = zip(*pts); return np.interp(np.arange(sc.N) / SR, xs, ys)


def load(path, start=0.0):
    """Any audio file (a narration take) as a (2, n) float array at SR, via ffmpeg."""
    ff = os.environ.get('FFMPEG', 'ffmpeg')
    raw = subprocess.run([ff, '-v', 'error', '-ss', str(start), '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype='<f4').reshape(-1, 2).T.astype(np.float64)


def put_voice(sc, path, t0, gain=1.0):
    """Lay a narration take on VOX at t0 (seconds)."""
    x = load(path)
    i = int(round(t0 * SR)); n = min(x.shape[1], sc.N - i)
    if n > 0: sc.VOX[:, i:i + n] += x[:, :n] * gain


def duck(sc, depth_db=-10.0, attack=0.06, release=0.45, thresh=0.01):
    """A gain curve that dips the music by depth_db wherever VOX is speaking."""
    env = np.max(np.abs(sc.VOX), axis=0)
    win = int(0.02 * SR); env = np.convolve(env, np.ones(win) / win, mode='same')
    on = (env > thresh).astype(np.float64)
    a, r = np.exp(-1 / (attack * SR)), np.exp(-1 / (release * SR))
    g = np.zeros_like(on); y = 0.0
    for i, v in enumerate(on):  # one-pole follower, fast down, slow up
        y = (a if v > y else r) * y + (1 - (a if v > y else r)) * v; g[i] = y
    return 10 ** (depth_db * g / 20)


def master(sc, drone=None, low=None, mus=None, build=None, lead=0.8, vox=1.0, duck_curve=None,
           wet_music=0.3, wet_sfx=0.14, air=0.45, rms=0.09, drive=1.6, fade_in=0.08, fade_out=0.9, peak=0.89):
    """The master chain: per-bus EQ and gain curves, the build, reverb, a
    little air, rumble cut, RMS-normalise and tanh glue, fades, peak at -1 dB.
    Curves are [(t, gain)] lists (None = flat 1). Narration (VOX) sits on top,
    dry, and duck_curve (from duck()) dips everything else under it."""
    C = lambda pts: 1.0 if pts is None else curve(sc, pts)
    IR = ir()
    verb = lambda x, wet: x * (1 - wet * 0.3) + np.stack([sig.fftconvolve(x[c], IR[c])[:sc.N] for c in range(2)]) * wet
    DRONE = hp(sc.DRONE, 110) * C(drone)
    LOW = lp(hp(sc.LOW, 45), 5000) * C(low)
    MUS = sc.MUS * C(mus)
    music = (MUS + DRONE + LOW + sc.LEAD * lead) * C(build)
    mix = verb(music, wet_music) + verb(sc.SFX, wet_sfx)
    mix = mix + air * hp(mix, 2800)
    mix = sig.lfilter(*sig.butter(2, 30 / (SR / 2), 'high'), mix, axis=1)
    r = np.sqrt(np.mean(mix ** 2)); mix = mix / r * rms
    mix = np.tanh(mix * drive) / drive
    if np.any(sc.VOX):
        if duck_curve is not None: mix = mix * duck_curve
        v = sc.VOX * vox
        mix = mix + v
    t = np.arange(sc.N) / SR
    mix = mix * np.clip(t / fade_in, 0, 1) * np.clip((sc.dur - t) / fade_out, 0, 1)
    mix = mix[:, :int(sc.dur * SR)]
    return mix / (np.max(np.abs(mix)) / peak)


def write(mix, path='soundtrack.wav'):
    wavfile.write(path, SR, (mix.T * 32767).astype(np.int16))
    print('ok', mix.shape, 'rms dB', 20 * np.log10(np.sqrt(np.mean(mix ** 2))))
