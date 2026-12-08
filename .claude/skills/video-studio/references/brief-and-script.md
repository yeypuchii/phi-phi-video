# Brief, script, shot list

The script decides if the video is good. Each later stage only renders it. Think here, where changes cost nothing.

## 1. The brief (`brief.md`)

The prompt of the owner must give four things. Ask one time, in one message, for each missing item:

1. **What**: the subject, the one thing that a viewer must understand or feel, and the audience.
2. **Aspect ratio**: 16:9 (web, YouTube), 9:16 (Reels, Shorts, Stories), 1:1 or 4:5 (feed).
3. **Length**: a target in seconds. Keep vertical social cuts at 58 s or less.
4. **Style**: a look (painted, photoreal, paper cut-out, archive film, motion type), a pace and a register. Reference films or images are better than adjectives.

Then write down what you inferred, so that the owner can correct it in one pass:

- the platform, and where the video will play
- the single sentence that the video must land
- the end (end card, call to action, or none)
- what the video must show, and what it must not show
- the budget in USD. The owner confirms it before a paid step starts.
- the language and the narrator: engine, voice, gender, delivery
- the brand, if there is one. Read `brands/<brand>/README.md` and obey it. Its rules win over the defaults in this file.

**Consent.** No brief can override these rules. Never synthesize the voice of a real person, and never show an AI version of a real person who speaks on camera, without that person's consent. Without consent, a real person can appear drawn or seen from behind. They speak only through text on the screen or through a real recording that they approved.

## 2. The word budget

The default pace is a lecturer who wants you to follow, at about **150 words a minute** (`wpm` in video.json). Pictures need time to land, so use about 90% of the running time for words:

`words ≈ (length - lead - tail) × 2.5 × 0.9`. This is about 125 words for 60 s and 60 words for 30 s.

`lint.py` checks this. If a script is over the budget, cut words. Do not make the voice faster.

## 3. The default register: a university lecturer

This is a style default. A brief or a brand can set a different register. Then adjust the narration, and tell the owner which lint warnings stay.

The narrator is a lecturer that everyone remembers. They explain a subject that they find fascinating to one curious listener. Thus:

- **Full sentences that carry reasons.** Use connectives that show thought: *because*, *which means*, *so*, *and yet*, *by the time*, *what makes this work is*. Most sentences have 12 to 28 words. A short sentence is permitted after a long build, but never two in a row.
- **Why before what.** First give the question or the puzzle. Then give the mechanism, then one concrete example, then the result.
- **One idea in each sentence.** Put the important word last, where the voice lands.
- **Concrete, not abstract.** "The lane behind the Jama Masjid where the kite-makers sat", not "old neighbourhoods".
- **Comparisons, not numbers.** Use one number in a beat at most, and only when it changes what the listener understands. "About the weight of a bag of rice" is better than "eleven point three kilograms". A stack of statistics is the loudest sign of a machine.
- **The voice adds what the picture cannot show.** Never describe the frame ("as you can see", "here we have"). The picture shows the *what*. The narration explains the *why*, the *before* or the *meanwhile*.
- **Write for the ear.** Spell numbers as people say them. Do not use parentheses, slashes or abbreviations, because the voice must guess. Give a pronunciation note for each name.

### Banned (lint.py finds most of these)

- Runs of short, punchy sentences or fragments: "Simple. Fast. Yours." "No apps. No logins. Just voice."
- "It's not X, it's Y", "more than just", "not only... but".
- Automatic groups of three ("warm, personal, and timeless"). Use two, or one vivid example.
- Rhetorical questions at the start: "Ever wondered...?", "What if...?", "Imagine a world..."
- Stock phrases: "here's the thing", "let's dive in", "game-changer", "unlock", "seamless", "journey" (unless it is a real trip), "testament to", "in today's fast-paced world".
- Colon reveals ("The answer? Simple."), a summary at the end ("In short..."), a moral at the end.
- Em dashes and en dashes (TTS reads them badly), exclamation marks, ALL CAPS.

Read the script aloud at the target pace before anyone approves it. If a sentence makes you breathe in the middle of a clause, write it again.

## 4. Structure

- **0 to 3 s: the hook.** Start on a strong image and a statement that opens a question. A logo or a title card is not a hook.
- **Middle: turns.** Each beat changes something: new information, a new place, a change in time, or a reversal. If two beats can change places and nobody sees a difference, merge them.
- **End: land the one sentence** from the brief, then the end card. Give the music its last bars: the `tail` holds the last shot for the resolution.

For explainers, the shape is **puzzle, intuition, mechanism, example, result**. For a story, it is **world, want, obstacle, turn, what it meant**.

## 5. The shot list (`video.json` beats and shots)

A **beat** is one paragraph of narration, usually 1 to 3 sentences. A beat holds 1 to 4 **shots**.

- Shots are 2 to 6 s long. A generated clip is strongest in its first 3 to 4 s, because models drift after that. A still with a Ken Burns move can hold for up to about 6 s.
- Write each keyframe prompt as a picture: subject, action, setting, shot size (wide, medium, close), lens feel, light and time of day. The tools add the `style` string of the project to each prompt. Thus a prompt never repeats the style.
- Change the shot sizes: an establishing wide, then a medium, then a close detail. Cut on an action, or on a match of shape or colour.
- Give each shot a **lane** (references/lanes.md): `gen`, `still`, `motion` or `stock`. Choose the cheapest lane that serves the shot.
- In an explainer, change the picture every 3 to 5 s. Let a story have longer shots.
- A recurring character or object needs a **ref** (references/generation.md) before any keyframe that shows it.

## 6. The gates (the owner signs each one)

1. **Brief**: the four answers, your inferences, and the budget.
2. **Script**: `lint.py` is clean, the words fit the budget, and you read it aloud.
3. **Storyboard**: `timeline.py board` makes `storyboard.jpg` (keyframes, or cards before the keyframes exist) and `storyboard.md`.
4. **Animatic**: real narration, keyframe stills with moves, music, and exact timing. This is the last cheap moment for a change. Thus video generation waits for this approval.
5. **Final**: `critic.py` is clean, and you read the contact sheets. Show the final to the owner.
