#!/bin/sh
# The content bank tool:  sh tools/bank.sh <command> [options]
#   setup                      install the Python packages and the local model (one time, needs the internet)
#   status                     what waits in raw/, what is in the bank, what has no index, the disk space
#   scan                       look at each new file in content-bank/raw/: facts, contact sheet, describe.json
#   file                       move each described file into videos/ or photos/ and write the catalogue
#   find "<words>" [...]       search the bank (words + meaning + look); --words searches without the AI model
#   show <id>                  print one item
#   edit <id>                  make .work/edit-<id>.json to change a description (then: file)
#   use <id> channels/<channel>/<piece> clone an item into the footage/bank/ of a piece and record the use
#   index [--until 07:00]      NIGHT ONLY: run the local AI model on new items (the vectors)
#   reindex <id> [...]         mark items: the next index makes their picture vectors again
#   remove <id> [...] [--yes]  show items that go out of the bank; --yes deletes them (only when the user says so)
#   catalog                    write CATALOG.md again
# content-bank/README.md gives the full description. All the commands but setup run without the internet.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
VENV="$ROOT/tools/.venv-bank"
if [ "${1:-}" = "setup" ]; then
if ! command -v uv >/dev/null; then
  echo "uv is missing. Install it using your package manager or https://docs.astral.sh/uv/."
  exit 1
fi

if ! command -v ffmpeg >/dev/null; then
    echo "ffmpeg is missing. Install it using your package manager."
    exit 1
fi
  [ -x "$VENV/bin/python" ] || uv venv -q --python 3.12 "$VENV"
  VIRTUAL_ENV="$VENV" uv pip install -q -r "$ROOT/tools/bank-requirements.txt"
fi
[ -x "$VENV/bin/python" ] || { echo "The content bank tool is not installed. Run: sh tools/bank.sh setup"; exit 1; }
exec "$VENV/bin/python" -I "$ROOT/tools/bank.py" "$@"
