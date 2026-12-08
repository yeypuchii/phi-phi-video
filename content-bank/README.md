# Content bank

The content bank is your library of B-roll: your own videos and photos, each with a description. When you make a new piece, you search the bank. You do not look through a phone for each clip.

Your media stays on your computer. Git keeps only this README and `NAMES.example.md` (`.gitignore`).

Agents use the bank with the `content-bank` skill and the tool `sh tools/bank.sh`. Each agent gets the same instructions and the same search data.

## How you use it

0. **Install.** Run `sh tools/bank.sh setup` one time. It needs `uv`, `ffmpeg` and the internet: approximately 1 GB of packages and 3 GB for the model.
1. **Add.** Put new videos and photos in `content-bank/raw/`. Folders are permitted.
2. **Process.** Tell the agent: "process the content bank". The agent looks at each file, writes its description, and files it.
3. **Index.** At night, with the charger connected, run: `sh tools/bank.sh index --until 07:00`
4. **Find.** For a new piece, tell the agent: "find B-roll for this piece in the content bank".

Do step 2 before step 3. The index reads only the filed items. It does not read the files in `raw/`, and it shows a note if files wait there.

Step 3 can wait. An item without an index is in the bank, and the search finds it by its words.

### Notes for the agent

To give the agent facts that the picture does not show, put a `note.txt` in a folder of `raw/`. Example:

```
Lisbon trip, May 2026. The man in the blue shirt is Sam.
```

The note applies to each file in that folder. The agent uses it for the names, the place and the date.

`NAMES.md` has the names that you use for people. Copy `NAMES.example.md` to `NAMES.md` to start. Add a name there when a new person comes into the bank.

## Layout

```
content-bank/
  README.md          this file
  NAMES.md           the names that you use for people in descriptions (from NAMES.example.md)
  CATALOG.md         the catalogue for people: one entry with a picture for each item
  catalog.jsonl      the source data: one line for each item (the tool writes it)
  removed.jsonl      one line for each item that the user removed (the tool writes it)
  raw/               new files go here
    _rejected/       files that the agent did not put in the bank, with the reason in the tool output
    _duplicates/     files that are already in the bank
    _done/           the notes of folders that are fully filed
  videos/            the processed videos:  <id>-<slug>.<ext>
  photos/            the processed photos:  <id>-<slug>.<ext>
  previews/          one contact sheet for each item:  <id>.jpg
  .work/             the batch in progress (the tool makes and removes it)
  .index/            the vectors, the logs, the list of near duplicates
```

You can delete the contents of `raw/_rejected/`, `raw/_duplicates/` and `raw/_done/` at any time.

In this repo, git keeps only `README.md` and `NAMES.example.md`. Your catalogue and your names describe your own footage and the people in it, so they stay on your computer. To keep them in git, use a private repo.

## What each item records

The tool records the facts. The agent writes the description.

| Part | Fields |
|---|---|
| Facts (the tool) | kind, shape (9:16, 16:9), size, length, frames for each second, slow motion, HDR, sound level, capture date, camera, the original file name, the note of the user |
| Description (the agent) | `slug`, `what` (one sentence), `moments` (the good parts of a clip, with times), `people`, `place`, `look`, `mood`, `good_for`, `text_space`, `avoid`, `quality`, `tags`, `source` |
| Night index (the tool) | the vectors |
| Use (the tool) | `used_in`: each piece that used the item, with the moment and the date |

The skill (`.claude/skills/content-bank/SKILL.md`) gives the rule for each field of the description.

The bank ignores the sound of a clip. A clip is B-roll, and the edit of a piece makes the sound. The tool records only the sound level of the file. No field describes the sound, and the index does not read the speech.

## How the search works

`sh tools/bank.sh find "a woman waits for a phone call"` makes three lists and joins them:

| List | What it compares | Finds |
|---|---|---|
| words | the words of the query with the words of each description | exact things: a name, a place, an object |
| meaning | the vector of the query with the vector of each description | the same idea in other words, also in other languages |
| look | the vector of the query with the vectors of the pictures | what the frames show, also when the description does not say it |

For a video, the look list has one vector for each window of 4 s. Thus the result gives the best moment of the clip, not only the clip.

The result is a list of candidates. The agent looks at the contact sheets and then makes the decision.

The model is EmbeddingGemma 2 from Google. It runs on your computer. No picture, sound or text of the bank goes to the internet. After `setup`, no command uses the internet.

Results of a test (40 clips and photos, 33 queries):

- The correct item was first for 30 queries and in the first three for all 33.
- Queries in Hindi and in Hinglish (Hindi in Latin letters) worked.
- A picture as the query worked (`--like`).
- The search by sound failed. Thus the bank does not use sound vectors.
- A speech step with Whisper invented text for noise (a river, a party). Thus the bank does not read speech.

## The load on the computer

| Command | Load | When |
|---|---|---|
| `scan`, `file`, `edit`, `use`, `status`, `show` | Light: short `ffmpeg` reads and small files | Any time |
| `find` | Short: about 8 s, less than 2 GB of memory | Any time. During a render, use `find --words` (no model) |
| `index` | Heavy: about 3 GB of memory and the graphics processor | At night only |

`index` protects the computer:

- On macOS, it does not start on battery.
- It does not start if less than 20% of the memory is free.
- It does not start while a render, a build, or `ffmpeg` runs.
- It runs at low priority, so other programs get the processor first.
- On macOS, it keeps the Mac awake (`caffeinate`) only until it stops.
- It stops at the time of `--until` (or after 8 hours). It also stops if the memory gets low.
- It saves after each item. The next run continues from that item.
- Only one index run can be in progress.

`--force` starts the index when a guard says no.

Speed on an M1 Pro: about 2.5 s for each 4 s of video, and about 1 s for each photo. 500 clips of 20 s need about 2 hours.

The log is `content-bank/.index/index.log`. `sh tools/bank.sh status` shows what is left.

## Disk space

Video uses much disk space: 4K video from a phone is about 400 MB for each minute. `status` shows the size of the bank and the free space, and gives a warning below 20 GB.

- The move from `raw/` to `videos/` uses no more space.
- On macOS (APFS), `use` makes a clone. A clone uses no more space, and the piece can change or delete it safely. On other systems, it makes a copy.
- The bank is not a backup. Keep the originals on the phone, in a cloud store, or on a disk.

## Use in a piece

`sh tools/bank.sh use <id> channels/<channel>/<piece> --at 0:02-0:09`

- The file goes to `<piece>/footage/bank/` with its bank name. A HEIC photo becomes a JPEG, because the page cannot show HEIC.
- The tool writes a row in the footage table of `NOTES.md`.
- The catalogue records the piece in `used_in`. The search then shows `used 1×`.
- If the item is from another source (Pexels, Wikimedia Commons), write its credit in `NOTES.md`.

After a post, you can delete `footage/bank/` of the piece. The bank keeps its file.

## Maintenance

| Task | Command |
|---|---|
| Install the tool on a new computer | `sh tools/bank.sh setup` (needs `uv`, `ffmpeg` and the internet; about 1 GB of packages and 3 GB for the model) |
| Change a description | `sh tools/bank.sh edit <id>`, change the file, then `sh tools/bank.sh file` |
| See the items that look almost the same | `content-bank/.index/near-duplicates.txt` (the index writes it) |
| Make the picture vectors of some items again | `sh tools/bank.sh reindex <id> [<id> ...]`, then the night index |
| Make all the vectors again | `sh tools/bank.sh index --rebuild` (at night) |
| Delete items from the bank | `sh tools/bank.sh remove <id> [<id> ...]` shows the list. Add `--yes` to delete |
| Write `CATALOG.md` again | `sh tools/bank.sh catalog` |

To remove an item from the bank, tell the agent. The agent runs `remove` without `--yes` first, so that no file goes by accident.

The tool is `tools/bank.py`. Its packages are in `tools/.venv-bank/`, and the list is `tools/bank-requirements.txt`.

## Platform support

The bank works best on macOS. On macOS it uses `sips` (HEIC and DNG photos), `pmset` (the battery guard), `memory_pressure` (the memory guard) and `caffeinate`. On Linux, the guards that need these tools do not run, and HEIC photos need a conversion before `scan`. Contributions for Linux are welcome.
