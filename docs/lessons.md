# Lessons from real pieces

We made many videos with this setup. Each lesson here came from a real problem in a real piece. Each lesson gives the problem, the cause, and the rule.

## Render

**One video on the page.** The renderer seeks each `<video>` on the page on each frame, also the hidden ones. A page with 22 clip layers stopped at frame 75 and timed out.

Rule: join all the shots into one file, `media/cut.mp4`, in `prep.py`. Keep only overlays (type, graphics) in the page. A render of 442 frames then took approximately 60 s.

**Many screens at the same time.** To show many clips at the same time (a wall of phones, a split screen), tile all the clips into one atlas video. Hide that `<video>`. Draw each tile into the `<canvas>` of its screen from `window.__seek`, after the `seeked` event of the video. Start each clip at (in-point − arrival time) in its tile, so that it is at its in-point when its screen lands.

**Lines in the middle of the frame.** A CSS animation on a block of lines left the words grey: the shade drew on top of the words.

Rule: give each block of lines `z-index: 1`, and fade the block with `data-show` of `motion.js`, not with a CSS animation.

**Look at the motion, not only at stills.** Some faults show only in motion. Examples: words that stay in the air in a camera move, dark words on a dark phone bezel, and a cross-fade of two words.

Rule: for each camera move, look at 3 or 4 frames inside the move. Put words that move with an object in a layer that moves with the object. Change a state after the camera lands, not during the move.

## Sound

**Master the sound yourself.** A lav mic with a noise gate gives digital silence between the words. The loudness pass of `mux-audio` then clipped the mix at +1.9 dBFS.

Rule: `prep.py` evens the speech with `dynaudnorm=f=250:g=9:p=0.5:m=20` (the gated silence stays silent), sets the gain to -14 LUFS, and limits at 4× the sample rate. `build.sh` muxes with `--no-loudnorm`.

**The AAC encode adds true peak.** A 64 kbps AAC encode pushed a -1.5 dBTP master to +0.7 dBTP. A 192 kbps encode with the ffmpeg `aac` encoder still added 0.9 dB on one consonant.

Rule: measure the true peak of `out/<piece>.mp4`, not only of `master.wav`. If it is too high, mux again with `ffmpeg -c:v copy -c:a aac -b:a 192k`. On macOS, the AudioToolbox encoder (`-c:a aac_at -b:a 192k`) gave the lowest peaks.

**A generated voice peaks high.** A TTS voice peaks approximately 21 dB above its loudness. The limiter alone then stops near -15 LUFS.

Rule: put a gentle `acompressor` in the `af` of the voice entry in `SOUND`, before the master.

**Do not put effects into the voice limiter.** Loud clicks near 0 dBFS went into the limiter of the full mix. The mix then got a gain of +11 dB. The limiter pulled the voice down 6–11 dB after each click.

Rule: bring each voice part to its loudness alone, with a fast limiter on the voice only. Mix the effects with their peaks under the ceiling (clicks at approximately -6 dBFS).

Check: compare the 100 ms levels of `master.wav` and `mix.wav`. The difference must stay flat (no window more than 1 dB down).

**Shape the level of the full take, then cut.** On each cut part, `dynaudnorm` starts and ends at 0 dB gain. It needs approximately 1 s to reach its gain. Thus a voice-over made of many parts dropped at each join.

Rule: run the level filters on the full take, then cut the parts from it with `atrim`. To find drops, measure the level of each word (from the word times) against the median word.

**Float files for voice clips.** A voice clip with +14 dB of gain went over 0 dBFS, and a 24-bit WAV cut the peaks off.

Rule: write voice clips and each intermediate mix as `pcm_f32le`. Only the final limiter brings the peaks down.

**The limiter delay.** `alimiter` delays its output by its attack, unless you set `latency=1`. Without it, a level check shows false drops.

Rule: use `alimiter=...:latency=1` on the voice limiter and the master limiter.

**Low-quality voice notes.** Audio from a chat app is often 16 kHz mono at approximately 25 kbps. A new file name does not prove that a file is the original.

Rule: run `ffprobe` on each voice file (sample rate, bit rate, `encoder` tag). If it is 16 kHz, ask for the original from the phone.

## Picture

**iPhone clips are HLG HDR.** Without the `zscale` filter, ffmpeg shows them as flat SDR.

Rule: add a `grade` to the shot in `SHOTS`. For a full conversion without `zscale`, do it in numpy. The steps: the inverse HLG OETF, an OOTF gamma of 1.2, and BT.2020 to BT.709. Then use 203 nits as SDR white, a soft shoulder, and a 1/2.4 gamma. Detect HLG with `ffprobe` (`color_transfer == arib-std-b67`).

**One grade for the full piece.** A montage had a new shot on each beat, and each shot had a different grade. The shots looked like parts of different films. Polished stock footage was obvious next to phone clips.

Rule: match each shot to one target (saturation and levels), then put one curve and one grain on each frame.
Pick stock that looks like phone footage: hand-held or at eye level, plain daylight, no grade of its own. Use your own clips before stock.

**An effect must be obvious.** A colour change by hue family on each number of a countdown was too subtle. A colour fill from the bottom of the frame up was clear at once.

Rule: if an effect carries the idea of the piece, make it spatial and obvious.

## Type and pace

**Big lines, time to read.** A line alone on a plain card at 64–72 px left the frame empty. A line that left at the end of its animation was not possible to read.

Rule: for a line alone on a card, start near 120 px (on a 1080-wide frame), in 2–3 short lines. Hold it 1–1.5 s after its last word or stroke.

**One accent word.** Use the accent colour on one word in each frame at most. In a spoken line with one accent word, set the line as written lines (`.pp-lines`), not as a subtitle.

**The pace of a voice-over.** A slow voice-over loses viewers. But a speed-up of all parts by one factor did not give one pace, because the takes had different speeds.

Rule: measure each part (syllables over the time of speech, without pauses of 0.15 s or more). Give each part its own `atempo` to one target.

For short social videos, approximately 6.4 syllables a second was correct (6.9 was too fast, 5.9 too slow). Cut pauses over approximately 0.45 s down to approximately 0.25 s.

**Do not add pauses for pictures.** A breath of 0.8 s, added to give a clip more time, sounded like a gap.

Rule: to give a picture more time, use fewer pictures on the line. Keep the voice joined.

**Hold the shots.** A countdown with a shot every 0.6 s was too fast. A stock insert of 1.27 s "appears and goes away too fast".

Rule: give a photo approximately 1.2 s or more. Do not put in a clip for less than approximately 1.5 s. In a build-up, give a shot approximately 2 s.

**The hook.** The first frame must say what the piece is about. A muffled start (a band-pass filter) was silent on a phone.

Rule: put the subject of the piece in the type of frame 1. Make sure that each sound in the first seconds is audible on a phone speaker.

## A song from the app

If you add the music in the app of the platform, the cuts must still land on its beats.

1. Download the song only to a scratch folder, only to measure it. Do not put the song in a piece folder or in the final file.
2. Measure the beats: a spectral-flux onset envelope, autocorrelation for the tempo, a phase search, then a check of the onset peaks against the grid.
3. Time in the piece = time in the song − the start that you set in the app.
4. Put each cut and each text time on the beat grid.
5. The library of the app can have another version of the song. If the cuts are off in the app, measure again from a screen recording of the draft.

## Machine load

**One heavy job at a time.** A laptop has 16 GB of memory. A render, a build, a type check and a model run at the same time put it deep into swap.

Rule: run one heavy job at a time. The content bank does not start its index while a render or a build runs.
