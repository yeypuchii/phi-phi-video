# Film kit

The film kit makes explainer films and product films from web pages.
It is in [`film-kit/`](../film-kit/). The full manual is [`film-kit/README.md`](../film-kit/README.md).

## How it works

A film is a web page that paints any moment of itself on demand.
The page sets three globals: `window.DUR`, `window.render(t)` and `window.__ready`.
The kit opens the page in headless Chromium, calls `render(t)` for each frame and takes a screenshot.
ffmpeg encodes the frames, and a Python score (`kit/sound.py`) gives the sound.
The same input always gives the same output.

## What you get

- Stills for review, low-resolution drafts, and a published bundle: a 60 fps master, a web file, muted loops, a vertical reel, a poster, chapters and a transcript.
- Scene primitives for the frame: a hook card, captions, a step rail and an end card.
- Scene primitives for the story: a browser card with a form and a cursor, a chat phone, camera moves, a chapter card, a library and a book.
- A synthesized score with buses, a master chain and a voice duck.
- A check that tests length, size budgets, loudness, loop seams, forbidden strings and an optional claims ledger.
- Optional narration through the ElevenLabs CLI, with cached takes and word-timed captions.
- A neutral brand that you change in one place (`kit/brand.js`).

## Start

```
cd film-kit
npm install
npx tsx render.ts --film demo --stills 0.6,2.6,4.6,9.5
npx tsx render.ts --film demo --draft --workers 2
```

The demo needs no API key. The results go to `film-kit/output/demo/`.

## The film agent

[`.claude/agents/film.md`](../.claude/agents/film.md) defines an agent that does one scoped task on one film in `film-kit/films/<film>/`.
