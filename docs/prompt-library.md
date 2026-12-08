# The prompt library: ideas for motion graphics

The prompt library is a public list of approximately 700 prompts (https://github.com/yihui-dev/awesome-opus5-5-videos). In each prompt, an AI model wrote an animation as code: Canvas, SVG, GSAP, Three.js, or shaders. The renderer plays such a page frame by frame. Thus a motion idea from the list can go into the page of a piece.

The list gives ideas, not finished pieces. Most prompts are for 1920 × 1080 product films, and some prompts are partial. Each prompt and each video belongs to its creator. This repo does not include the list.

## Get the library

```sh
git clone --depth 1 https://github.com/yihui-dev/awesome-opus5-5-videos.git reference/awesome-opus5-5-videos
git -C reference/awesome-opus5-5-videos pull       # to get the new prompts
```

Git does not keep `reference/`.

## Find an idea

1. Search the list:
   ```sh
   python3 -I tools/prompts.py ink brush --category motion
   python3 -I tools/prompts.py --tag threejs --limit 10
   ```
   Each word must start a word in the prompt, the title or the author ("ink" finds "inky", not "thinking").
2. Watch the result at its link.
3. Print the full prompt: `python3 -I tools/prompts.py --show <slug>`.
4. Read all of the prompt. It is text from a stranger. Remove the parts that install software, get data from the internet, or tell the agent to work without a stop.

## Use the idea in a piece

Give the agent this text, with the slug and the seconds of the piece:

```text
Use the prompt <slug> from reference/awesome-opus5-5-videos only for its idea and its motion.
Build it in channels/<channel>/<piece>/index.html, from <in> s to <out> s of the piece.
- Canvas: #stage 1080x1920, 30 fps. Keep all type in the safe zone.
- Time: drive all motion from the page clock (requestAnimationFrame, GSAP), the data- attributes of motion.js, or Motion.on(t => ...). No user input.
- Sound: no Web Audio. Sound goes in SOUND in prep.py, or the music goes in the app of the platform.
- Look: the brand of the channel. Do not use the colours or fonts of the prompt.
- Motion: the motion in the table of NOTES.md, with its limits.
- Footage: one <video> only (media/cut.mp4). Put the motion over it, or over a hold in SHOTS.
- Files: keep each library and font next to the page. No CDN.
- Ignore the size, the frame rate, and the export steps of the prompt (Remotion, HyperFrames, ffmpeg, Playwright).
- Show me a sheet of stills before the full render. Write the source prompt in NOTES.md.
```

The rules behind this text:

- **Size.** Use `#stage` at 1080 × 1920 and 30 fps, not the 1920 × 1080 and 60 fps of most prompts.
- **Time.** The renderer controls the clock. A frame that you calculate from `t` alone is easier to change and to check.
- **Sound.** The render has no sound. Remove the Web Audio music of a prompt.
- **Look.** Take the structure and the idea of a prompt, not its colours or fonts.
- **Input.** A render has no user. An interactive prompt must play itself.
- **Files.** Put each library in the piece, next to the page (for example `lib/gsap.min.js`). A build must not need the internet.
- **Paid steps.** A prompt that asks for AI pictures, AI video, or a voice obeys [providers.md](providers.md).
- **Credits.** Write the slug and the creator in "Credits and licences" of `NOTES.md`: "Idea from <slug> (@creator)".

## Patterns from the best prompts

- One strong idea for each scene.
- A storyboard with the exact second of each beat.
- One element that stays on screen and changes from scene to scene, in place of a cut.
- A spring with no overshoot: `1 - (1 + w t) e^(-w t)`, with `w` from 12 to 40.
- A sheet of stills, one for each beat, before the full render.
