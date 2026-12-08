# Film kit

The film kit makes explainer films and product films from web pages.
A film is a web page that can paint any moment of itself on demand.
The kit opens that page in headless Chromium and takes a screenshot of each frame.
A Python script synthesizes the score.
ffmpeg encodes the published files, and a check runs before you publish them.

The same frame time always gives the same picture, and the same score script always gives the same sound.
Thus a render is deterministic and you can repeat it.

## Contents

- [What is in this folder](#what-is-in-this-folder)
- [Setup](#setup)
- [The page contract](#the-page-contract)
- [Make a film](#make-a-film)
- [The primitives](#the-primitives)
- [Change the brand](#change-the-brand)
- [Sound](#sound)
- [Render](#render)
- [Check](#check)
- [Share file](#share-file)
- [Narration](#narration)
- [Publish](#publish)
- [Rules](#rules)
- [Problems](#problems)

## What is in this folder

| Path | What it is |
|---|---|
| `render.ts` | Renders a film: stills, drafts, single files, or the full published bundle |
| `check.ts` | Checks a rendered film before you publish it |
| `audio.ts` | Runs the `audio.py` of a film in the venv and writes `soundtrack.wav` |
| `share.ts` | Encodes a small file for chat apps, at one loudness (-14 LUFS) |
| `narrate.ts`, `align.ts` | Narration takes and their word times, through the ElevenLabs CLI (paid) |
| `lib.ts` | Shared code: the static server, the browser, ffmpeg, budgets, narration helpers |
| `kit/` | The scene primitives (plain ES modules), `kit.css`, `fonts.css` and `sound.py` |
| `films/demo/` | A film of 10 seconds, made only from kit primitives, landscape and reel. It needs no API key |
| `films/kit-test/` | A page for stills only. It shows the primitives that the demo does not use, and tests the narration path of `sound.py` on a synthetic voice |
| `package.json` | The fonts (`@fontsource`, SIL Open Font License) and the tools (tsx, dotenv, playwright-core, TypeScript) |
| `requirements.txt` | numpy and scipy, pinned, for the score |
| `output/` | All renders, stills and soundtracks (ignored by git) |

Generated files never go into the source tree.
Frames go to a temp folder for each run, so two runs at the same time do not collide.
Renders, stills and soundtracks go to `output/<film>/`.
The one exception is narration: a take is source (refer to [Narration](#narration)).

## Setup

You need Node.js 20 or later, Python 3.10 or later, and ffmpeg with ffprobe.

1. Install the Node packages:

   ```
   cd film-kit
   npm install
   ```

2. Install a headless Chromium, if you do not have one:

   ```
   npx playwright-core install chromium-headless-shell
   ```

3. Make the audio venv. `audio.ts` also makes it on the first run.

   ```
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

4. Do a test of the setup. These commands need no API key.

   ```
   npx tsx render.ts --film demo --stills 0.6,2.6,4.6,9.5
   npx tsx render.ts --film demo --draft --workers 2
   ```

   The stills go to `output/demo/stills/`. The draft goes to `output/demo/demo-draft.mp4`.

5. Run the type check:

   ```
   npm run typecheck
   ```

### Environment variables

The tools read the shell environment first.
Then they read `.env` at the repository root, then `film-kit/.env`.
A value in the shell always wins. Never commit a `.env` file.

| Variable | Used by | What it does |
|---|---|---|
| `ELEVENLABS_API_KEY` | `narrate.ts`, `align.ts` | The key that the ElevenLabs CLI sends. Only paid narration needs it |
| `ELEVENLABS_CLI` | `narrate.ts`, `align.ts` | The path of the `elevenlabs` CLI. Default: `elevenlabs` on `PATH` |
| `ELEVENLABS_VOICE_ID` | `narrate.ts` | The default narrator voice, when `--voice` and `film.json` give none |
| `FFMPEG_PATH` | all | The path of ffmpeg. Default: Homebrew, then `PATH` |
| `FILM_CHROMIUM_PATH` | `render.ts`, `check.ts` | The path of a Chromium or chrome-headless-shell binary |
| `PLAYWRIGHT_BROWSERS_PATH` | `render.ts`, `check.ts` | The Playwright browser cache |
| `FILM_PYTHON` | `audio.ts` | The Python that makes the venv. Default: `python3` |
| `CLAIMS_ROOT` | `check.ts` | The folder that `claims.md` sources resolve against. Default: the film folder |

## The page contract

`render.ts` uses three globals of the page:

- `window.DUR`: the length of the film, in seconds.
- `window.render(t)`: paints the frame at `t` seconds. It must be deterministic: no clocks, no `Math.random()`, no CSS transitions or CSS animations.
- `window.__ready`: a promise. It resolves when the fonts are loaded, the DOM is built and frame 0 is painted.

Two globals are optional:

- `window.POSTER_T`: the time of the poster frame.
- `window.CHAPTERS`: the chapter list. `--bundle` writes it to `chapters.json`.

The query of the page gives the mode:

- `?reel` asks for the vertical layout (1080x1920).
- `&loop` asks for the loop end (the end card fades back to its ground).
- `v=<id>` names a variant (refer to [Render](#render)).

The `boot()` function of `kit/core.js` sets all of these globals.
`build` can be async, for example to fetch cues:

```js
import { boot, chaptersFrom, stage } from '../../kit/core.js';
let S;
function build() { const st = stage(); /* ...kit primitives... */ S = { st /* , ... */ }; }
function render(t) { /* call render(t, timings) of each primitive */ }
boot({ dur: 10, build, render, posterT: 4.95, chapters: () => chaptersFrom(CAPS, 10), brand: {} });
```

The tools serve `film-kit/` over HTTP, because Chromium does not load ES modules from `file://`.
A page at `films/<film>/index.html` links `../../kit/` and the fonts in `../../node_modules/`.

## Make a film

Make a folder `films/<film>/`. The film name has lower-case letters, digits and dashes.

| File | Required | What it holds |
|---|---|---|
| `index.html` | yes | Links `../../kit/fonts.css` and `../../kit/kit.css`, holds `<div id="stage"></div>`, and loads `main.js` as a module |
| `main.js` | yes | Imports the kit, builds the DOM once, and paints frame `t` |
| `audio.py` | no | The score, on `kit/sound.py`. Without it, the film is silent |
| `SCRIPT.md` | no | The storyboard: concept, a `## On-screen copy` table whose first column is `Time`, picture detail, sound |
| `claims.md` | no | A `\| Time \| Claim \| Source \|` table with one row for each beat. `check.ts` enforces it |
| `transcript.md` | for `--bundle` | The text transcript of the film. The bundle includes it |
| `film.json` | no | Settings for the tools: narration voice, claims gate, forbidden strings |
| `voice/` | no | Narration takes, with their requests, alignments and cues |
| `variants/` | no | One `<id>.json` for each variant of the film |

To start a film, copy `films/demo/` and change it.

### Meta tags in `index.html`

- `<meta name="film-canvas" content="1920x1080">` sets the canvas. The default is 1920x1080. Use `1080x1920` for a film that you make vertical.
- `<meta name="film-reel" content="1080x1920">` gives the bundle a reel.
- `<meta name="film-stills-only">` makes `render.ts` refuse all modes except `--stills`.

### `film.json`

```json
{
  "title": "My film",
  "narration": { "voiceId": "<your voice id>", "modelId": "eleven_v3", "languageCode": "en", "stability": 0.5, "similarityBoost": 0.8 },
  "claims": { "required": true, "root": "../../.." },
  "copy": { "forbid": ["—"] }
}
```

- `narration`: the voice and the model for `narrate.ts`.
- `claims.required`: when it is true, `check.ts` fails if `claims.md` is missing. The default is true when `claims.md` exists.
- `claims.root`: the folder that `file:line` sources resolve against, relative to the film folder. Point it at the source code of your product.
- `copy.forbid`: strings that must not occur in `SCRIPT.md`, `transcript.md`, `main.js` and the variant files. The default is the em-dash. Use `[]` to turn the check off.

## The primitives

Each primitive is a factory. It builds its DOM and returns an object.
Its `render(t, {...})` takes absolute times in seconds.

| Module | Primitives |
|---|---|
| `core.js` | `stage()` (the canvas, `#vis`, the reel and loop flags), `boot()`, `chaptersFrom()`, easing `E`, `P`, `spring`, `tf`, `op`, `rng`, `vnoise`, `mk`, `rectOf`, `reveal`, `pop`, `waveHTML`, `fmtClock` |
| `brand.js` | `BRAND`, `setBrand()`, the placeholder `wordmark({ corners })`, `noteIcon()`, `ICON` |
| `ground.js` | `paperGround()` (paper, grain, dusk wash), `hookCard()` (deep hook card: lines, then five bars fly into the wordmark), `deepCard()` |
| `captions.js` | `captions()` (eyebrow, headline with one italic accent word, body), `brandMark()`, `stepRail()`, `placeStamp()` ("Lisbon · 07:32"), `subtitles()` (burned-in narration captions) |
| `browser.js` | `browserCard()` (URL default `example.com / app`), `cardHead()`, `field()` (typed text with a caret), `chips()`, `pillButton()`, `confirmNote()`, `cursor()` (path and click rings) |
| `phone.js` | `phone()`: a generic chat phone with `voiceIn`, `voiceOut`, `textIn`, `textOut`, `template` (a message with buttons), chat scrolling, the recording bar with mic and rings, and the "recording audio…" header |
| `motion.js` | `camera()` (a pan across a wide world), `voiceNote()` (a voice note that flies in an arc), `floatWords()`, `sunGlow()`, `duskAt()` |
| `story.js` | `chapterCard()` (karaoke quote, people and places, next question, shrink into a library slot), `library()`, `book()` |
| `end.js` | `endCard()` (the deep ground, the mark, the tagline and the URL, the loop fade), `reelFramer()`, `END_HOLD` |
| `sound.py` | Instruments and UI sounds, `Score` buses, `master()`, and the narration helpers `put_voice()` and `duck()` |

`films/demo/main.js` is the worked example of most primitives.
`films/kit-test/main.js` shows the rest: `subtitles()`, `cardHead()`, `confirmNote()`, `deepCard()`, the phone's `voiceIn`, `textIn` and `textOut`, and a `chapterCard` with aligned `wordTimes`.

### Main options

| Primitive | Options |
|---|---|
| `captions(st, caps, { centerY, top })` | `caps`: `[{ n, eb, h, s, a, b, ebText, chapter, rail }]`. The block shows from `a` to `b` |
| `subtitles(parent, cues, { bottom, size, dark, width })` | `cues` from `align.ts`: `[{ a, b, words: [{ w, a }] }]`, or `[{ a, b, text }]` |
| `browserCard(parent, { x, y, w, h, url })` | `render(t, { inAt, fadeAt })` returns the opacity |
| `phone(parent, { x, y, contact, status, clock, avatar, date })` | Add bubbles, call `done()` once, then `render(t, { recs, typing })` |
| `chapterCard(parent, { title, quote, tags, next, ... })` | `render(t, { a, playAt, playDur, wordTimes, outAt, shrink, pace })` |
| `library(parent, { items, who, count, ... })` | `render(t, { a, gatherAt, outAt, pace })` |
| `book(parent, { title, subtitle })` | `render(t, { closeAt, end, frame, pace })`, `centre(t, ...)` |
| `endCard(st, { w, cx, cy, tagline, url })` | `render(t, { a, from, frame, pace })`. `tagline` and `url` default to `BRAND` |
| `hookCard(st, { lines, at, out, flyTo })` | `lines: [{ html, top, cls }]`. `flyTo` gives the rects of the wordmark bars |

### Layout rules

- **Reel frames.** Lay out a scene once, in landscape coordinates inside `st.vis`. In `?reel`, `reelFramer(st, SHOTS, CUTS)` moves `#vis` for each scene. A shot puts the landscape point `cx, cy` at the screen point `X, Y` at scale `s`. In landscape, the framer does nothing. Captions, chrome, the hook and the end card are outside `#vis` and lay themselves out for the orientation. Keep the reel inside the safe zone of short-video apps: clear of the top 220 px, the bottom 380 px and the buttons at the right.
- **Pace.** `chapterCard`, `library`, `book` and `endCard` take `pace` (default 1). Below 1, their fixed motion plays faster, for a short cut. The end card then needs `END_HOLD * pace` seconds, with the loop fade. All library cards are inside the book at `gatherAt + .95 * pace`. Do not close the book before that time.
- **Measure at identity.** Cursor targets, the `done()` of the phone and the `flyTo` of the hook read the layout during `build()`, before any transform.
- **Z-order.** The ground of the end card is inside `#vis`, under the captions and the chrome. Fade out the captions, the rail and the wordmark before the ground spreads.

## Change the brand

The brand has a name, a tagline, a URL, two fonts and a set of colours.
The default brand is in `BRAND` in `kit/brand.js`.
`boot()` writes the colours and the fonts as CSS custom properties on `:root`.
`kit.css` and the primitives use only these properties.

To change the brand of one film, pass `brand` to `boot()`:

```js
boot({
  dur: DUR, build, render,
  brand: {
    name: 'acme', tagline: 'Short films, made right.', url: 'acme.example',
    fonts: { sans: 'Inter', display: 'Fraunces' },
    colors: { accent: '#2F6FEB', accent2: '#7FA8F5', deep: '#0F1B33', deepHi: '#1C2C4F', deepLo: '#09111F' },
  },
});
```

To change the default brand of every film, edit `BRAND` in `kit/brand.js` and the `:root` block of `kit/kit.css`.
Keep the two in agreement.

The colour roles:

| Property | Role |
|---|---|
| `--paper`, `--paper-hi`, `--paper-lo` | The ground of the body scenes and its gradient |
| `--surface`, `--line` | Cards, and thin borders |
| `--ink`, `--ink2`, `--mute` | Body text, secondary text, quiet labels |
| `--deep`, `--deep-hi`, `--deep-lo`, `--on-deep` | The dark brand ground (hook, end card, book cover), headlines, and text on the deep ground |
| `--accent`, `--accent2` | The accent word, ticks, bars and the cursor ring |
| `--chat-bg`, `--chat-in`, `--chat-out`, `--chat-bar`, `--chat-action`, `--tick`, `--link` | The chat phone |
| `--font-sans`, `--font-display` | The two faces |

To use other fonts:

1. Add the `@fontsource` packages to `package.json` and run `npm install`.
2. Import their CSS files in `kit/fonts.css`.
3. Name the families in `BRAND.fonts`, or in the `brand` of the film.

To use your own logo, replace `wordmark()` in `kit/brand.js`.
Keep its return shape `{ svg, gL, gB, gC, bars, w, h }`.
The hook flies its bars into `bars`, the end card animates `bars`, and the book puts the mark on its cover.
`gL` holds the letters, `gB` the bars and `gC` the corners.

## Sound

`kit/sound.py` has the instruments and the UI sounds as functions:

- Instruments: `santoor`, `tanpura`, `pad`, `bass`, `bell`, `flute`.
- UI sounds: `pop`, `click`, `tick`, `whoosh`, `swell`, `thud`, `paper`.

`Score(dur)` has six stereo buses: `MUS`, `SFX`, `DRONE`, `LOW`, `LEAD` and `VOX`. Use `put()` to place a sound on a bus.
The helpers `drone()`, `chords()` and `arpeggio()` make the beds.
`master(score, drone=, low=, mus=, build=)` applies the master chain, and `write(mix)` writes `soundtrack.wav`.
All random draws come from one generator with seed 7.
Thus the same calls in the same order give the same file.

```python
import sound as S
sc = S.Score(10.0)
sc.put('MUS', S.santoor(S.NT['D5']), 1.2, 0.12, pan=0.2)
S.write(S.master(sc))
```

For narration:

- `load()` reads any audio file through ffmpeg (48 kHz, stereo).
- `put_voice()` puts a take on `VOX`.
- `duck()` returns a gain curve. `master(..., duck_curve=)` multiplies the music and the effects by it, and adds the voice dry on top.

The default duck lowers the music by 10 dB when the voice level is above 0.01.
The attack is 60 ms and the release is 450 ms.
`films/kit-test/audio.py` measures the duck on a synthetic voice, with no API call.
It writes `output/kit-test/duck.json` and `duck.png`.

The last measurement:

- The median duck during speech is -9.96 dB.
- The music gets to -9 dB in 0.14 s.
- The music comes back to within 1 dB in 1.05 s.
- In a pause of 300 ms, the music comes back to -4.9 dB.

`audio.ts` runs `films/<film>/audio.py` in the venv.
`kit/` is on `PYTHONPATH`, and `output/<film>/` is the working directory.
The environment also gives `FFMPEG`, `FILM_DIR` (the film folder) and `FILM_VARIANT`.
`render.ts` builds the soundtrack again when `audio.py` or `sound.py` is newer than it.

## Render

```
npx tsx render.ts --film <film> [--reel] [--loop] [--fps 30|60] [--draft]
     [--stills 2,7.5,13] [--from s --to s] [--workers N] [--mute] [--out f.mp4]
     [--compare f.mp4] [--bundle] [--variant <id>] [--keep]
```

| Flag | Result |
|---|---|
| (none) | `output/<film>/<film>.mp4`: the 60 fps master, with sound when the film has `audio.py` |
| `--fps 30` | `<film>-web.mp4`: the web file with sound |
| `--loop` | `<film>-loop.mp4`: 30 fps, muted, the page in its `&loop` mode |
| `--reel` | `<film>-reel.mp4`: 30 fps, the page in its `?reel` mode |
| `--draft` | `<film>-draft.mp4`: 15 fps at half size (960x540), for quick reviews |
| `--from`, `--to` | Renders only that window of time |
| `--stills T,...` | One PNG for each time, in `output/<film>/stills[-reel][-loop][-draft]/` |
| `--compare M` | With `--stills`: pulls the same times out of `M` and writes a sheet (ours, theirs, difference x4) with PSNR |
| `--bundle` | The full published set in `output/<film>/bundle/` (refer to [Publish](#publish)) |
| `--variant <id>` | One version of the film: the page gets `v=<id>`, `audio.py` gets `FILM_VARIANT=<id>`, and all files go to `output/<film>/<id>/` |
| `--workers N` | The number of browsers (default 3). On a machine with 16 GB of memory, use 2 |
| `--keep` | Keeps the frames in their temp folder |

A variant id has lower-case letters, digits and dashes.
It must not contain "reel" or "loop", because `core.js` looks for those words in the query.

Frames are JPEG at quality 95.
The encode is libx264, preset slow, yuv420p, `+faststart`, AAC 160k.
The CRF of each file: master 16, web 21, loop 22, 720p loop 23, reel and draft 21.

**Size budgets** (MiB, `BUDGETS` in `lib.ts`): web file 10 MiB, loop 8 MiB, 720p loop 3 MiB, share file 16 MiB.
When a file is over its budget, the encode increases the CRF by one step at a time (to 30 at most) and tells you.

Stills are the main review tool. Render stills at the key times of each beat and look at each one before you render video.

## Check

```
npx tsx check.ts <film> [--variant <id>]
```

The check reads `output/<film>/bundle/` and the film folder.
It reports PASS, WARN or FAIL for each item, and exits 1 on any FAIL.

- **Duration:** each video is within one frame (plus 50 ms) of `window.DUR`.
- **Size:** each file is inside its budget.
- **Sound:** the master, the web file and the reel have audio. The loops are muted. A peak above -0.3 dB fails. A mean outside -19 to -12 dB is a warning.
- **Loop seam:** the last frame of each loop against the first (grey 64x36 mean difference). Above 3 is a warning, above 8 fails.
- **Copy:** none of the forbidden strings in `SCRIPT.md`, `transcript.md`, `main.js` or the variant file.
- **Claims:** each time in the "On-screen copy" table of `SCRIPT.md` has a `claims.md` row with a source. Each `file:line` that a source names exists under the claims root, and the line is inside the file.
- **Bundle:** the poster, `chapters.json` and `transcript.md` exist.
- **Share file:** when `share.ts` wrote it, its frame, size and loudness.

With `--variant <id>`, the check reads `output/<film>/<id>/`.
It needs `<film>-web.mp4`, and it checks the master when it exists.

### Claims

A claims ledger is optional. Use it for a product film, where each line on screen must be true.

```
| Time | Claim | Source |
|---|---|---|
| 0:01.2 | The form asks "Who is speaking?" | src/app/onboarding/Form.tsx:87 |
```

The Time column must match the Time column of the "On-screen copy" table in `SCRIPT.md`.
The Source column can hold more than one `file:line`, or a dated note of a read from a live system.
Set the root of the sources with `claims.root` in `film.json`, or with `CLAIMS_ROOT`.

## Share file

```
npx tsx share.ts --film <film> [--variant <id>] [--out <file.mp4>] [--sound-only]
```

`share.ts` encodes a small file for chat apps: a short side of 720, 30 fps, H.264 High 4.0, BT.709, AAC 160k.
It reads the master and `soundtrack.wav`, and writes `output/<film>/[<id>/]<film>-share.mp4`.

The sound of every share file is at -14 LUFS (within 0.5 LU), with a true peak at or below -1 dBTP.
One gain brings the soundtrack to -14 LUFS, and a lookahead limiter holds the peaks at -1.5 dBFS.
The tool measures the file again after the limiter and corrects the gain once.

`--sound-only` keeps the picture of the file that is already at the output path and replaces only its sound.
Use it on an approved file, because a new encode of the same master is not bit-identical.

## Narration

Narration is optional. It uses the ElevenLabs CLI (`elevenlabs`), and each take costs credits.

```
npx tsx narrate.ts --film <film> --text "..." [--voice <voice id>] [--model eleven_v3] [--lang en]
     [--trailing "[long pause]"] [--name take] [--seed N] (--dry-run | --spend)
npx tsx align.ts --film <film> --audio <take> --text "..." [--offset s] (--dry-run | --spend)
npx tsx align.ts --film <film> --from <alignment.json> [--offset s] [--max-chars 42]
```

- **The voice.** `narrate.ts` takes the voice from `--voice`, then `narration.voiceId` in `film.json`, then `ELEVENLABS_VOICE_ID`. The model is `--model`, then `narration.modelId`, then `eleven_v3`. The settings are stability 0.5 and similarity boost 0.8, unless `film.json` sets other values.
- **Dry run.** `--dry-run` prints the exact CLI call and runs the CLI's own `--dry-run`. The CLI validates the request locally and sends nothing. A dry run costs nothing and writes nothing.
- **Spend.** `--spend` generates the take and prints the character usage before and after.
- **Cache.** A take goes to `voice/<name>-<hash>.mp3`, with a `.json` of its request. The hash covers the text and every parameter. The tool never pays for a cached take again.
- **End tag.** `--trailing` sends one tag after the text that the voice does not speak, for example `[long pause]`. A v3 take often ends inside its last word, and the tag lets the voice finish it.
- **Takes are source.** Text to speech is not deterministic. A person listens to the takes and approves one. That take ships. Commit the approved takes with the film. Delete the rejected takes and their `.json`, `.align.json` and `.cues.json` files before you commit.
- **Alignment.** `align.ts` writes `<take>.align.json` and `<take>.cues.json` (the cue list for `subtitles()`), in film seconds. The take starts at `--offset`. Each sentence (`. ! ?` and the danda) is one line. A sentence longer than `--max-chars` becomes the fewest, most even lines.
- **Offline cues.** `--from` makes cues again from an alignment on disk, offline and free. `films/kit-test/voice/` has two hand-made alignments in the shape of the CLI output.

Before each paid call, tell the person who pays the model, the voice and the number of characters.
Stop and report before one take passes 20 generations.

## Publish

1. Each beat has a `claims.md` row (when the film has claims), and `check.ts` passes.
2. A person approves the storyboard, the stills and every line of copy. A person who speaks the language approves each translated line. Machine translation is never final.
3. Render the bundle:

   ```
   npx tsx render.ts --film <film> --bundle --workers 2
   npx tsx check.ts <film>
   ```

   The bundle in `output/<film>/bundle/` holds:
   - `<film>.mp4`: the 60 fps master, with sound.
   - `<film>-web.mp4`: 30 fps, with sound.
   - `<film>-loop.mp4`: 30 fps, muted, the `&loop` mode.
   - `<film>-loop-720.mp4`: the loop with a short side of 720.
   - `<film>-reel.mp4`: when the page has `film-reel`.
   - `<film>-poster.jpg`: the frame at `window.POSTER_T`.
   - `chapters.json` and `transcript.md`.

4. Copy the bundle to the place that serves it (your site, a CDN, a store).
5. For chat apps, also run `share.ts`.

## Rules

- Show only what the product does today. For a product film, copy all product text on screen from the product, and give each beat a source in `claims.md`.
- Use fictional people, or real people who gave their consent.
- Never synthesize or clone the voice of a real person without the consent of that person.
- Use only fonts, music and pictures that you have the right to use.
- `kit/` is shared. A change in `kit/` changes every film. After a kit change, render stills of each film that uses the changed part.
- Use one name for each class in `kit.css`. The classes are global, so a class of one primitive must not share a name with a modifier of another primitive.

## Problems

**ffmpeg not found.**
The tools look for ffmpeg at `FFMPEG_PATH`, then `/opt/homebrew/bin/ffmpeg`, then `/usr/local/bin/ffmpeg`, then `PATH`.
They look for ffprobe next to ffmpeg, then on `PATH`.
Install ffmpeg (`brew install ffmpeg` or `apt install ffmpeg`), or set `FFMPEG_PATH`.

**Chromium: "Executable doesn't exist".**
`playwright-core` pins one Chromium revision.
When that revision is not installed, `lib.ts` uses the newest `chromium_headless_shell-*` in the Playwright cache (`PLAYWRIGHT_BROWSERS_PATH`, or the default cache of your system).
Install one with `npx playwright-core install chromium-headless-shell`, or set `FILM_CHROMIUM_PATH` to a Chromium binary.

**`window.__ready did not resolve in 60 s`.**
A font did not load, or `build()` threw an error.
Run the stills command and read the `ERR` lines.
Make sure that `npm install` ran in `film-kit/`, so the fonts are in `node_modules/@fontsource/`.

**A still shows the old layout.**
The tool writes stills over the old files for each time, but it never deletes old files.
Delete `output/<film>/stills/` before you make a new review set.

**The venv does not install.**
The pinned numpy and scipy need wheels for your Python version.
Set `FILM_PYTHON` to a Python version that has these wheels.
Then delete `.venv/` and run `audio.ts` again.

**Subtitles in the wrong face.**
The subtitle font starts with the sans face of the brand.
For other scripts, it falls back to the Noto Sans face of each script.
A Latin line stays in the brand face, and a Devanagari line gets Noto Sans Devanagari.
To add a script, add its Noto Sans package to these places:

- `package.json`, then run `npm install`.
- `kit/fonts.css`.
- `SCRIPT_FONTS` in `kit/core.js`.
- `--scripts` in `kit/kit.css`.

**The machine is slow or out of memory.**
Run one render at a time.
Use `--workers 2` or `--workers 1`, and use `--draft` and `--stills` while you work.
