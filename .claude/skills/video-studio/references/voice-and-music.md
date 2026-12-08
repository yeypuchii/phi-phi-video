# Voice, music, sound

Prices in this file come from `tools/prices.json` and were correct on the date in that file. Prices change. Check the provider page before each paid call.

## Choose the engine

| Engine | Choose it for | Cost | video.json `voice` |
|---|---|---|---|
| **Gemini 3.8 Flash TTS** (default) | directed performances: a lecturer, a storyteller, a quiet documentary voice. You can steer it in each beat. It speaks 130 languages, which include Hindi and other Indic languages, and it can do dialogue between speakers. | about $0.014 a minute (intro price to 2026-12-31, then two times that) | `{"engine": "gemini", "voice": "Sulafat", "direction": "..."}` |
| **Gemini 3.8 Flash-Lite TTS** | the same schema at a lower price, for long narration or drafts | about $0.009 a minute | add `"model": "gemini-3.8-flash-lite-tts"` |
| **ElevenLabs eleven_v3** | a specific stored ElevenLabs voice, such as the narrator voice of a brand | credits: 1 for each character (one minute of narration is about 900) | `{"engine": "eleven", "voice_id": "...", "model": "eleven_v3"}` |

If a brand names a narrator voice in `brands/<brand>/README.md`, use that voice. For other films, cast the voice that serves the film.

**Consent.** Use only stock voices, voices that you designed, or voices that you have the right to use. Never clone or synthesize the voice of a real person without that person's consent.

## Gemini 3.8 TTS: how direction works (verified 2026-09-30)

- **The text is a verbatim transcript.** The model speaks all of it, also "Read this warmly:" or a block of director's notes. Older prompt guides are wrong for 3.8. A transcript of the output proved this: the model read the note aloud.
- **Delivery goes in `speech_metadata.style`.** `audio.py` sends `voice.direction` there, plus the `direction` of the beat if it has one. The API rejects `systemInstruction` ("Developer instruction is not enabled").
- **Events at one point in time are angle-bracket tags in the text:** `<short pause>`, `<breath>`, `<sigh>`, `<laugh>`, `<cough>`. Do not use square-bracket tags, which are for ElevenLabs. Do not use sound-effect tags.
- **The output is a complete 24 kHz mono WAV.** `audio.py` writes it as it arrives.
- **Input limit:** 8,192 tokens for each request. `audio.py` sends one request for each beat, which is well inside the limit.
- **Voice design** (AI Studio) can keep a persona as a `voice_...` ID. Put that ID in `voice.voice` and keep `direction` short.

### Write a direction

Describe the person, the listener and the feeling in one or two sentences. Use specific words, not only adjectives:

> "A university lecturer in her fifties, speaking to one curious student after class, unhurried and warm, quietly delighted by the subject; she lets important words land at the end of a sentence."

A `direction` on one beat changes the mood for that beat only, for example "a little hushed, as if sharing a secret" or "brighter, the pleasure of a solved puzzle". Keep the base direction the same in all beats, so that the voice stays one person.

### Casting

`uv run audio.py audition <p> "<a representative line>" --voices Sulafat,Charon,Gacrux,Achird` renders one line for each voice into `audio/audition/`. Play them (`open <file>` on macOS) and let the owner choose. Each audition costs a fraction of a cent.

<!-- voices -->
Gemini prebuilt voices to audition for narration (the full list is in AI Studio, and the Extended Voice Library is at `GET /v1beta/voices`):
  Sulafat   warm, mature female. The lecturer default.
  Gacrux    mature, grounded female
  Vindemiatrix  gentle, measured female
  Achernar  soft female
  Kore      firm, clear female
  Charon    informative, steady male. The documentary default.
  Algieba   smooth, warm male
  Rasalgethi  informative male
  Iapetus   clear male
  Schedar   even, calm male
  Enceladus breathy, intimate male (for night scenes and confessions)
  Puck      upbeat male (for ads only)
<!-- voices -->

## ElevenLabs eleven_v3

Square-bracket audio tags steer the delivery: `[warmly]`, `[thoughtfully]`, `[whispers]`, `[sighs]`, `[laughs softly]`, `[pause]`. The model reads them as direction, not as words. The default settings are stability 0.5 and similarity 0.8. eleven_v3 does not stream, and it sometimes clips very short fragments. Thus give each beat at least one full sentence. `uv run audio.py voices --engine eleven` lists the voices in your account.

## Music (ElevenLabs music_v2)

`uv run audio.py music <p>` composes one instrumental bed (900 credits a minute) from `music.prompt`. Its length is the animatic plus 2 s. Render the animatic first, also with `--scratch-vo`, so that the length is known.

Write the prompt as a brief to a composer: instruments, tempo in bpm, key or mode if it is important, the emotional arc across the film, and the end. For example:

> "Solo santoor over a soft tanpura drone in Raag Yaman, 72 bpm, intimate and unhurried; opens sparse, adds a gentle tabla pulse from about a third of the way in, thins out again, and resolves on a held chord in the last four seconds. No vocals."

- For a precise structure, put a `composition_plan` (sections with lengths and a style for each section) in `music.plan`. The ElevenLabs music API reference gives the schema. The tool then sends the plan, not the prompt.
- Keep the music away from the frequencies of the narration: no lead vocals, and no busy solo instrument in the range of the voice.
- The bed sits at `gain_db` (default -16). A sidechain compressor ducks it under the narration. Then the render normalizes the full mix to -14 LUFS. If the music still competes, lower `gain_db` by 2 to 3 dB. Do not make the voice louder.
- If a brand gives its own music or score, use that and obey the brand rules.

## Sound effects

`uv run audio.py sfx <p> "a paper kite snapping taut in a gust, close" --as kite-snap --seconds 2` writes `audio/sfx/kite-snap.mp3`. To put it in the film, add it as a stock shot with its own sound, or mix it in HyperFrames for a motion-lane shot. Use few effects: one sound in the correct place is better than many.

## Mix targets

| | Target |
|---|---|
| Integrated loudness | -14 LUFS (web, social). Use -16 if the owner wants headroom for a platform that normalizes down. |
| True peak | -1.5 dBTP out of the render. The critic fails a value above -1.0. |
| Music under narration | about 12 to 18 dB below the voice after the duck |
| Clip sound (Veo, stock) | `audio_db` of -18 to -24 under narration, up to -8 in a beat with no narration |
