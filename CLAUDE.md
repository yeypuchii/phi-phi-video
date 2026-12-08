# phi-phi-video: the rules for agents

This repo makes videos. Each video is code: an HTML page for the picture, the type and the motion, and a Python script for the cut and the sound. The open-edit CLI renders the page to video.

`README.md` gives the overview. `docs/workflow.md` gives the steps. Obey them.

These rules are for each agent, not only for Claude. `AGENTS.md` and `GEMINI.md` point to this file.

## Each piece is one folder

- A piece is one video in one channel: `channels/<channel>/<NN>-<slug>/`. Make each piece with the open-edit skill (`.claude/skills/open-edit/`, from `sh tools/setup.sh`).
- If the user does not say the channel of a piece, ask.
- If the user does not say the kind of video, ask. The channel and its brand set the look (type, colours, logo, safe zone), not the motion. The brief of each piece sets the motion.
- The default motion is `expressive`: kinetic type, springs, wipes, camera moves, word-by-word subtitles, from `motion.js` in each piece. Use `calm` or another motion only when the brief asks for it. `docs/motion.md` gives the attributes.
- Start a piece with `sh tools/new.sh <channel> <slug> [YYYY-MM-DD] [NN] --kind "<kind of video>" [--motion "<motion>"]`. Do not make a piece folder by hand.
- The open-edit skill puts pieces in `runs/<key>/`. In this repo, use `channels/<channel>/<piece>/` and give each command that path.
- Put the raw clips in `footage/`, the final file in `out/<piece>.mp4`, and stills in `qa/` of the piece.
- Give `frames` and `render --stills` an `--out` in the piece. If you do not, they write to `qa/` in the top folder.
- Transcribe with `sh tools/transcribe.sh channels/<channel>/<piece>`, not with `openedit transcribe` alone. The script keeps each transcript in `transcripts/<clip>.json`.
- Keep one `<video>` on the page (`media/cut.mp4`). Join the shots in `prep.py`. `docs/lessons.md` tells why.
- Before the full render, render a sheet of stills and look at it. For a camera move, look at 3 or 4 frames inside the move.
- Record the brief, the clips, consent, credits, spend, and each piece of feedback (with its date) in `NOTES.md` of the piece. Record the status and the final file in `channels/<channel>/PROJECTS.md`.
- Delete a piece folder only when the user tells you that the piece is finished. First, write it in "Earlier pieces" in `PROJECTS.md`. After a post, `sh tools/tidy.sh <piece>` (without `--yes`) shows the files that you can delete.
- To change the look of a channel, change `channels/<channel>/template/`. Do not change `template/` of the repo for one channel.

## Brands

- A channel can name a brand in `channel.conf`. Read `brands/<brand>/README.md` before you write the page, and obey it.
- Use the classes of `brand/theme.css`. Build subtitle cues with `node brands/<brand>/cues.mjs <transcript.json>`, then read every cue against the audio.
- Use the logo from its file. Do not type the brand name in a font. Keep all type in the safe zone.
- Do not use the brand, the logo or the trademark of a real company without its permission.

## Paid services

- Tell the user the service, the model and the cost before each paid call (transcription, pictures, video, voice). Wait for the yes. Do not send a paid call again to retry.
- Put generated files in `footage/gen-*` (voices: `footage/gen-vo-*`). Record the model, the prompt or the script, and the cost in `NOTES.md`.
- Read the keys from `.env`. Do not write a key in another file, in a log, or in a commit.
- `docs/providers.md` gives the steps for each service.

## People and consent

- A person goes on screen only with their consent. Write who gave consent, and when, in `NOTES.md`.
- Do not generate or clone the voice of a real person without the consent of that person. Do not make an AI version of a real person who speaks on camera without their consent.
- Get a speaker of the language to check each translation below the words of a person.
- Do not put real private names, phone numbers or addresses in a prompt to a service.

## Content bank

`content-bank/` is the library of B-roll of the user. The `content-bank` skill gives the steps. Make each change with `sh tools/bank.sh`.

- For B-roll, search the content bank first: `sh tools/bank.sh find "<what the beat shows or means>"`. Look at the previews of the results before you pick. Use generated or stock footage only when the bank has no fit.
- Put a bank item in a piece with `sh tools/bank.sh use <id> channels/<channel>/<piece>`.
- Do not run `sh tools/bank.sh index` unless the user tells you to. It runs a local AI model for many minutes. During a render, use `find --words`.
- Do not move, rename, or delete a file in `content-bank/` by hand. Do not change `catalog.jsonl` or `CATALOG.md` by hand.
- Name a person in a description only from the note of the user, the folder name, the file name, or `content-bank/NAMES.md`. Do not get a name from a face.
- If a bank item is not the footage of the user, write its credit in `NOTES.md` of the piece.

## Other parts

- For an idea for motion graphics, search the prompt library with `python3 -I tools/prompts.py` (`docs/prompt-library.md`). Write the slug and the creator in `NOTES.md`.
- For a generated film that is not a short piece (a pitch film, an explainer from a prompt), use the `video-studio` skill. Its projects are in `output/videos/<slug>/`.
- For a deterministic explainer or product film, use the film kit in `film-kit/` (`docs/film-kit.md`). Run its tools from `film-kit/`. The `film` agent (`.claude/agents/film.md`) does one scoped task on one film.

## Machine load

- Run one heavy job at a time: one render, one build, one model run. Many machines have 16 GB of memory or less.

## Work on the repo itself

- Run `sh tools/check.sh` before you commit. CI runs the same checks.
- Write the documentation in Simplified Technical English: short sentences, active voice, the imperative in procedures. `CONTRIBUTING.md` gives the rules.
- Do not commit media, keys, or the private material of a user (footage, transcripts of real people, a private brand).
