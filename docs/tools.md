# Tools

Run each tool from the top folder of the repo.

## Our scripts

| Command | Function |
|---|---|
| `sh tools/setup.sh` | One-time setup: copies the `open-edit` skill from the CLI package, and makes `.env` from `.env.example` |
| `sh tools/doctor.sh` | Checks the requirements: Node.js, Python, ffmpeg, the CLI, the keys |
| `sh tools/check.sh` | The checks of CI: shell syntax, Python syntax, JavaScript syntax, a test of `cues.mjs`, a test of `new.sh`, and a scan for secrets and private paths |
| `sh tools/new.sh <channel> <slug> [date] [NN] --kind "…" [--motion "…"]` | Makes `channels/<channel>/<NN>-<slug>/` from the templates, writes the kind and the motion in `NOTES.md`, and adds the row to `PROJECTS.md` |
| `sh tools/transcribe.sh channels/<channel>/<piece> [clip ...]` | Transcribes the clips in `footage/` and moves each transcript to `transcripts/<clip>.json` |
| `sh tools/tidy.sh channels/<channel>/<piece> [--yes]` | Lists (or deletes) the render caches, the silent renders, `qa/`, `media/cut.mp4`, `audio/mix.wav` and `audio/master.wav` |
| `python3 -I tools/fetch_commons.py channels/<channel>/<piece> "File:Name.webm" ...` | Downloads Wikimedia Commons files to `footage/` and writes their licences to `footage/credits.json` |
| `python3 -I tools/prompts.py [word ...] [--category c] [--tag t]` | Searches the prompt library for motion ideas. `--show <slug>` prints one prompt |
| `sh tools/bank.sh <command>` | The content bank ([content-bank.md](content-bank.md)) |
| `node brands/<brand>/cues.mjs <transcript.json> [options]` | Subtitle cues from a transcript. `--help` gives the options |
| `python3 -I channels/<channel>/<piece>/prep.py [--picture \| --sound \| --duration]` | Makes `media/cut.mp4` and `audio/master.wav`, only the parts that are out of date |
| `sh channels/<channel>/<piece>/build.sh [--from s --to s]` | The full build: prep, render, sound |

## The open-edit CLI

The open-edit CLI by VEED is the renderer and the media toolkit. `npm install` installs it. Run each command as `npx openedit <command>`. Add `--help` to a command to see its flags. The `open-edit` skill (`.claude/skills/open-edit/`, from `tools/setup.sh`) tells an agent how to use each one.

The skill puts each piece in `runs/<key>/`. In this repo, the piece folder is `channels/<channel>/<piece>/`. Give each command the path of the piece.

| Command | Use |
|---|---|
| `render` | The page to video. `--stills` and `--sheet` for stills. `--from` and `--to` for one part |
| `frames` | Stills from a clip at the times that you give. Always give `--out` |
| `transcribe` | Word times (a paid service). Use `tools/transcribe.sh` |
| `speech-probe`, `apply-edl`, `retime-transcript` | Cuts in a talk to camera |
| `concat-videos` | Joins full clips that have different sizes or frame rates |
| `mix-audio`, `mux-audio` | Many sound tracks into one, and the sound onto the render |
| `stills` | Licensed pictures from Wikimedia Commons |
| `fonts` | Google Fonts as local files |
| `background-removal`, `lipsync`, `generate`, `fal` | Hosted models. Some of them cost money. Get the cost before you start them |
| `veed-project`, `veed-pull` | The piece to VEED's editor, and a project back from it |

## Other tools

- `ffmpeg` and `ffprobe` do the cut, the sound and the encode. Some builds of ffmpeg have no `zscale` filter. Without it, ffmpeg cannot tone-map HDR. [lessons.md](lessons.md) gives a way to grade HLG clips.
- `film-kit/` has its own tools ([film-kit.md](film-kit.md)).
- `.claude/skills/video-studio/tools/` has the tools of the video-studio skill ([video-studio.md](video-studio.md)).
