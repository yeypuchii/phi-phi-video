# The critic

Run it on each animatic and each final. It is free, except for the optional Scribe transcript (a few ElevenLabs credits) and `--gemini` (cents).

```
uv run critic.py <project>                     # final.mp4 if present, else animatic.mp4
uv run critic.py <project> --video animatic.mp4
uv run critic.py <project> --gemini            # Gemini also watches it, with sound
uv run critic.py some.mp4 --script vo.txt      # any video, outside a project
uv run critic.py <project> --no-asr            # no transcript, no ElevenLabs key needed
```

It writes `critic/<video>/report.md` and `sheet-NN.jpg`. It exits with status 1 on a FAIL.

## What you do with it

1. **Fix each FAIL.** Fix each WARN, or tell the owner in one line why it stays.
2. **Read each contact sheet with the Read tool.** Each row is one shot, with frames at 10%, 50% and 90% of it. The detectors cannot see what the eye sees. Look for these problems:
   - **Identity drift:** the same character with a different face, hair, clothes or age between shots, or across the three frames of one shot.
   - **Model artefacts:** hands that melt, extra fingers, limbs that merge, objects that multiply (Seedance multiplies fires and crowds after about 2 s), architecture that warps, a sky that turns neon.
   - **Text:** all lettering that a model drew is nonsense until you see that it is not. Legible text goes in the motion lane.
   - **Continuity:** light direction, time of day or weather that changes between adjacent shots, and screen direction that reverses across a cut.
   - **Framing:** a subject cut at the edge after the cover-crop, lost headroom in 9:16, and a platform UI zone (top 220 px, bottom 280 px in 9:16) on top of something important.
   - **Pace:** three shots in a row at the same size, or a long shot where nothing changes.
3. **Words:** the diff lists each word that the voice dropped, added or changed. A changed name or number is a FAIL, whatever the WER is. `words.sync` shows a beat whose narration lands away from its pictures.
4. **Fix at the cheapest layer.** First change the timing in video.json. Then replace a still. Then make a clip again. Then voice a beat again. Render again, then run the critic again.

## Thresholds

- Loudness: -14 LUFS integrated (±1) for web and social, with a true peak of -1.0 dBTP or lower.
- Black frames longer than 0.25 s, except the first and the last 0.6 s.
- A freeze longer than 1.5 s in a gen or stock shot means that the model stalled.
- Dead air longer than 1.5 s after the narration starts.
- Word error rate: PASS up to 3%, WARN up to 8%, FAIL above. ASR mishears proper nouns. Thus read the diff, not only the number.

## The Gemini rubric

`critic.py --gemini` sends Gemini the brief and the text below. Keep it short and concrete.

<!-- rubric -->
1. Hook: do the first 3 seconds give a reason to keep watching? What is on screen and what is said?
2. Picture: list every visible AI artefact (hands, faces, text, physics, objects multiplying or morphing) with a timestamp.
3. Consistency: does each recurring character or place look the same every time it appears? Name the shots that break it.
4. Sound: is the narration clear over the music at every moment? Any clipping, pumping, harsh sibilance, abrupt music cut or silence that feels like an error?
5. Sync: does the picture show what the narration is talking about, at the moment it is said? Name the mismatches.
6. Delivery: does the narration sound like the register the brief asks for (by default, a thoughtful lecturer explaining), or like an advert? Quote any line that sounds machine-written (punchy fragments, stat lists, "it's not X, it's Y").
7. Ending: does it land one clear idea and end cleanly, without a moral or a summary?
8. Would you ship it, fix it, or reshoot it? The single most important fix.
<!-- rubric -->
