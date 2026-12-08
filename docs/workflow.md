# The workflow of a piece

A piece is one video. Each piece is one folder in its channel folder: `channels/<channel>/<NN>-<slug>/`. The folder holds the raw clips, the code of the edit, the notes, and the final file.

## The piece folder

```
channels/demo-reel/01-morning-routine/
  footage/         the raw clips, as they came from the camera or the phone
  transcripts/     one <clip>.json for each clip, with the time of each word
  brand/           a copy of brands/<brand>/web: the fonts and the logo go with the piece
  index.html       the page: the footage, the type, the motion, the sign-off
  motion.js        the expressive motion (a copy of template/motion.js)
  prep.py          the cut (SHOTS) and the sound (SOUND); writes media/cut.mp4 and audio/master.wav
  build.sh         prep.py, then the render, then the sound on the picture
  NOTES.md         the brief, the footage, consent, credits, spend, feedback
  media/           files that the page plays (cut.mp4, stills)
  audio/           mix.wav, master.wav, and other sound files
  qa/              stills and sheets to look at the work
  out/             the final file: <piece>.mp4
```

Names: NN is the number of the piece in its channel, with two digits. The slug is lowercase words with hyphens. Write the post date in `PROJECTS.md` and `NOTES.md`, not in the folder name.

Git keeps the pages, the scripts, the notes and the transcripts. Git does not keep the media (`.gitignore`).

## 1. Start the piece

1. Get the kind of video. Examples: "talk to camera with subtitles", "a voice note over footage", "motion graphics over a voice-over", "a montage cut to a song".
2. Run:
   ```sh
   sh tools/new.sh <channel> <slug> [YYYY-MM-DD] [NN] --kind "<kind of video>" [--motion "<motion>"]
   ```
3. If you do not give NN, the script uses the highest number in the channel plus 1.
4. Make sure that the new row is in `channels/<channel>/PROJECTS.md`, and that the table of `NOTES.md` shows the kind and the motion.

The script does these steps:

1. It copies `prep.py`, `build.sh`, `NOTES.md` and `motion.js` from `template/`.
2. It copies the files of `channels/<channel>/template/` on top (not `extras/`).
3. If `channel.conf` names a brand, it copies `brands/<brand>/web` into the piece as `brand/`.

## 2. Bring in the footage

1. Put the clips in `footage/`. Do not change the camera file names.
2. For B-roll, search the content bank first ([content-bank.md](content-bank.md)):
   ```sh
   sh tools/bank.sh find "<what the beat shows or means>" --shape vertical
   sh tools/bank.sh use <id> channels/<channel>/<piece> --at 0:02-0:09
   ```
3. For licensed footage from Wikimedia Commons:
   ```sh
   python3 -I tools/fetch_commons.py channels/<channel>/<piece> "File:Name.webm"
   ```
   The tool writes the licence of each file to `footage/credits.json`.
4. Make a contact sheet of each clip:
   ```sh
   npx openedit frames channels/<channel>/<piece>/footage/<clip> --count 12 --width 360 --sheet --out channels/<channel>/<piece>/qa/<clip>
   ```
   Always give `--out`. If you do not, the CLI writes to `qa/` in the top folder.
5. Write one line for each clip in the footage table of `NOTES.md`.

## 3. Transcribe

```sh
sh tools/transcribe.sh channels/<channel>/<piece> [clip ...]
```

- The script transcribes each clip in `footage/` and moves each transcript to `transcripts/<clip>.json`. Thus two clips with the same name from two phones stay separate.
- The script skips a clip that has a transcript. Each transcription uses paid minutes.
- Do not transcribe a cut that you made from clips. Move the word times with `npx openedit retime-transcript`.
- A piece with only music does not need transcripts.

## 4. Write the brief

In `NOTES.md`, write:

1. The message of the piece, the hook, and the end (a sign-off line or the music).
2. The kind of video and the motion (in the table).
3. The platform and the layout: an organic post or an ad. The two layouts are different.
4. For each person on screen, the person who gave consent.

## 5. Cut the picture

For a piece with a small number of shots, use `prep.py`:

1. Write the shots in `SHOTS`. A shot is a clip with its in-point and out-point, or a `hold` of plain colour.
2. Use `x` to move the crop, `speed` for slow motion, and `grade` for a look (ffmpeg filters).
3. Run `python3 -I channels/<channel>/<piece>/prep.py --picture`. The script makes `media/cut.mp4` and checks the frame count.

For a talk to camera with many takes, use the CUT steps of the open-edit skill (`.claude/skills/open-edit/CUT.md`):

1. Find the cut points with `speech-probe`. A word boundary in the transcript is not a cut point.
2. Write `edl.json` and run `apply-edl`.
3. Run `retime-transcript` to put the word times on the cut.

For a montage cut to the beat of a song, cut each shot on a frame number. [lessons.md](lessons.md) tells how to measure the beats of a song.

## 6. Make the sound

1. Write the sound in `SOUND`: speech from a clip, a voice note, an effect, music. Give the time in the piece where each one starts (`at`).
2. Run `python3 -I channels/<channel>/<piece>/prep.py --sound`. The script writes `audio/mix.wav` and `audio/master.wav` at -14 LUFS.
3. For music below a voice, use `npx openedit mix-audio`. It decreases the level of the music when the voice is on.
4. For music that you add in the app of the platform, keep `SOUND` empty. Then `build.sh` gives a silent file.
5. For a generated voice, read [providers.md](providers.md).

## 7. Put the type on the picture

For a channel with a brand:

1. Make the subtitles:
   ```sh
   node brands/<brand>/cues.mjs channels/<channel>/<piece>/transcripts/<clip>.json --offset <s>
   ```
   Each cue has `data-cue`, and each word has its time. For the calm motion, add `--motion calm`.
2. For a quoted voice in another language, add `--style voice --who "<name>"`, and write the translation.
3. Paste the cues into `index.html`. Read each cue against the audio. A transcript can be incorrect.
4. Write lines on the picture with `.pp-lines`, and the sign-off at the end. Give them the motion of the brief ([motion.md](motion.md)).

For a channel with no brand (such as `pov-montage`), write the hook line in the `.hook` block. Set `data-in` and `data-out` to the seconds when it comes on and goes off.

## 8. Look before the full render

1. Render stills at the important times:
   ```sh
   npx openedit render channels/<channel>/<piece>/index.html --out channels/<channel>/<piece>/qa/stills \
     --fps 30 --duration <s> --stills 1,4,8 --sheet channels/<channel>/<piece>/qa/stills.jpg
   ```
2. Look at the sheet. Make sure that all type is in the safe zone.
3. For a camera move or a transition, look at 3 or 4 frames in the move. Some faults show only in motion.

## 9. Build

1. Run `sh channels/<channel>/<piece>/build.sh`. The script runs `prep.py`, renders the page, and puts the sound on: `out/<piece>.mp4`.
2. After a change to a part of the piece, render only that part: `sh channels/<channel>/<piece>/build.sh --from 12 --to 18`.
3. Measure the final file, not only `master.wav`: `ffmpeg -i out/<piece>.mp4 -af ebur128=peak=true -f null -`.

## 10. Deliver

1. Do the checklist at the end of `NOTES.md`.
2. Write the status `delivered` and the final file in `PROJECTS.md`.
3. To change the piece in VEED's editor, read `.claude/skills/open-edit/VEED.md` (`veed-project`).
4. Write each piece of feedback, with its date, in `NOTES.md`.

## 11. After the post

1. Write the status `posted` in `PROJECTS.md`.
2. Run `sh tools/tidy.sh channels/<channel>/<piece>` to see the files that the build can make again.
3. Run `sh tools/tidy.sh channels/<channel>/<piece> --yes` to delete them. Write the status `tidied`.
4. To delete a full piece, first write one line about it in "Earlier pieces" of `PROJECTS.md`. Then delete the folder.

## Bookkeeping

- Each channel has its `PROJECTS.md`. Each piece has one row: number, folder, post date, platform, status, final file.
- Status: `footage` → `edit` → `review` → `delivered` → `posted` → `tidied`.
- `NOTES.md` is the record of the piece: the brief, the clips, consent, credits, spend, and the feedback with dates.
- Write the times in the comments of `index.html` and `prep.py`, with the same numbers in the two files.
- The final file is always `out/<piece>.mp4`. Another version gets a suffix: `out/<piece>-no-subtitles.mp4`.
- Write the credits for footage or music from other people in `NOTES.md` and in the caption of the post.
