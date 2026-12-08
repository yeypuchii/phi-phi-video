# Content bank

The content bank is a local library of your own B-roll. Each item has a description that an agent writes, a contact sheet, and vectors for the search. The search uses the words, the meaning, and the look of the pictures. A local model makes the vectors (EmbeddingGemma 2). No file goes to the internet.

- The full description is in [content-bank/README.md](../content-bank/README.md).
- The steps for an agent are in [.claude/skills/content-bank/SKILL.md](../.claude/skills/content-bank/SKILL.md).
- The tool is `sh tools/bank.sh` (`tools/bank.py`).

## Quick start

```sh
sh tools/bank.sh setup                                  # one time: the packages and the model
cp content-bank/NAMES.example.md content-bank/NAMES.md  # the names of the people in your clips
# put videos and photos in content-bank/raw/, then tell the agent: "process the content bank"
sh tools/bank.sh index --until 07:00                    # at night: the vectors
sh tools/bank.sh find "hands make tea" --shape vertical
sh tools/bank.sh use <id> channels/<channel>/<piece> --at 0:02-0:09
```
## Linux support

The content bank supports macOS and Linux.

On Linux, install these system dependencies before setup:
- Python 3.12
- `uv`
- `ffmpeg`

Then run `sh tools/bank.sh setup` to install the Python packages, including `pillow-heif` for HEIC photos.

The tool reads memory information from `/proc/meminfo` and checks battery status through `/sys/class/power_supply`. Photo conversion uses Pillow.

## Commands

| Command | Function |
|---|---|
| `setup` | Installs the Python packages and the local model (one time, needs the internet) |
| `status` | Shows what waits in `raw/`, the size of the bank, the items without an index, and the free disk space |
| `scan` | Makes the facts, the contact sheet and `describe.json` for each new file in `raw/` |
| `file` | Files each described item, applies each edit, and writes the catalogue |
| `find "<query>" [...]` | Searches by words, meaning and look. `--words` searches without the model |
| `show <id>` | Prints one item |
| `edit <id>` | Makes the edit file for a description (then `file`) |
| `use <id> <piece> [--at a-b]` | Puts the item in `footage/bank/` of a piece and records the use |
| `index [--until 07:00]` | Makes the vectors of new items. Heavy: run it at night |
| `reindex <id> [...]` | Marks items: the next index makes their picture vectors again |
| `remove <id> [...] [--yes]` | Shows the items that go out of the bank. `--yes` deletes them |
| `catalog` | Writes `CATALOG.md` again |

## Privacy

Your catalogue describes the people in your footage. Git does not keep the catalogue, `NAMES.md`, or the media in this repo. Name a person only from a note of the user, a folder name, a file name, or `NAMES.md`. Do not get a name from a face.
