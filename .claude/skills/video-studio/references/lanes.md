# Lanes: which tool makes which shot

Choose a lane for each shot. Choose the cheapest lane that serves the shot. Each lane makes a file in the project, and `timeline.py` cuts it in.

| Lane | Use for | Tool | Cost | Output |
|---|---|---|---|---|
| `still` | painted or drawn moments, montage, pictures that need no motion | keyframe + Ken Burns (`move`: in, out, left, right, up, down, none) | one image | `keys/<id>.png` |
| `gen` | real-world motion: people, places, weather, hands at work, camera travel | keyframe, then image-to-video (references/generation.md) | image + video seconds | `clips/<id>.mp4` |
| `motion` | type, UI, charts, maps, diagrams, titles, lower thirds, end cards | the film kit, HyperFrames, Manim or Revideo | free (local render) | `motion/<id>.mp4` or `.mov` |
| `stock` | real footage: archive film, real places, nature, crowds | `stock.py` (CC BY on YouTube, public domain on the Internet Archive) | free, attribution owed | `stock/<name>.mp4` |

Put overlays with transparency, such as a lower third over a generated shot, in `overlays` in video.json. Render them as HyperFrames `--format mov` or `webm` with alpha.

## Motion graphics: which renderer

| Renderer | Choose it when | Start |
|---|---|---|
| **Film kit** (`film-kit/`) | the shot is a product UI, a phone or a web page, and it must render the same frames each time. Also when a brand has a house style in the kit. | read `film-kit/README.md`, then run `npx tsx render.ts ...` from `film-kit/`. Copy the render to `motion/<id>.mp4`. |
| **HyperFrames** | anything that HTML can draw: kinetic type, product UI, a website capture, charts, maps, cards, overlays, a full motion-graphics video. It is the default motion lane. | load the `hyperframes` skill, then `hyperframes init motion/<id> --example blank --non-interactive --resolution landscape` |
| **Manim** | exact diagrams and mathematics: graphs that draw themselves, geometry, equations that transform, algorithms, the textbook-lecture look | `manim -qh --fps 30 -r 1920,1080 scene.py Scene`, with the scene in `motion/<id>/scene.py` |
| **Revideo** (the headless fork of Motion Canvas) | code-driven canvas animation with signals: animated code blocks, node graphs, vector motion with tight timing | copy `templates/revideo/` to `motion/<id>/`, `npm install`, then `node render.mjs` |

**Why Revideo and not Motion Canvas.** Motion Canvas has no release after February 2025. It renders only when you click Render in its browser editor. Revideo keeps the same scene API (`makeScene2D`, generators, `yield*` tweens, signals) and renders from the command line. The first render downloads a Chrome build and can fail one time. If it fails, run it again.

**Film kit notes.**
- The film kit is the lane for frames that must be exact: the real text of a product, a UI state, a phone screen. Use it when a generated picture cannot be correct.
- `film-kit/README.md` gives the commands, the folder of a film and the checks. Obey it.
- If the brief names a brand, the brand rules in `brands/<brand>/README.md` apply to the kit render too.

**HyperFrames notes.**
- Its own skills (`hyperframes`, `hyperframes-core`, `hyperframes-animation` and others) tell you how to write a composition. This skill decides *if* a shot is HyperFrames, and where the render goes.
- Run `hyperframes check` before you render. Render with `hyperframes render -q delivery -o <project>/motion/<id>.mp4`, or with `--format mov` for an overlay with alpha.
- Its `media-use` skill can make TTS, music and images. In this workflow, voice, music and images come from `audio.py` and `gen.py`. Thus there is one spend log and one voice for the full video. Use `media-use` for its catalog: icons, logos, LUTs and sound effects.
- A HyperFrames command that needs Gemini reads `GEMINI_API_KEY` from the shell. To export it from the repo `.env`, run `set -a; . ./.env; set +a` in the repo root.
- To stop its telemetry, run `hyperframes telemetry disable`.

**Manim notes.**
- `Text`, shapes, graphs without numbered axes, and `Code` work without LaTeX.
- `MathTex`, `Tex`, and axes with `include_numbers=True` need LaTeX. On macOS, install it in a Terminal window, because the installer asks for a password: `brew install --cask basictex`, then `eval "$(/usr/libexec/path_helper)"` and `sudo tlmgr update --self && sudo tlmgr install standalone preview doublestroke relsize fundus-calligra wasysym physics dvisvgm rsfs wasy cm-super`. On Linux, install `texlive-latex-extra`. Until LaTeX is installed, draw number labels with `Text`.
- Render at the canvas and fps of the project: `-r 1920,1080 --fps 30`, or `-r 1080,1920` for vertical. Take the palette from the style of the video, not the blue-on-black default of Manim. Use the default only when the style *is* the classic 3Blue1Brown look.

## Stock footage rules

- `uv run stock.py search "<query>"` finds YouTube CC videos. These are always CC BY 3.0: commercial use is permitted, and attribution is necessary. `--source archive` searches the Internet Archive for CC and public-domain items. The Prelinger archive is very good for mid-century footage.
- `uv run stock.py get <project> <url> --in 12 --out 18 --as <name>` reads the licence again. It refuses NC, ND or unknown licences. It downloads only that section and records the attribution in `stock/LICENSES.md`.
- `uv run stock.py credits <project>` prints the attribution block for the description of the video.
- Look at the frames of a clip before you use it. Do not use a clip with watermarks, burned-in captions, or faces of private persons that people can identify. News broadcasts are almost never CC, even with a CC tag. Do not use them.
- Set `audio_db` on a stock shot (for example `-20`) to keep its sound below the narration. Set it to `null` to mute the clip.
