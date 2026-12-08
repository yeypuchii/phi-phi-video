# phi-phi-video

**An open video editing studio for AI agents.** You (or your agent) write each video as code: an HTML page for the picture, the type and the motion, and a Python script for the cut and the sound. A headless browser renders the page frame by frame to an MP4.

phi-phi-video is the full setup that we use to make short social videos and product films with Claude Code. It gives you the folders, the tools, the templates and the motion library. It also gives a brand kit, a library for your own B-roll, and a film kit for explainer films. Agent skills tell an agent how to use all of it.

```sh
git clone https://github.com/yeypuchii/phi-phi-video.git && cd phi-phi-video
npm install                                   # the open-edit CLI (the renderer)
sh tools/doctor.sh                            # check the setup
sh channels/demo-reel/00-hello/build.sh       # build the example piece: out/00-hello.mp4
```

The example piece needs no footage and no API keys.

![Four frames of the example piece: a title, a subtitle, a card with a number, and the sign-off](docs/assets/hello-strip.jpg)

## What it does

| Part | What you get | Docs |
|---|---|---|
| **Pieces** | One folder for each video, with its clips, its page, its cut, its sound, its notes and its final file. `tools/new.sh` makes it from templates. | [docs/workflow.md](docs/workflow.md) |
| **Motion library** | `motion.js`: kinetic type, springs, wipes, iris opens, light sweeps, word-by-word subtitles. You write the motion as `data-` attributes in seconds. | [docs/motion.md](docs/motion.md) |
| **Channels and brands** | A channel is one account or outlet with its own look. A brand is a kit of type, colours, logo and safe zones. `studio` is the example brand. | [docs/channels.md](docs/channels.md), [docs/brands.md](docs/brands.md) |
| **Subtitles** | `cues.mjs` makes timed subtitle cues from a word-timed transcript. Each word lights when it is said. | [brands/studio/README.md](brands/studio/README.md) |
| **Cut and sound** | `prep.py` cuts the shots frame-exact into one video, mixes the sound, and masters it to -14 LUFS. | [docs/workflow.md](docs/workflow.md) |
| **Content bank** | A local library of your own B-roll. An agent writes a description of each clip. A local model gives search by words, by meaning and by look. | [docs/content-bank.md](docs/content-bank.md) |
| **Film kit** | Deterministic explainer films: scene parts (phone, browser, story cards, captions, end card), a synthesized score, narration takes, a claims check. | [docs/film-kit.md](docs/film-kit.md) |
| **Video studio skill** | An agent skill that makes a full film from a prompt: brief, script, storyboard, animatic, AI video, narration, music, assembly and a critic pass. | [docs/video-studio.md](docs/video-studio.md) |
| **Prompt library** | A search tool for a public library of motion-graphics prompts, to find ideas. | [docs/prompt-library.md](docs/prompt-library.md) |
| **Lessons** | What went wrong in real pieces, and the rule that we made from each problem. | [docs/lessons.md](docs/lessons.md) |

## How it works

```
footage/ ──► prep.py ──► media/cut.mp4 ──┐
                                         ├─► index.html + motion.js ──► openedit render ──► silent video ─┐
transcripts/ ──► cues.mjs ──► cues ──────┘                                                              ├─► out/<piece>.mp4
footage/ ──► prep.py ──► audio/mix.wav ──► audio/master.wav (-14 LUFS) ─────────────────────────────────┘
```

1. `prep.py` cuts all the shots into one file, `media/cut.mp4`. The page plays only this one video.
2. The page (`index.html`) draws the type and the motion over the video. `motion.js` sets each element from the clock of the renderer. Thus each frame is the same each time that you render it.
3. The open-edit CLI renders the page in headless Chromium, frame by frame. It renders again only the part that changed.
4. `build.sh` puts the mastered sound on the picture: `out/<piece>.mp4`.

## Requirements

| Tool | Version | For |
|---|---|---|
| Node.js | 20.18 or later | The renderer (`@veedstudio/openedit-cli`), `cues.mjs`, the film kit |
| Python | 3.10 or later | `prep.py`, the tools |
| ffmpeg and ffprobe | 6 or later (8 tested) | The cut, the sound, the encode |
| uv | any | The content bank and the video-studio tools (optional) |

We use macOS. Most of the tools also work on Linux. The content bank uses some macOS tools (`sips`, `pmset`). [docs/getting-started.md](docs/getting-started.md) gives the full setup.

Some steps use paid services: transcription (VEED, through the open-edit CLI), generated pictures and video (Runware or fal), and generated voices (ElevenLabs). Each one is optional. The rules tell the agent to give you the cost before each paid call. Read [docs/providers.md](docs/providers.md).

## Folder layout

```
phi-phi-video/
  README.md              this file
  CLAUDE.md              the rules for an agent in this repo (AGENTS.md and GEMINI.md load the same rules)
  docs/                  the documentation
  tools/                 new.sh, transcribe.sh, tidy.sh, doctor.sh, check.sh, bank.sh, fetch_commons.py, prompts.py
  template/              the files for each new piece: prep.py, build.sh, NOTES.md, motion.js
  channels/
    demo-reel/           an example channel with the studio brand
      channel.conf       brand=studio, where=Instagram Reel
      PROJECTS.md        the pieces of this channel and their status
      template/          index.html for each new piece of this channel
      00-hello/          the example piece (no footage)
    pov-montage/         an example channel with no brand: one hook line, music added in the app
  brands/studio/         the example brand: theme.css, fonts, logo, cues.mjs, theme.json
  content-bank/          your B-roll library (your media stays out of git)
  film-kit/              the film kit for explainer films
  .claude/               agent skills (video-studio, content-bank) and the film agent
  .agents/               the same skills for other agents
```

## Use it with an agent

The repo is made for agents. Open it in Claude Code (or another agent that reads `AGENTS.md`), and ask for a video:

> Make a new piece in demo-reel: a 20-second talk to camera with subtitles. The clips are in ~/Downloads/take1.mov.

The agent reads `CLAUDE.md` and starts the piece with `tools/new.sh`. It transcribes the clips and writes the cut and the page. Then it shows you a sheet of stills and builds the final file. [docs/agents.md](docs/agents.md) tells how the skills and the rules work.

## Contribute

We want contributions: new motion, new brands, new channel templates, Linux support, tests, and docs. Read [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues have the label `good first issue`.

## Credits

- The renderer and the media tools are the open-edit CLI by VEED (`@veedstudio/openedit-cli`, Apache-2.0). `npm install` installs it. It is not part of this repo.
- The fonts of the `studio` brand and of `pov-montage` are from Google Fonts, under the SIL Open Font License 1.1.
- The prompt library is a separate public repo (`yihui-dev/awesome-opus5-5-videos`). Each prompt belongs to its creator.

## Licence

MIT. Read [LICENSE](LICENSE).
