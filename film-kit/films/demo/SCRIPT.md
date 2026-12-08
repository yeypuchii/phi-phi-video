# Film kit demo (a kit test, not a film to publish)

**Length:** 10.0 s · 1920x1080, with a 1080x1920 reel (`?reel`) · **Slug:** `demo`

## Concept

A made-up voice-notes app in ten seconds. The film uses only primitives from `kit/`. It is a test of the kit and of the pipeline (render, stills, bundle, check). It runs at about two times the normal pace: the story primitives get `pace: 0.5`. All names, places and copy are fiction. Each row in `claims.md` points to the kit code that draws the beat.

## On-screen copy

| Time | Step label | Headline | Line |
|---|---|---|---|
| 0:00 | Hook | Sam has a hundred stories to tell. / *And a phone.* | |
| 0:01.2 | Step 01 · Start a project | Set it up *once.* | A name, and the language of the recordings. |
| 0:01.2 | Browser card | Who is speaking? "Sam" · Language: English, हिन्दी, ગુજરાતી, தமிழ், বাংলা · Send the first question | |
| 0:02.95 | Step 02 · Reply when ready | Answer when you are *ready.* | Tonight, tomorrow, or next week. Nothing to install. |
| 0:03.9 | Chat phone | Hi Sam! A new question is ready for you. Tap "Play" when you have a minute. · Reply STOP to pause the questions · Play · Not today | |
| 0:04.95 | Step 03 · Story gets organized | A voice note becomes a *chapter.* | Transcript, summary, people and places, with the voice on every line. |
| 0:05.0 | Chapter card | Chapter one · The Blue Bicycle · "My first bicycle was blue." · Sam, The old market, 1998 · Who taught you to ride? | |
| 0:06.05 | Library and book | The Blue Bicycle, A Summer by the Sea, The First Job · 20 minutes of recordings, kept · Sam, Field notes | |
| 0:07.65 | End card | phi-phi (two corners) | Made frame by frame. · EXAMPLE.COM |

## In-picture detail

- **Browser card (Lisbon · 07:32):** the cursor clicks the name field. The field types "Sam". The cursor picks हिन्दी and presses the button. A voice note leaves the button, and the camera pans to the phone.
- **Chat phone (Pune · 11:02):** the message arrives and Sam taps Play. The sun crosses and the clock runs to 18:40. Sam records 3:48 of audio. Words float out of the mic (harbour, a blue bicycle, the old market, 1998). The reply goes out and the ticks show that it was read.
- **Chapter one:** the audio plays and the words of the quote light in turn. The card flies into the library. Three chapters go into the book, and the book zooms into the end card.

## Sound

`audio.py` on `kit/sound.py`: the tanpura drone, pads and santoor bed in D, and a flute during the recording and the chapter. UI sounds follow the picture: clicks, typing, pops, paper, the thud of the book, and the riser. A bell marks the wordmark, and a descending santoor line plays under the tagline. The film has no narration, so it needs no API key.
