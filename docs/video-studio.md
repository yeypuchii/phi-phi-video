# The video-studio skill

> **Prices change.** All model names and prices in this document and in `tools/prices.json` were correct on the date in that file. Providers change them often. Before each paid call, compare the price with the provider page. If the price moved, update the row in `prices.json` with its source and date.

## What it does

The video-studio skill makes a finished film from a prompt. An agent (Claude Code or a similar agent) runs it. The agent writes the brief and the script. It makes the pictures, the voice and the music, assembles the film and does a check on the result. A person (the owner) approves each step that costs money.

Use it for generated films: pitch films, explainers, story films and AI-video pieces.

Do not use it for these jobs:

- A short social piece from real footage (a Reel, a Short, a talk-to-camera edit). Use the piece workflow: `sh tools/new.sh <channel> <slug>` and the open-edit CLI (`npx @veedstudio/openedit-cli`).
- A product or UI film that must render the same frames each time. Use the film kit (`film-kit/README.md`). The skill can also use the film kit as one of its motion lanes.

The skill is in `.claude/skills/video-studio/`. `SKILL.md` holds the instructions for the agent. The `references/` folder holds the details of each step.

## Start a film

1. Install [uv](https://docs.astral.sh/uv/) and ffmpeg.
2. Copy `.env.example` to `.env` in the repo root. Add the keys for the providers that you want to use.
3. Run the doctor from the repo root:

   ```sh
   uv run .claude/skills/video-studio/tools/doctor.py
   ```

4. Read each line. A FAIL stops all films. A WARN stops only one lane, and the line names that lane.
5. Ask the agent for a film, for example: "Make a 60-second explainer about how paper kites fly, 16:9, painted style."

The skill keeps each film in `output/videos/<slug>/` at the repo root. Git ignores this folder.

## The steps

A ★ marks a gate. At a gate, the agent shows the result and asks one precise question. It continues only after the owner approves.

| # | Step | Result | Cost |
|---|---|---|---|
| 1 | Brief ★ | `brief.md`: subject, aspect ratio, length, style, inferences, budget | free |
| 2 | Script ★ | narration beats in `video.json`, checked by `lint.py` | free |
| 3 | Storyboard ★ | shots, lanes and prompts; `storyboard.jpg` and `storyboard.md` | free |
| 4 | Voice | auditions, then narration for each beat | cents |
| 5 | References | one image sheet for each recurring character or place | cents |
| 6 | Keyframes | one image for each generated or still shot | cents for each image |
| 7 | Motion and stock | motion-graphics renders and Creative Commons clips | free |
| 8 | Animatic ★ | the full film with stills, real voice, music and exact timing | music: cents |
| 9 | Generate video | AI video clips for the `gen` shots only | dollars |
| 10 | Final and critic ★ | `final.mp4` and a critic report with contact sheets | free, or cents |
| 11 | Deliver | paths, spend total, stock credits | free |

The most important rule: **video generation starts only after the owner approves the animatic.** The animatic is cheap. It has the real voice, the real timing and the music. Thus the owner can change the film before the expensive step.

A free draft is always possible. `timeline.py render <p> --animatic --scratch-vo` voices the script with the system voice (macOS `say` or `espeak-ng`). It puts text cards where pictures are missing.

## The lanes

Each shot has one lane. The agent chooses the cheapest lane that serves the shot.

| Lane | Use for | Tool | Cost |
|---|---|---|---|
| `still` | painted moments, montage, pictures without motion | a keyframe with a Ken Burns move | one image |
| `gen` | real-world motion: people, places, weather, camera travel | a keyframe, then image-to-video (Seedance or Veo through Runware) | image + video seconds |
| `motion` | type, UI, charts, maps, diagrams, titles, end cards | the film kit, HyperFrames, Manim or Revideo | free (local render) |
| `stock` | real footage: archive film, real places, nature | `stock.py` (YouTube CC BY, Internet Archive public domain) | free, attribution owed |

Motion renderers:

- **Film kit** (`film-kit/`): exact product UI and web pages, rendered frame by frame. Read `film-kit/README.md`.
- **HyperFrames**: anything that HTML can draw. This is the default motion renderer.
- **Manim**: exact diagrams and mathematics.
- **Revideo**: code-driven canvas animation with the Motion Canvas API. The template is in `templates/revideo/`.

## The tools

All tools are in `.claude/skills/video-studio/tools/`. Run them with `uv run <tool>.py`. Each tool declares its Python dependencies in its script header, and uv installs them.

| Tool | Does | Python dependencies |
|---|---|---|
| `doctor.py` | checks the machine, the keys and the ElevenLabs credits | none |
| `lint.py` | checks the narration for machine cadence and the word budget | none |
| `audio.py` | narration, auditions, music, sound effects, voice lists | httpx |
| `gen.py` | reference sheets, keyframes, video clips, job recovery | httpx |
| `stock.py` | Creative Commons search and licence-checked download | httpx |
| `timeline.py` | status, storyboard, OpenTimelineIO build, ffmpeg render | opentimelineio, pillow |
| `critic.py` | format, loudness, black, freeze, silence, transcript, sync, Gemini review | httpx, pillow |

## Money

- The owner sets `budget_usd` in `video.json` before the first paid call.
- Each paid tool checks the budget before the call. It refuses a call that goes over the budget, unless you give `--allow-over`.
- Each paid tool writes a row to `spend.jsonl` in the project. An async video job writes its row when it is submitted. Thus `gen.py recover` can get a job if the process stops.
- The tools cache each generation by the hash of its request. A second run of the same request costs nothing. Only `--redo` pays again.

Typical prices (check them before you use them):

| Item | Price |
|---|---|
| Keyframe, default model | about $0.05 for each image |
| Video, Seedance 2.5 720p | about $0.23 for each second |
| Video, Veo 3.1 Lite 720p | about $0.03 for each second |
| Narration, Gemini TTS | about $0.014 for each minute |
| Music, ElevenLabs | about $0.20 for each minute |
| Critic transcript, ElevenLabs Scribe | about $0.07 for each minute |

## Environment variables

The tools read each variable from the shell first, then from `<repo root>/.env`. Never commit `.env`.

| Variable | Needed for | Required |
|---|---|---|
| `RUNWARE_API_KEY` | reference images, keyframes, AI video (`gen.py`) | for the `still` and `gen` lanes |
| `GEMINI_API_KEY` | Gemini TTS narration and auditions, `critic.py --gemini` | for Gemini narration |
| `ELEVENLABS_API_KEY` | ElevenLabs narration, music, sound effects, the critic transcript | for music and ElevenLabs narration |
| `GOOGLE_GENERATIVE_AI_API_KEY`, `GOOGLE_API_KEY` | other names for the Gemini key | no |
| `PHI_PHI_ROOT` | the repo root, if the tools cannot find it | no |
| `VIDEO_STUDIO_PROJECTS` | a different folder for projects | no |

The tools find the repo root in this sequence:

1. `PHI_PHI_ROOT`, if it is set.
2. The nearest folder above the skill that holds a `package.json` with the name `phi-phi-video`, or a `.git` folder.
3. The folder three levels above the skill.

Without any key, you can still write and lint a script, make a storyboard, and render a draft animatic with the system voice.

## Rules that the skill obeys

- **Budget first.** No paid call before the owner agrees the budget.
- **Animatic before video.** No video spend before the owner approves the animatic.
- **Look before you claim.** The agent opens each image and contact sheet before it says that a result is correct.
- **Licences.** Real footage comes only through `stock.py`, which refuses NC, ND and unknown licences and records the attribution.
- **Privacy.** No private names, phone numbers or addresses go into a prompt.
- **Consent.** The skill never synthesizes or clones the voice of a real person without that person's consent. It never shows an AI version of a real person who speaks on camera without that person's consent. It never sends a photo of a real private person to a model without consent.

## Narration register

The default register is a university lecturer who explains a subject that they love. The sentences are full and give reasons. There is one number in each beat at most. There are no runs of short fragments and no advert phrases. `lint.py` checks this register.

This is a style default. A brief or a brand can ask for a different register. Then the agent adjusts the script and tells the owner which lint warnings stay.

## Brands

A project can name a brand. Then the agent reads `brands/<brand>/README.md` and obeys it at each step: type, colours, voice, music, end card, words to use and words to avoid. The brand rules win over the style defaults of the skill. `brands/studio/` is the example brand.

## Outputs

| File | Contents |
|---|---|
| `brief.md` | the brief and the inferences |
| `video.json` | the full plan: format, style, refs, beats, shots, voice, music |
| `spend.jsonl` | one row for each paid call |
| `storyboard.jpg`, `storyboard.md` | the storyboard |
| `animatic.mp4` | the animatic |
| `final.mp4` | the finished film (H.264, AAC, -14 LUFS) |
| `build/final.otio` | the OpenTimelineIO timeline. DaVinci Resolve and Final Cut can open it. |
| `critic/<video>/report.md` | the critic report and the contact sheets |
| `stock/LICENSES.md` | the licence and attribution of each stock clip |

The skill makes no captions. For captions or resizes, use the open-edit CLI on `final.mp4`.
