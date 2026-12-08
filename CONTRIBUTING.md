# Contributing to phi-phi-video

Thank you for your help. This page tells you how to set up the repo, what we want, and how to send a change.

## What we want

- **Motion.** New attributes for `motion.js`, with an example in a piece.
- **Brands.** New example brands in `brands/`, with open fonts and your own logo.
- **Channel templates.** New kinds of video: a podcast clip, a product demo, a lyric video, a news explainer.
- **Film kit.** New scene parts, and fixes.
- **Platform support.** Linux and Windows support for the tools (the content bank uses some macOS tools).
- **Tests.** Tests for `prep.py`, `cues.mjs`, and the tools.
- **Lessons.** A problem that you found in a real piece, with its cause and its rule, for `docs/lessons.md`.
- **Docs.** Corrections and clearer steps.

Look for issues with the label `good first issue` or `help wanted`.

## Set up

```sh
git clone https://github.com/<you>/phi-phi-video.git
cd phi-phi-video
sh tools/setup.sh
sh tools/doctor.sh
sh channels/demo-reel/00-hello/build.sh
```

## Send a change

1. Make a branch: `git switch -c my-change`.
2. Make the change. Keep one topic in each pull request.
3. Run the checks: `sh tools/check.sh`. CI runs the same checks.
4. If you change the picture (motion, a brand, a template), render stills of `channels/demo-reel/00-hello` and attach the sheet to the pull request.
5. If you change the film kit, run `npx tsc --noEmit` in `film-kit/` and render the demo film stills.
6. Add a line to `CHANGELOG.md` under "Unreleased".
7. Open a pull request. Tell what the change does and how you checked it.

## Rules

- **No media in git.** Do not commit video, audio, or large pictures. A small example asset (a logo, a font with its licence) is permitted.
- **No private material.** Do not commit keys, your footage, transcripts of real people, or the brand of a company without its permission. `tools/check.sh` scans for keys and private home paths, but it cannot find everything.
- **Licences.** Each font, picture or library that you add must have a licence that permits redistribution. Put the licence file next to it.
- **Deterministic renders.** A page must give the same frame for the same time on each render. Drive all motion from the clock (`motion.js`, `Motion.on`).
- **One video on the page.** Join shots in `prep.py` ([docs/lessons.md](docs/lessons.md)).
- **Paid calls.** A tool that calls a paid service must show the cost and wait for a yes. Do not add a paid call to CI.
- **Code style.** POSIX `sh` for the shell scripts (no bash-only syntax). Python 3.10 or later, standard library where possible, and `python3 -I` in the docs. Plain JavaScript in the pages (no build step).

## Write the docs in Simplified Technical English

The docs use Simplified Technical English (ASD-STE100). It is clear for readers who do not know much English, and for agents.

- Write procedures in the imperative: "Run the tool." Maximum 20 words in a procedural sentence.
- Write descriptive sentences with maximum 25 words. Maximum 6 sentences in a paragraph.
- Use the active voice. Use the simple tenses.
- Do not use "should", "would", "may", or "might". Use "can", "must", or "will".
- Do not use contractions or semicolons.
- Use one name for one thing in the full text.

Code, commands, paths and quoted text are not part of these rules.

## Code of conduct

Read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Be kind.
