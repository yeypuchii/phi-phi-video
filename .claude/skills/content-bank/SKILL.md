---
name: content-bank
description: The library of B-roll in content-bank/ - the user's own videos and photos, each with a description, searched by words, by meaning and by look. Use it to process new files from content-bank/raw/ ("process the content bank", "process raw"), to find B-roll for a piece ("find B-roll", "what do we have for this beat"), to put a bank item into a piece, or to change a description.
---

# Content bank

The content bank is `content-bank/`. It holds the videos and photos of the user for B-roll. Each item has a description, a contact sheet, and vectors for the search.

Each agent uses this same skill. `.agents/skills/content-bank` is a link to `.claude/skills/content-bank`.

One tool does all the changes: `sh tools/bank.sh <command>`. Run it from the top folder of the repo. `content-bank/README.md` gives the layout and the data.

You do three jobs with this skill:

1. Process the new files in `content-bank/raw/`.
2. Find B-roll for a piece, and put it in the piece.
3. Change a description.

## Rules

- Make each change with `sh tools/bank.sh`. Do not move, rename, or delete a file in `content-bank/` by hand.
- Do not change `catalog.jsonl` or `CATALOG.md` by hand. The tool writes them.
- Do not run `sh tools/bank.sh index` during the day. It runs the local AI model for many minutes. The user runs it at night.
- Name a person only from the user's note, the folder name, the file name, or `content-bank/NAMES.md`. Do not get a name from a face.
- Write each description in English. Keep the local names of things in Latin letters (for example: diya, paella, samovar).
- Do not delete a file of the user. A file that does not go into the bank gets a `reject` reason. The tool moves it to `raw/_rejected/`.
- Delete an item from the bank only when the user tells you to. Run `sh tools/bank.sh remove <id> [...]` to see the list. Then run it again with `--yes`.
- `scan` shows a note for a file that the user removed from the bank before. Give that file a `reject` reason. Add it again only when the user tells you to.
- Write only what you can see or know. If you do not know a fact, write `unknown`.
- Ignore the sound of a clip. A description has no field for the sound, and the index does not read the speech. If a person talks in the frame, write that in `what`.

## Job 1: Process the raw folder

The user puts new videos and photos in `content-bank/raw/`. A folder in `raw/` can have a `note.txt` with facts about its files (the trip, the names of the people).

1. Run `sh tools/bank.sh scan`.
   The tool makes one folder in `content-bank/.work/` for each new file. The folder has `sheet.jpg` and `describe.json`.
2. Read `content-bank/NAMES.md`. If it is not there, ask the user for the names, or copy `NAMES.example.md`.
3. For each item in the list, open `sheet.jpg` as a picture and look at it.
   For a video, the sheet shows frames from the full clip. Each frame shows its time.
4. Read the `_facts` and the `_user_note` in `describe.json`.
5. Fill the fields of `describe.json`. "The fields" below gives the rules.
   Do not change a field that starts with `_`.
6. After each 10 items, run `sh tools/bank.sh file`.
   The tool gives each item an ID, moves the file to `videos/` or `photos/`, and writes the catalogue.
7. If the tool shows errors, correct that `describe.json` and run `file` again.
8. Tell the user the result: the number of filed items, the rejects, the duplicates, and your questions (for example, a person without a name).
9. Tell the user to run the index at night: `sh tools/bank.sh index --until 07:00`.

If your tool can open a video file, do that also. Then you can make sure that the moments are correct.

If your tool has a size limit for files, for a larger clip make a small copy in your scratch folder with `ffmpeg` (480 px high, 15 frames for each second, no sound). Then open the copy.

A batch of more than 30 items is large. Do it in groups of 10, and run `file` after each group. Then the work stays safe if the session stops.

### The fields

| Field | What you write | Example |
|---|---|---|
| `slug` | 2 to 7 lowercase words with hyphens: the subject, the action, the place. It becomes the file name. | `woman-kneads-dough-kitchen` |
| `what` | One sentence, 30 words maximum. Who does what, and where. Present tense. Start with the subject. | `An old woman kneads dough in a steel bowl in a sunlit kitchen, then laughs.` |
| `moments` | Video only. 1 to 5 parts of the clip that an editor can cut out. Each has `at` (`m:ss-m:ss`, from the times on the sheet) and one line. A clip of less than 8 s can have none. | `{"at": "0:02-0:09", "what": "close-up, flour on her hands, no face"}` |
| `people` | Who is on screen, and how much you see: face, hands only, from behind. `none` if there are no persons. | `old woman, 70s, face in 0:15-0:21` |
| `place` | The room or the site. The city or the country if you know it. | `home kitchen, Lisbon` |
| `look` | Shot size (close-up, mid, wide, top view), camera (static, handheld, pan), light, main colours. Do not write the shape: the facts have it. | `close-up then mid, handheld, warm window light, ochre and steel` |
| `mood` | 2 or 3 words. | `warm, unhurried` |
| `good_for` | 2 to 5 uses in a story: themes and beats. This field has the largest effect on the search by meaning. | `["food memory", "hands at work", "a recipe only she knows"]` |
| `text_space` | The clean area of the frame for type, or `none`. | `top third is a plain wall` |
| `avoid` | Bad parts and problems, with times. Empty if there are none. | `0:24-0:29 out of focus; brand logo on the bag` |
| `quality` | 1 to 5. 5: sharp, stable, good light. 3: usable. 1: only if there is no other clip. | `4` |
| `tags` | 3 to 10 short words: objects, actions, the setting, the season, the festival. | `["kitchen", "dough", "bread", "hands", "morning"]` |
| `source` | `own` for the footage of the user. For other footage, the source and the licence. | `Pexels 13366657 (Pexels licence)` |
| `reject` | Empty, or the reason this file must not go into the bank. Use it only for clear cases: a pocket video, a black frame, the motion part of a Live Photo with no value. | `pocket video, only the floor` |

Think of the channels in `channels/` when you write `good_for`. Read their `PROJECTS.md` to learn the stories that each channel tells.

A good `what` is specific:

- Good: `A man swings a hanging log and rings a large temple bell, then turns and laughs.`
- Bad: `A nice video of a temple visit.` It has no subject, no action, and an opinion.

If two items are almost the same (a burst, two takes), describe each of them. Write the difference in `what` or in `avoid`, and give the better one the higher `quality`.
To refer to the other item, write its original file name (`IMG_4567.MOV`). `file` changes that name to the item number.

## Job 2: Find B-roll for a piece

1. Read the brief and the timeline of the piece. Make a list of the beats that need a picture.
2. Write one query for each beat. Say what the picture shows or what it means.
3. Run all the queries in one command, with the filters of the piece:
   `sh tools/bank.sh find "a woman waits for a phone call" "hands make tea" --shape vertical --min 3`
4. Open the `preview` of each good result as a picture and look at it.
   The list gives candidates. You make the decision with your eyes.
5. Make sure that the moment, the text space, and the `avoid` line agree with the beat.
6. Put each item that you pick in the piece:
   `sh tools/bank.sh use <id> channels/<channel>/<piece> --at 0:02-0:09`
   The tool clones the file to `footage/bank/` of the piece and writes the row in `NOTES.md`.
7. Use the file from `footage/bank/` in `prep.py`, with the times of the moment.
8. If the bank has no fit for a beat, tell the user what is missing. The user can film it or add it to `raw/`.

Facts about the search:

- A query can be in English or in another language that the model knows.
- `find` loads the text part of the AI model for some seconds (less than 2 GB). During a render, add `--words`: that search does not load the model.
- `best moment by look` is the 4 s window that the model found. The `moment` lines are from the description. Look at the sheet to decide.
- `--like <id>` finds items that look like a bank item. `--like <picture file>` does the same for a frame of a reference reel.
- Filters: `--kind video|photo`, `--shape vertical|horizontal|square`, `--min <s>`, `--max <s>`, `--quality <n>`, `--unused`, `--top <n>`.
- A new item has no vectors until the next night index. Until then, `find` gets it only by its words.
- `used N×` shows that earlier pieces used the item. Prefer an item that is not used, if it fits as well.
- If `source` is not `own`, write the credit in `NOTES.md` of the piece ("Credits and licences").

## Job 3: Change a description

1. Run `sh tools/bank.sh edit <id>`. The tool writes `content-bank/.work/edit-<id>.json`.
2. Change the fields in that file.
3. Run `sh tools/bank.sh file`. If the slug changed, the tool renames the media file.

Use this job when the user gives you a name, a place, or a correction for an item.

## The night index

`sh tools/bank.sh index --until 07:00` does the heavy work for each new item:

- one vector for each photo, and one for each 4 s window of each video (the search by look)
- one vector for each description (the search by meaning)

The command does not start on battery, with low memory, or while a render or a build runs. It stops at the time limit, and the next run continues. The log is `content-bank/.index/index.log`.

After a run, read the last line of the log. It gives the number of items that are left. A line with `FAILED` shows an item that the index could not do.

If the picture vectors of an item are wrong, run `sh tools/bank.sh reindex <id>`. The next night index makes them again.

Run it only when the user tells you to. If the user tells you to start it for the night, start it in the background. Then give the user the path of the log.

## Commands

| Command | Function |
|---|---|
| `sh tools/bank.sh status` | Shows what waits in `raw/`, the size of the bank, the items without an index, and the free disk space |
| `sh tools/bank.sh scan` | Makes the facts, the sheet and `describe.json` for each new file in `raw/` |
| `sh tools/bank.sh file` | Files each described item, applies each edit, and writes the catalogue |
| `sh tools/bank.sh find "<query>" [...]` | Searches by words, meaning and look. `--words` searches by words only |
| `sh tools/bank.sh show <id>` | Prints one item with all its data |
| `sh tools/bank.sh edit <id>` | Makes the edit file for a description |
| `sh tools/bank.sh use <id> channels/<channel>/<piece> [--at a-b]` | Clones the item into the piece and records the use |
| `sh tools/bank.sh index --until 07:00` | The night index. `--rebuild` makes all the vectors again |
| `sh tools/bank.sh reindex <id> [...]` | Marks items: the next night index makes their picture vectors again. It does no heavy work |
| `sh tools/bank.sh remove <id> [...]` | Shows the items that go out of the bank. With `--yes`, it deletes them: the file, the preview, the vectors and the catalogue line |
| `sh tools/bank.sh catalog` | Writes `CATALOG.md` again |
| `sh tools/bank.sh setup` | Installs the tool and the local model (one time) |
