# Paid services and keys

All the paid services are optional. The example piece, the motion, the brands, the cut and the sound work with no key.

Put each key in `.env` in the top folder. Git does not keep this file. `.env.example` lists the names. Do not write a key in another file.

To use the keys in a shell:

```sh
set -a && . ./.env && set +a
```

## The rule for each paid call

Before each paid call, the agent tells you the service, the model, and the cost. Then it waits for your yes. The rule is in `CLAUDE.md`. Record each cost in the `Spend` part of `NOTES.md`.

Prices change. Get the current price from the service before each call.

## Transcription (VEED, through the open-edit CLI)

- `sh tools/transcribe.sh` uses `npx openedit transcribe`. The CLI opens a VEED login in the browser the first time.
- The CLI keeps the provider in `.open-edit-prefs.json`. Git does not keep this file.
- If your VEED account has more than one workspace, give `--workspace <id>` to the CLI command.

## Generated pictures and video (Runware, fal)

Use generated pictures or video for B-roll only when you have no footage. Search the content bank first.

- Runware: put `RUNWARE_API_KEY` in `.env`. In Claude Code, a Runware connector can also find models, give prices, and run tasks.
- fal: `npx openedit fal` and `npx openedit generate`. Read `.claude/skills/open-edit/FABRIC.md`.
- Put the files in `footage/` of the piece, with names that start with `gen-`.
- Record the model, the prompt, and the cost of each file in `NOTES.md`. Write "AI-generated" in the credit line of the post.

## Generated voices (ElevenLabs)

Use ElevenLabs for a voice that you must generate: a voice-over, a narrator, or a scratch voice for timing.

- In Claude Code, the `elevenlabs` connector does the work. Connect it with `/mcp`.
- The film kit and the video-studio tools use `ELEVENLABS_API_KEY` from `.env`.

1. Find a voice with the connector (`creative_list_voices`), or design a new voice. Write the voice ID of your narrator in the `NOTES.md` of the piece or in the config of the film.
2. Tell the user the voice, the model, and the cost before the call.
3. Make the speech. Do not send the call again to retry, because each call costs credits.
4. Download the take that the user selects to `footage/` of the piece, with a name that starts with `gen-vo-`.
5. Add the file to `SOUND` in `prep.py`.
6. If the page shows subtitles for the voice, transcribe it with `sh tools/transcribe.sh`.
7. Record the voice name and ID, the model, the script, and the cost in `NOTES.md`. Write "AI voice" in the credit line of the post.

## Rules for people

- Do not generate or clone the voice of a real person without the consent of that person.
- Do not make an AI version of a real person who speaks on camera without the consent of that person.
- Do not put real private names, phone numbers or addresses in a prompt. A prompt goes to the service.
- A person goes on screen only with their consent. Write who gave consent, and when, in `NOTES.md`.
