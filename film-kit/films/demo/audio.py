"""Film kit demo: its score, built from kit/sound.py. Writes soundtrack.wav (48k stereo).
The cue times follow T in main.js. The library runs at PACE and the book and the end
card at END_PACE, so their cues do too. No narration: it needs no API key."""
import sound as S
from sound import NT, bell, click, flute, pad, bass, paper, pop, santoor, swell, thud, tick, whoosh

DUR = 10.0
PACE = 0.5; END_PACE = 0.45
HOOK_OUT = 0.85; LAND = HOOK_OUT + 1.69
GATHER = 6.5; CLOSE = GATHER + 0.95 * PACE; END = CLOSE + 1.5 * END_PACE; LOGO = END + 0.65 * END_PACE
sc = S.Score(DUR)
put = sc.put

PLAN = [(1.2, 'D'), (2.95, 'G'), (3.9, 'Bm'), (4.95, 'A'), (6.05, 'D'), (LOGO, 'Dadd9'), (DUR + 0.2, None)]
sc.drone(ramp=1.5)
sc.chords(PLAN, level=lambda s, c: 0.085 if c == 'Dadd9' else 0.055, bass_level=lambda s, c: 0.05)

# hook: pad on D, a santoor strike on each line
put('LOW', pad([NT['D3'], NT['A3'], NT['F#4']], 1.6, att=0.8, rel=1.0), 0.0, 0.045)
put('LOW', bass(NT['D2'], 1.6, att=0.4), 0.2, 0.04)
for t0, ns in [(0.15, ['F#5', 'D5']), (0.4, ['E5', 'A5'])]:
    for j, n in enumerate(ns): put('MUS', santoor(NT[n]), t0 + j * 0.13, 0.15 - j * 0.015, pan=0.25 - 0.15 * j)
put('SFX', whoosh(0.7, 200, 2400, rise=False), HOOK_OUT + 1.12, 0.05, 0)
put('MUS', bell(NT['D4']), LAND, 0.11, -0.1); put('SFX', thud(80, 42, 0.6), LAND, 0.12)

# the santoor bed rests during the recording (the flute is the lead voice)
sc.arpeggio(PLAN, 1.2, LOGO - 0.4, lambda t: 0 if 4.3 <= t < 5.0 else 0.085)
y, s0 = flute([(4.4, 0.25, NT['A4']), (4.65, 0.15, NT['B4']), (4.8, 0.4, NT['F#4'])]); put('LEAD', y, s0, 0.15, -0.05)
y, s0 = flute([(5.55, 0.2, NT['D5']), (5.75, 0.15, NT['B4']), (5.9, 0.3, NT['A4'])]); put('LEAD', y, s0, 0.12, 0.1)

# the browser card: clicks, the name typed, a language picked
for c in [1.7, 2.4, 2.75]: put('SFX', click(), c, 0.07, 0.35)
for i in range(4): put('SFX', tick(), 1.8 + i * 0.08, 0.05, 0.3)
put('SFX', pop(600, 1100, 0.08), 2.42, 0.05, 0.3)
# the voice note emerges and flies
put('SFX', pop(520, 1250, 0.1), 2.8, 0.09, 0.3)
for j, n in enumerate(['D6', 'E6', 'F#6', 'A6', 'B6']): put('MUS', santoor(NT[n], 1.5), 2.83 + j * 0.055, 0.045, 0.3 - 0.1 * j)
put('SFX', whoosh(1.1, 250, 3000, rise=True, shape=1.4), 2.95, 0.06, 0)
# the phone: the message arrives, Play, the recording, the send, the read ticks
put('SFX', pop(), 3.9, 0.1, 0.25); put('SFX', click(), 4.2, 0.05, 0.3)
put('SFX', pop(420, 700, 0.07), 4.35, 0.08, 0.3)
put('SFX', pop(700, 1500, 0.07), 4.93, 0.09, 0.3)
put('SFX', pop(1500, 1800, 0.04), 5.05, 0.03, 0.3); put('SFX', pop(1500, 1800, 0.04), 5.11, 0.03, 0.3)
# the chapter card's reveals and tags, the library
for c in [5.15, 5.3, 5.47]: put('SFX', tick(), c, 0.03, 0.3)
for i in range(3): put('SFX', pop(900 + i * 80, 1300 + i * 80, 0.05), 5.0 + 1.45 * PACE + i * 0.05, 0.035, 0.3)
for c in [6.05, 6.2, 6.31]: put('SFX', paper(), c + 0.06, 0.08, 0.3)
put('SFX', whoosh(0.7, 300, 2500, rise=False, shape=1.6), GATHER, 0.05, 0.2)
# the book closes, the riser, the logo
put('SFX', whoosh(0.4, 200, 1800, rise=True, shape=2), CLOSE, 0.05, 0.1); put('SFX', thud(105, 50, 0.5), CLOSE + 0.85 * END_PACE, 0.16, 0.1)
zoom = CLOSE + 1.15 * END_PACE
put('SFX', swell(1.15 * END_PACE), zoom, 0.06, 0); put('SFX', whoosh(1.15 * END_PACE, 200, 4000, rise=True, shape=1.0), zoom, 0.05, 0)
put('MUS', bell(NT['D5'], 5), LOGO, 0.12, 0); put('MUS', bell(NT['D3'], 5), LOGO, 0.07, 0); put('SFX', thud(70, 38, 0.8), LOGO, 0.1)
for j, n in enumerate(['A5', 'F#5', 'E5', 'D5']):
    put('MUS', santoor(NT[n], 3.0), END + 1.55 * END_PACE + j * 0.3 * END_PACE, 0.11, pan=0.3 - 0.2 * j)
chime = END + 3.6 * END_PACE
put('MUS', bell(NT['D6'], 4), chime, 0.07, 0.2); put('MUS', bell(NT['A5'], 4), chime + 0.04, 0.05, -0.2)
put('MUS', santoor(NT['D4'], 3.5), chime, 0.08, 0)

mix = S.master(sc,
    drone=[(0, .55), (5, .65), (LOGO, .8), (DUR + .2, .7)],
    low=[(0, .7), (1.2, .8), (5, .95), (LOGO, 1.15), (DUR + .2, 1.0)],
    mus=[(0, .85), (3, .95), (6, 1.05), (LOGO, 1.15), (DUR + .2, 1.1)],
    build=[(0, .62), (1.2, .72), (3, .8), (5, .86), (CLOSE, .94), (LOGO, 1.0), (DUR + .2, 1.0)],
    fade_out=0.6)
S.write(mix)
