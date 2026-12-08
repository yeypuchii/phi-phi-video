# Getting started

This page tells you how to install phi-phi-video and how to make your first piece.

## 1. Install the requirements

On macOS, with Homebrew:

```sh
brew install node python ffmpeg uv
```

On Linux (Debian or Ubuntu):

```sh
sudo apt install nodejs npm python3 ffmpeg
curl -LsSf https://astral.sh/uv/install.sh | sh     # optional: for the content bank and the video-studio tools
```

You need Node.js 20.18 or later. Make sure that `node --version` shows this version.

## 2. Get the repo and install the renderer

```sh
git clone https://github.com/yeypuchii/phi-phi-video.git
cd phi-phi-video
npm install
sh tools/setup.sh
```

- `npm install` installs the open-edit CLI (`@veedstudio/openedit-cli`). It is the renderer and the media toolkit.
- `tools/setup.sh` copies the `open-edit` agent skill from the CLI package into `.claude/skills/` and `.agents/skills/`. It also makes `.env` from `.env.example`.
- The first render downloads a headless Chromium. This occurs one time.

## 3. Check the setup

```sh
sh tools/doctor.sh
```

The tool shows `ok`, `warn` or `FAIL` for each requirement. Correct each `FAIL`. A `warn` is for an optional part (for example, a missing API key).

## 4. Build the example piece

```sh
sh channels/demo-reel/00-hello/build.sh
open channels/demo-reel/00-hello/out/00-hello.mp4      # macOS; on Linux, use xdg-open
```

The piece has no footage. `prep.py` makes a plain background, and the page draws the type and the motion on it.

To see stills before a full render:

```sh
P=channels/demo-reel/00-hello
npx openedit render $P/index.html --out $P/qa/stills --fps 30 --duration 10 --stills 1,3.5,5.2,9.5 --sheet $P/qa/stills.jpg
```

## 5. Make your first piece

```sh
sh tools/new.sh demo-reel my-first-piece --kind "talk to camera with subtitles"
```

The script makes `channels/demo-reel/01-my-first-piece/`. Then do these steps:

1. Put your clips in `footage/` of the piece.
2. Transcribe the clips: `sh tools/transcribe.sh channels/demo-reel/01-my-first-piece`. This step uses the VEED transcription service. The first time, the CLI opens a login page in the browser.
3. Write the shots in `SHOTS` and the sound in `SOUND` of `prep.py`.
4. Make the subtitles: `node brands/studio/cues.mjs channels/demo-reel/01-my-first-piece/transcripts/<clip>.json`. Paste the output into `index.html`.
5. Build: `sh channels/demo-reel/01-my-first-piece/build.sh`.

[workflow.md](workflow.md) gives each step in full.

## 6. Use an agent

Open the repo in Claude Code and ask for a piece. The agent reads `CLAUDE.md` and does the steps above. Read [agents.md](agents.md).

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| `openedit: command not found` | Run `npm install` in the top folder. Use `npx openedit`. |
| The render stops at a frame and times out | The page has more than one `<video>`. Join the shots into `media/cut.mp4` with `prep.py`. Read [lessons.md](lessons.md). |
| `cut.mp4: N frames, wanted M` | A shot in `SHOTS` goes past the end of its file. Make its out-point earlier. |
| The colours of iPhone clips are flat | iPhone clips are HLG HDR. Without the `zscale` filter, ffmpeg shows them as SDR. Add a `grade` to the shot. |
| The final file peaks over -1 dBTP | The AAC encode can add true peak. Read "Sound" in [lessons.md](lessons.md). |
