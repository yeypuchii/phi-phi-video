# studio: the example brand

`studio` is the example brand of phi-phi-video. It shows how a brand kit works: one CSS file, local fonts, a logo, and a cue tool. Copy this folder to make your own brand. `docs/brands.md` gives the steps.

The look:

- Light type on footage, with a soft dark shade below it.
- DM Sans for a person who talks. Cormorant italic for a quoted voice. Playfair for lines on the picture.
- One coral accent word in each frame at most.
- The logo on a dark end card.

## Contents

| Path | What it is |
|---|---|
| `web/` | The files that a piece uses. `tools/new.sh` copies this folder into each piece as `brand/`. |
| `web/theme.css` | The fonts, the colours, each text style, and the calm motion |
| `web/fonts/` | The fonts as `woff2` files, with their licences (`OFL-*.txt`) |
| `web/logo/` | The logo: `logo-light.svg` for dark grounds, `logo-dark.svg` for paper |
| `web/grain.png` | The fine grain on the cards |
| `cues.mjs` | Makes subtitle cues from a word-timed transcript |
| `theme.json` | The same values as the CSS, for tools that are not a web page |

## Start a piece with this brand

A channel selects its brand in `channel.conf` (`brand=studio`). Then `tools/new.sh` copies `web/` into the piece.

```sh
sh tools/new.sh demo-reel my-first-piece --kind "talk to camera with subtitles"
node brands/studio/cues.mjs channels/demo-reel/01-my-first-piece/transcripts/<clip>.json
node brands/studio/cues.mjs channels/demo-reel/01-my-first-piece/transcripts/<clip>.json --style voice --who "Name"
```

Run these commands from the top folder of the repo. Paste the cues into `#stage` of `index.html`. Read each cue against the audio, because a transcript can be incorrect.

The canvas is one class on `#stage`:

| Class | Size | Use |
|---|---|---|
| `studio--reel` | 1080 × 1920 | Reels, Stories, Shorts |
| `studio--feed` | 1080 × 1350 | Feed video (4:5) |
| `studio--film` | 1920 × 1080 | YouTube, a site, pitch films |

## The kinds of text

| Kind | When | Class |
|---|---|---|
| Subtitle | A person talks to camera or over the picture | `.pp-subtitle` |
| Quoted voice | An interview, a voice note, or a call. The words are in the language of the speaker. A translation is below. | `.pp-voice` with `__who`, `__said`, `__english` |
| Lines | Words on the picture that nobody says: a hook, a story beat, a title | `.pp-lines` |
| Lines that a person said | A quoted line set as text | `.pp-lines.pp-lines--said` |
| Name tag | The name of the person on screen, one time, for approximately 3 s | `.pp-name` |
| Title card | An opener or a chapter break, with no footage | `.pp-card` or `.pp-card--paper`, with `.pp-box` |
| Sign-off | The last card of a piece | `.pp-signoff` |

## Subtitles

- **Position.** Put subtitles at the bottom of the type area. On 9:16, that is y 1238, the bottom of the ad safe zone.
- **Length.** Use two lines at most. Use approximately 32 characters for each line on 9:16 and 4:5, and 44 on 16:9.
- **Time.** Show a cue from its first word to its last word plus 0.25 s. Show it for 0.8 s minimum and 4.5 s maximum. Do not show two cues at the same time.
- **Breaks.** Break at the end of a sentence, at a silence, or at a comma when the cue is full. Do not break a name, or a number and its unit.
- **Words.** Write the words as the person said them. Put a translation in the translation line, not in place of the words.
- **Punctuation.** Use sentence case. Do not put a full stop at the end of a cue. Keep `?`, `!` and `…`.

`cues.mjs` does the time, the breaks and the punctuation. It does not translate, and it does not correct an incorrect transcript.

## Colour over footage

- The type is `#F4F1EC`. Below it is a dark shade: a scrim on the lower part of the frame (`.pp-scrim`), a soft pool behind each block of type, and a halo on the letters.
- Over a white shirt or a bright sky, increase the shade: `style="--pp-shade:.65"`.
- Do not put a box, a pill or an outline behind or around the words.
- Use the accent colour on one word in each frame at most.

## The logo

Use the logo from its file in `web/logo/`. Do not type the brand name in a font. Put the logo on the sign-off card, not as a watermark on the full piece.

## Motion

The brand does not set the motion. Each piece sets its motion in `NOTES.md`. The default is the expressive motion of `motion.js` (`docs/motion.md`). The calm motion is in the CSS: `.pp-cue`, `.pp-rise`, and `cues.mjs --motion calm`.
