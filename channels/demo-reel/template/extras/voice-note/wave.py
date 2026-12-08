"""Write wave.js: the loudness of a voice note, for the voice-note bar on the page (voice-note.html).
Copy this file to channels/<channel>/<piece>/audio/ and run:  python3 -I channels/<channel>/<piece>/audio/wave.py [voice file]
The voice file defaults to audio/voice.wav: the note alone, cut to what the piece plays.

WAVE.bars  the shape of the whole note, one value (0..1) per bar of the waveform
WAVE.live  the loudness on every video frame (0..1), with a quick rise and a slower fall, so the bar moves with the voice
"""
import json, math, os, struct, subprocess, sys

RUN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS = 30
RATE = 12000
BARS = 38

VOICE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(RUN, "audio", "voice.wav")
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", VOICE,
                      "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True, check=True).stdout
pcm = struct.unpack(f"<{len(raw) // 2}h", raw)
dur = len(pcm) / RATE


def rms(a, b):
    seg = pcm[int(a * RATE):int(b * RATE)] or (0,)
    return math.sqrt(sum(x * x for x in seg) / len(seg)) / 32768


def norm(vals, floor, low=0.15, high=0.98, curve=1.4):
    # on a dB scale, from the quiet moments (low percentile) to the loudest (high percentile)
    db = [20 * math.log10(max(v, 1e-5)) for v in vals]
    srt = sorted(db)
    lo, hi = srt[int(len(db) * low)], srt[int(len(db) * high) - 1]
    return [round(floor + (1 - floor) * min(1, max(0, (d - lo) / (hi - lo))) ** curve, 3) for d in db]


# each bar is the loudest 60 ms inside its stretch, so syllables show and not only the average
step = dur / BARS
bars = norm([max(rms(a, a + 0.06) for a in [i * step + k * 0.03 for k in range(int(step / 0.03))]) for i in range(BARS)],
            0.12, low=0.05, high=0.97, curve=1.6)

frames = [rms(i / FPS - 0.02, i / FPS + 0.05) for i in range(int(dur * FPS) + 1)]
frames = norm(frames, 0, low=0.2, high=0.98, curve=1.3)
live, level = [], 0.0
for v in frames:
    level = v if v > level else level * 0.78 + v * 0.22   # rise at once, fall over a few frames
    live.append(round(level, 3))

with open(os.path.join(RUN, "wave.js"), "w") as f:
    f.write(f"// written by audio/wave.py from {os.path.relpath(VOICE, RUN)}\n")
    f.write(f"const WAVE = {json.dumps({'duration': round(dur, 3), 'fps': FPS, 'bars': bars, 'live': live}, separators=(',', ':'))};\n")
print(f"wave.js: {BARS} bars, {len(live)} frames, {dur:.2f} s")
