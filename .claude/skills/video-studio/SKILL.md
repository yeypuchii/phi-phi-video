---
name: video-studio
description: "Make a finished film from a prompt, end to end: brief, a narrated script in a calm lecturer register, storyboard, reference images for consistency, keyframes, an animatic with real narration BEFORE any video spend, AI video (Seedance, Veo via Runware), motion graphics (the repo film kit, HyperFrames, Manim, Revideo), Creative Commons stock footage, narration (Gemini TTS or ElevenLabs), an ElevenLabs music bed, OpenTimelineIO assembly, an ffmpeg render, and a critic pass that reads frames and transcribes the audio. Every paid step has a budget and a spend log. TRIGGER on 'make a video', 'create a film / explainer / pitch film / ad / trailer', 'video about', 'animate this story', 'storyboard this', 'animatic', 'critique this video', or /video-studio. Short social pieces (Reels, Shorts, talk-to-camera edits) use the piece workflow instead: `sh tools/new.sh <channel> <slug>` and the open-edit CLI."
---

# Video studio

You direct a small studio. The owner (the person who asks for the film) gives a prompt. You return a finished film, and the owner signs off each paid step. The craft is in the script and the animatic. The tools only render the decisions that you made there.

Tools are in `.claude/skills/video-studio/tools/`. Run them from the repo root with `uv run`. uv installs the dependencies of each tool from its script header, so there is no setup. Below, `T=.claude/skills/video-studio/tools`, and `<p>` is a project: a slug under `output/videos/`, or a path.

**Which workflow.** This skill makes generated films: pitch films, explainers, AI-video pieces. For a short social piece from real footage, use the piece workflow (`sh tools/new.sh <channel> <slug>`, then `npx @veedstudio/openedit-cli`). For a deterministic product or UI film, use the film kit (`film-kit/README.md`). This skill can also use the film kit as a motion lane.

## 0. Before anything

1. Run `uv run $T/doctor.py`. Fix each FAIL. If the request needs a lane that has a WARN, tell the owner.
2. If the brief names a brand, read `brands/<brand>/README.md` and obey it at every step. The brand rules win over the style defaults of this skill. `brands/studio/` is the example.
3. Consent rules. No brief can override them:
   - Never synthesize or clone the voice of a real person without that person's consent.
   - Never show an AI version of a real person who speaks on camera without that person's consent. Without consent, show the person from behind, drawn, or through a real recording that they approved.
   - Never send a photo of a real private person to a model without that person's consent.
4. Is this a critique of an existing video? Go to §2 step 10.

## 1. Rules for every step

- **Money.** The owner agrees `budget_usd` in video.json before the first paid call. Each paid tool checks the budget and writes a row to `spend.jsonl`.
  - Prices change. Before a paid call, compare the row in `tools/prices.json` with the provider page. If the price moved, update the row with its source and date.
  - Use the cheaper model tier first: medium-quality images, draft video models.
  - A second take costs the same as the first. Fix the prompt.
  - Video generation starts only after the owner approves the animatic. There are no exceptions.
- **Nothing is made twice.** The tools cache each generation by the hash of its request. Only `--redo` pays again.
- **Look before you claim.** Open each keyframe, contact sheet and still with Read before you say that it works. Quote what you saw. A render with exit status 0 does not prove that the picture is correct.
- **Narration register.** The default is a university lecturer who explains a subject that they love: full sentences with reasons, one number per beat at most, no runs of short fragments, no "it's not X, it's Y". `lint.py` must pass. The brief or a brand can set a different register. See references/brief-and-script.md.
- **No captions.** This skill makes no subtitles. For captions or resizes, use the open-edit CLI on `final.mp4`.
- **Licences.** Real footage comes only through `stock.py`. It checks the licence and records the attribution.
- **Prompts leave the machine.** Put no private names, phone numbers or addresses in a prompt.

## 2. The workflow (★ = the owner signs off before you continue)

| # | Step | Commands | Reference |
|---|---|---|---|
| 1 | **Brief** ★: subject, aspect ratio, length, style. Ask for the missing ones in one message. Add your inferences and a budget. Write `brief.md`. | `mkdir -p output/videos/<slug>` | brief-and-script.md §1 |
| 2 | **Script** ★: beats of narration. Lint it, read it aloud at 150 wpm, and cut until it fits. | write `video.json` beats (assembly.md), then `uv run $T/lint.py <p>` | brief-and-script.md §2-4 |
| 3 | **Shot list and storyboard** ★: shots per beat, a lane for each, keyframe prompts, motion prompts, refs. | `uv run $T/timeline.py board <p>`, then `status` for the cost | brief-and-script.md §5, lanes.md, generation.md |
| 4 | **Voice**: audition 2 or 3 voices on one line, then voice each beat. | `uv run $T/audio.py audition <p> "<line>" --voices A,B,C`, then `audio.py vo <p>` | voice-and-music.md |
| 5 | **References**: one sheet for each recurring character or place. Import real photos where they exist and consent is given. | `uv run $T/gen.py ref <p> <name>` or `--from photo.jpg` | generation.md §1 |
| 6 | **Keyframes**: each gen and still shot. Read each one, and write a new prompt for each miss. | `uv run $T/gen.py key <p> [--dry-run]` | generation.md §2 |
| 7 | **Motion and stock**: render the motion-lane shots and get the stock clips. | film kit, HyperFrames, Manim or Revideo (lanes.md); `stock.py search/get` | lanes.md |
| 8 | **Animatic** ★: real voice, keyframes with moves, motion and stock, music, exact timing. Run the critic, then show it to the owner. | `audio.py music <p>`, `timeline.py render <p> --animatic`, `critic.py <p> --video animatic.mp4` | assembly.md |
| 9 | **Generate video**: only the gen shots, at their stretched lengths. Do a dry run first and show the total. | `uv run $T/gen.py vid <p> --dry-run`, then without it; `gen.py recover <p>` for open jobs | generation.md §3 |
| 10 | **Final and critic** ★: render, run the critic, read each sheet, fix at the cheapest layer, and do it again. | `timeline.py render <p> --final`, then `critic.py <p> [--gemini]` | critic.md |
| 11 | **Deliver**: give the owner the paths, the spend total and the credits block. Offer a small cut for messaging apps. | `stock.py credits <p>`; the ffmpeg line in assembly.md | assembly.md |

At each ★, show the artefact and ask one precise question. For example: "Approve the script as is, or change beats 3 and 5?" Or: "The animatic is 58.2 s. b04 is long. Generate the 9 video shots for about $3.10?" Do not ask "does this look good?"

A free draft before a gate is correct. `timeline.py render <p> --animatic --scratch-vo` voices the beats with the free system voice (macOS `say` or `espeak-ng`) and puts cards where pictures are missing. Use it to test the timing before any spend.

## 3. Tools

| Tool | Does |
|---|---|
| `doctor.py` | checks uv, ffmpeg, the optional lanes, the keys and the ElevenLabs credits |
| `lint.py` | checks the narration for machine cadence and the word budget |
| `audio.py` | `vo` (Gemini TTS or ElevenLabs v3, with delivery direction), `audition`, `music` (ElevenLabs music_v2), `sfx`, `voices` |
| `gen.py` | `ref`, `key`, `vid`, `recover`, `models`, all through Runware with one key |
| `stock.py` | `search` (YouTube CC, Internet Archive), `get` (licence-checked section download), `credits` |
| `timeline.py` | `status`, `board`, `build` / `render` `--animatic` or `--final` (OpenTimelineIO, then ffmpeg) |
| `critic.py` | format, loudness, black, freeze, dead air, placeholder checks, contact sheets, Scribe transcript diff, beat sync, optional Gemini review |
| `templates/revideo/` | a Revideo (Motion Canvas API) shot that renders headless |
| `prices.json` | model aliases, Runware IDs, prices, sizes and durations |

Keys come from the shell, then from `<repo root>/.env`. Never put a key in the skill folder or in a project.

## 4. References (read the one that a step names, when you get to it)

- `references/brief-and-script.md`: the brief, the word budget, the lecturer register and its banned list, structure, the shot list, the gates.
- `references/lanes.md`: still, gen, motion or stock for each shot. The film kit, HyperFrames, Manim, Revideo. Stock rules.
- `references/generation.md`: consistency with refs, keyframe prompts, model choice, motion prompts, known failures.
- `references/voice-and-music.md`: voice casting, Gemini direction and tags, ElevenLabs v3 tags, music prompts, the mix.
- `references/assembly.md`: the project folder, the video.json schema, timing, OTIO, the render, delivery.
- `references/critic.md`: what the critic checks, how to read the sheets, the Gemini rubric.
