#!/bin/sh
# After a piece is posted, delete what its build can make again:
#   sh tools/tidy.sh channels/<channel>/<piece>          list what would go, and the space it frees
#   sh tools/tidy.sh channels/<channel>/<piece> --yes    delete it
# Goes: render caches (*.render/), silent renders (*silent.mp4), qa/ stills, media/cut.mp4,
#       audio/mix.wav and audio/master.wav (prep.py makes all of them again from footage/).
# Stays: footage/, transcripts/, the page, prep.py, build.sh, NOTES.md, brand/, out/, other audio.
set -e
[ -f "$1/NOTES.md" ] || { echo "usage: sh tools/tidy.sh channels/<channel>/<piece> [--yes]"; exit 1; }
P=$1
LIST=$( { find "$P" -maxdepth 1 \( -name '*.render' -o -name '*silent.mp4' \);
          find "$P/qa" -mindepth 1 -maxdepth 1 2>/dev/null;
          find "$P/media" -maxdepth 1 -name 'cut.mp4' 2>/dev/null;
          find "$P/audio" -maxdepth 1 \( -name mix.wav -o -name master.wav \) 2>/dev/null; } )
[ -n "$LIST" ] || { echo "nothing to tidy in $P"; exit 0; }
echo "$LIST" | while IFS= read -r f; do du -sh "$f"; done
echo "total: $(echo "$LIST" | tr '\n' '\0' | xargs -0 du -ck | tail -1 | awk '{ printf "%.0f MB", $1 / 1024 }')"
if [ "$2" = "--yes" ]; then
  echo "$LIST" | tr '\n' '\0' | xargs -0 rm -rf
  echo "deleted. Set the piece's status to tidied in PROJECTS.md."
else
  echo "nothing deleted; add --yes to delete these."
fi
