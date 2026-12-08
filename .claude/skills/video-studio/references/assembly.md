# video.json, the timeline, the render

## The project folder

`output/videos/<slug>/` at the repo root is gitignored. Give a bare slug or a path to each tool. To keep projects in a different folder, set `VIDEO_STUDIO_PROJECTS`.

```
brief.md          the four answers + inferences (references/brief-and-script.md)
video.json        the spine: every tool reads it, gen.py and audio.py write file paths back into it
spend.jsonl       every paid call, logged on submit
refs/             reference images for characters, places and objects that recur
keys/             keyframes (one PNG per gen/still shot)
clips/            generated video clips
motion/           film kit / HyperFrames / Manim / Revideo renders
stock/            CC and public-domain clips + LICENSES.md
audio/vo/         narration per beat;  audio/music.*;  audio/sfx/
build/            .otio timelines, normalised shots, cards, mixes (safe to delete)
storyboard.jpg/.md, animatic.mp4, final.mp4, critic/
```

## video.json

```jsonc
{
  "slug": "the-kite-makers",
  "title": "The kite-makers of Lal Kuan",
  "aspect": "16:9",              // 16:9 | 9:16 | 1:1 | 4:5  (or "size": [w, h])
  "fps": 30,
  "target_sec": 60,
  "budget_usd": 6,               // the owner confirms; every paid call checks it
  "brand": null,                 // or "studio": the agent reads brands/<brand>/README.md
  "wpm": 150, "lead": 0.6, "tail": 2.0, "loudness": -14,
  "style": "gouache illustration on warm paper, soft tungsten light, muted saffron and teal, visible brush texture",
  "negative": "text, letters, watermark, logo, extra fingers",
  "image_model": "still",        // project default for keyframes; a shot's key.model overrides it (gen.py models)
  "video_model": "motion",       // project default for clips; a shot's motion.model overrides it
  "motion_suffix": "subtle natural motion, steady camera, keep every face unchanged",  // appended to every motion prompt
  "refs": {
    "weaver": { "desc": "a woman of about 75, silver bun, round steel spectacles, maroon cotton sari", "file": "refs/weaver.png" }
  },
  "voice": { "engine": "gemini", "voice": "Sulafat", "direction": "a warm university lecturer, unhurried, quietly delighted by the subject" },
  "music": { "prompt": "solo santoor and soft tanpura drone, 72 bpm, gentle, resolves at the end", "file": "audio/music.mp3", "gain_db": -17, "duck": true, "fade_out": 3 },
  "beats": [
    {
      "id": "b01",
      "vo": "Every January, the roofs of old Delhi fill with men who have been waiting all year for one afternoon of wind.",
      "vo_file": "audio/vo/b01.wav",     // written by audio.py
      "shots": [
        {
          "id": "b01s1", "dur": 4, "lane": "gen",
          "key": { "prompt": "wide shot over crowded rooftops at golden hour, dozens of paper kites against a hazy sky", "refs": [], "file": "keys/b01s1.png" },
          "motion": { "prompt": "camera glides slowly forward over the rooftops, kites drift and tug", "model": "motion", "file": "clips/b01s1.mp4" },
          "transition": "cut"
        },
        { "id": "b01s2", "dur": 3, "lane": "still", "move": "in",
          "key": { "prompt": "close on an old man's hands winding glass-coated thread onto a wooden spool", "refs": [] } },
        { "id": "b01s3", "dur": 4, "lane": "stock", "file": "stock/kites-1958.mp4", "in": 12.0, "audio_db": -22,
          "transition": "dissolve:0.6" },
        { "id": "b01s4", "dur": 3, "lane": "motion", "file": "motion/title.mp4", "note": "HyperFrames title card" }
      ]
    }
  ],
  "overlays": [ { "file": "motion/lower-third.mov", "at": 6.0, "dur": 4 } ]
}
```

- `transition` is on the **incoming** shot. It is `cut`, or `<name>:<seconds>`. The name is `dissolve`, `fadeblack`, `fadewhite`, or an ffmpeg xfade name such as `wipeleft`, `slideup` or `circleopen`. A dissolve overlaps the two shots around the cut point. Thus the running time does not change.
- `move` applies only to stills. Its default is `in`. Change it from shot to shot. A full film of push-ins feels mechanical.
- `audio_db` on a gen or stock shot keeps the sound of that clip, such as the Veo sound or the stock ambience, at that gain. If it is `null` or absent, the clip is muted.
- `in` is the in-point of the source in seconds, for stock and motion files.
- `key`: `prompt`, `refs` (ref names or `@<shot>`), `model`, and `file` / `alts`, which gen.py writes. If a `file` does not have the name `<shot>-<hash>.png`, a person put it there by hand. gen.py never replaces it without `--redo`.
- `motion` (gen shots): `prompt`, `model`, `last` (a shot ID or a file for the last frame), `audio` (true asks for the sound of the model), `refs` (only on models that accept them with a first frame), `request` (raw Runware fields for this one shot), and `file` / `req`, which gen.py writes. `req` records the source of the clip. Thus the tool can mark the clip as stale after an edit.
- `brand` is optional. The tools do not read it. It tells the agent which `brands/<brand>/README.md` to obey.

## Timing

The narration sets the time. For each beat:

`beat length = max(sum of its shots' planned dur, lead (first beat only) + VO length + gap)`

The shots of a beat stretch in proportion, and the last shot holds for `tail`. Thus the animatic, with the real narration, **is** the final timing. Generate video clips only after the owner approves the animatic. Ask the model for at least the stretched length of the shot. `timeline.py build` writes the final length of each shot in the `.otio`, and `status` shows what is still missing.

## Commands

```
uv run timeline.py status  <p>                       # per shot: key? clip? remaining cost
uv run timeline.py board   <p>                       # storyboard.jpg + storyboard.md
uv run timeline.py render  <p> --animatic [--scratch-vo] [--draft]
uv run timeline.py render  <p> --final
```

- `--scratch-vo` voices the beats that have no narration file with the free system voice (macOS `say`, or `espeak-ng` on Linux). Use it to time a draft before you pay for the voice. The animatic that the owner approves has the real voice.
- The animatic uses keyframes where they exist. Where they do not exist, it uses a text card (shot ID, prompt, VO line). Thus you can render the animatic before you make a single image.
- `--final` uses the generated clips. If a clip is missing, it uses the still and gives a warning. The critic fails a final cut that has a card in it.
- The render scales each shot to the canvas at `fps` (cover-crop, stills zoom-panned at 2x for smooth motion). It joins the shots with `xfade` and puts the overlays on top. It mixes the narration, the ducked music and the clip sound. Then it does two-pass `loudnorm` to `loudness` LUFS with a -1.5 dBTP ceiling. Normalized shots are cached by content hash. Thus a new render only does the shots that changed.

## OpenTimelineIO

`build/<mode>.otio` is the record of the assembly. It has the tracks V1 (shots, with dissolves as transitions), V2 (overlays), A1 (narration), A2 (music) and A3 (clip sound).

- `otiocat build/final.otio` shows it, and `otiostat` checks it.
- DaVinci Resolve imports it directly (File > Import > Timeline) for a grade or a finish by hand. `otioconvert -i build/final.otio -o final.fcpxml` gives it to Final Cut.
- video.json is the source of truth. `build` writes the .otio again. To change the edit, change video.json.

## Delivery

- `final.mp4` is H.264 High, yuv420p, AAC 192k, +faststart. It plays on all players.
- For messaging apps: `ffmpeg -i final.mp4 -vf scale=-2:720 -c:v libx264 -crf 26 -preset slow -c:a aac -b:a 128k -movflags +faststart final-720p.mp4`. One minute is usually less than 16 MB.
- For captions, resizes or other edits by hand, use the open-edit CLI (`npx @veedstudio/openedit-cli`) on `final.mp4`. This workflow makes no captions.
- The description of the video carries the `stock.py credits` block, and the credit line of the brand if the brand gives one.
