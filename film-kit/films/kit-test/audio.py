"""Kit test: the narration path of kit/sound.py (load, put_voice, duck, master) on a
synthetic stand-in voice, so it is proven with no text-to-speech call.

Run through the kit (cwd output/kit-test/):  npx tsx audio.ts --film kit-test
Writes standin-voice.wav (the stand-in, 44.1 kHz mono, so load() resamples and
upmixes it), soundtrack.wav (the ducked mix), duck.json (the measurement) and
duck.png (the depth over time: measured in orange over duck()'s curve in dark grey,
the voice's envelope in grey; grid at 0, -5 and -10 dB and every second). The music is rendered three times
from one generator state (master() draws its reverb from it): the mix, the music
ducked with no voice, and the music plain. Their ratio is the duck, exactly."""
import json
import os
import subprocess
import numpy as np
from scipy import signal as sig
from scipy.io import wavfile
import sound as S

DUR = 8.0
VOICE_AT = 2.0

# ---- the stand-in: vowel-like syllables on a gliding 210 Hz voice, three phrases
def standin(sr=44100):
    vowels = [(800, 1200, 2600), (400, 2000, 2800), (500, 900, 2500), (300, 2300, 3000), (650, 1100, 2500)]
    phrases = [[0.22, 0.18, 0.26, 0.2], [0.2, 0.24, 0.18], [0.26, 0.2, 0.22, 0.3]]
    r = np.random.default_rng(11); out = []; pauses = []
    for pi, ph in enumerate(phrases):
        for si, d in enumerate(ph):
            t = np.arange(int(d * sr)) / sr
            f0 = 210 + 18 * np.sin(2 * np.pi * 1.3 * (t + si * .2)) - 25 * t / d
            phase = np.cumsum(2 * np.pi * f0 / sr)
            src = sum(np.sin(k * phase) / k ** 1.1 for k in range(1, 28))
            F = vowels[(pi * 3 + si) % len(vowels)]
            y = sum(w * sig.lfilter(*sig.butter(2, [f * .85 / (sr / 2), f * 1.15 / (sr / 2)], 'band'), src) for f, w in zip(F, (1.0, .6, .3)))
            y += .15 * sig.lfilter(*sig.butter(2, [2500 / (sr / 2), 6000 / (sr / 2)], 'band'), r.standard_normal(len(t))) * np.exp(-t / .02)
            env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** .6
            out += [y * env, np.zeros(int(.04 * sr))]
        a = sum(len(y) for y in out) / sr; out.append(np.zeros(int(.3 * sr)))
        if pi < len(phrases) - 1: pauses.append((a, a + .3))
    x = np.concatenate(out); x = x / np.max(np.abs(x)) * .35
    wavfile.write('standin-voice.wav', sr, (x * 32767).astype(np.int16))
    return len(x) / sr, pauses

voice_dur, PAUSES = standin()

# ---- a steady bed: drone, pads and the santoor eighths
sc = S.Score(DUR)
PLAN = [(0.0, 'D'), (2.0, 'G'), (4.0, 'Bm'), (6.0, 'A'), (DUR + .2, None)]
sc.drone(ramp=.5)
sc.chords(PLAN, level=lambda s, c: .055, bass_level=lambda s, c: .05)
sc.arpeggio(PLAN, .2, DUR - .4, lambda t: .085)
S.put_voice(sc, 'standin-voice.wav', VOICE_AT)
g = S.duck(sc)   # the defaults the docs state: -10 dB, 60 ms attack, 450 ms release

state = S.rng.bit_generator.state
def render(**kw):
    S.rng.bit_generator.state = state
    return S.master(sc, fade_out=.6, **kw)
mix = render(duck_curve=g)
ducked = render(duck_curve=g, vox=0.0)
plain = render(duck_curve=None, vox=0.0)
S.write(mix)

# ---- the measurement, in 10 ms hops of 50 ms windows
hop, win = int(.01 * S.SR), int(.05 * S.SR)
def rms(x):
    p = np.sum(x ** 2, axis=0); c = np.concatenate([[0], np.cumsum(p)])
    i = np.arange(0, x.shape[1] - win, hop)
    return i + win // 2, np.sqrt((c[i + win] - c[i]) / (2 * win))
at, rd = rms(ducked); _, rp = rms(plain)
ts = at / S.SR
ratio = 20 * np.log10(rd / rp)
ref = np.median(ratio[(ts > .5) & (ts < VOICE_AT - .2)])   # before the voice: no duck, only the two renders' peak scaling
depth = ratio - ref
expected = 20 * np.log10(g[at])
env = np.max(np.abs(sc.VOX), axis=0); env = np.convolve(env, np.ones(int(.02 * S.SR)) / int(.02 * S.SR), mode='same')
speaking = env[at] > .01
held = np.array([speaking[max(0, k - 20):k + 1].all() for k in range(len(speaking))])   # speaking for the last 200 ms
t_on = ts[np.argmax(speaking)]; t_off = ts[len(speaking) - 1 - np.argmax(speaking[::-1])]
attack = ts[(ts >= t_on) & (depth <= -9)][0] - t_on
release = ts[(ts > t_off) & (depth >= -1)][0] - t_off
gaps = [depth[(ts > VOICE_AT + a) & (ts < VOICE_AT + b)].max() for a, b in PAUSES]   # the most the music recovers in each pause

# the final mix is the ducked music plus the voice: fit mix = c * ducked + k * VOX over the voice span
span = slice(int(VOICE_AT * S.SR), int((VOICE_AT + voice_dur) * S.SR))
A = np.stack([ducked[:, span].ravel(), sc.VOX[:, span].ravel()], axis=1)
(c, k), *_ = np.linalg.lstsq(A, mix[:, span].ravel(), rcond=None)
resid = mix[:, span].ravel() - A @ np.array([c, k])
v_db = 20 * np.log10(np.sqrt(np.mean((k * sc.VOX[:, span]) ** 2)) / np.sqrt(np.mean((c * ducked[:, span]) ** 2)))

report = {
    'duck': {'depth_db': -10.0, 'attack_s': .06, 'release_s': .45, 'thresh': .01},
    'voice': {'file': 'standin-voice.wav', 'at_s': VOICE_AT, 'dur_s': round(voice_dur, 3), 'speaking_s': [round(t_on, 2), round(t_off, 2)]},
    'measured': {
        'depth_while_speaking_db': {'median': round(float(np.median(depth[held])), 2), 'min': round(float(depth[held].min()), 2), 'max': round(float(depth[held].max()), 2)},
        'depth_before_voice_db': round(float(np.abs(depth[(ts > .5) & (ts < VOICE_AT - .2)]).max()), 3),
        'attack_to_minus_9_db_s': round(float(attack), 3),
        'release_to_minus_1_db_s': round(float(release), 3),
        'depth_in_the_300_ms_phrase_pauses_db': [round(float(x), 2) for x in gaps],
        'measured_minus_curve_db': {'max_abs': round(float(np.max(np.abs(depth - expected)[(ts > .5) & (ts < DUR - .8)])), 3)},
        'final_mix': {'fit_residual_rms_db': round(float(20 * np.log10(np.sqrt(np.mean(resid ** 2)) / np.sqrt(np.mean(mix[:, span] ** 2)))), 1),
                      'voice_over_music_under_it_db': round(float(v_db), 1)},
    },
}
json.dump(report, open('duck.json', 'w'), indent=1)
print(json.dumps(report['measured'], indent=1))

# ---- the depth over time: measured (orange) over the curve duck() returned (dark grey), the voice envelope (grey)
Wd, Hd = 1600, 420
img = np.full((Hd, Wd, 3), (244, 243, 239), np.uint8)
yof = lambda db: np.clip((-db / 14) * (Hd - 40) + 20, 0, Hd - 1).astype(int)
xof = lambda t: np.clip(t / DUR * (Wd - 1), 0, Wd - 1).astype(int)
for db in (0, -5, -10):
    img[yof(np.array(db)), :] = (205, 196, 180)
for s in range(int(DUR) + 1):
    img[:, xof(np.array(float(s)))] = (225, 218, 205)
ve = env[at] / env.max()
for x, v in zip(xof(ts), ve):
    img[Hd - 1 - int(v * 90):Hd, x] = (200, 200, 205)
for line, col in ((expected, (22, 24, 29)), (depth, (228, 87, 46))):
    xs, ys = xof(ts), yof(line)
    for x0, x1, y0, y1 in zip(xs[:-1], xs[1:], ys[:-1], ys[1:]):
        for yy in range(min(y0, y1), max(y0, y1) + 1):
            img[max(0, yy - 1):yy + 2, x0:max(x1, x0 + 1)] = col
subprocess.run([os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{Wd}x{Hd}', '-i', '-', 'duck.png'], input=img.tobytes(), check=True)
