#!/bin/sh
# Transcribe a piece's clips and keep each transcript with the piece:
#   sh tools/transcribe.sh channels/<channel>/<piece> [clip ...]
# No clip names: every video and audio file in footage/. A clip that has transcripts/<clip>.json is skipped,
# so nothing is paid for twice. openedit writes each transcript to runs/<clip>/transcript.json at the top of
# the folder; this script moves it to channels/<channel>/<piece>/transcripts/<clip>.json and removes runs/ again, so two
# clips with one name (IMG_4566.MOV from two phones) never meet.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ -d "$1/footage" ] || { echo "usage: sh tools/transcribe.sh channels/<channel>/<piece> [clip ...]"; exit 1; }
P=$(cd "$1" && pwd)
shift
cd "$ROOT"
IFS='
'
set -f
[ $# -gt 0 ] || set -- $(ls "$P/footage" | grep -i -E '\.(mov|mp4|m4v|webm|mkv|mp3|m4a|wav|aac|mpeg|ogg|opus)$')
[ $# -gt 0 ] || { echo "no clips in $P/footage"; exit 1; }
mkdir -p "$P/transcripts"
MARK="$P/transcripts/.started"

for clip in "$@"; do
  name=$(basename "$clip")
  key=${name%.*}
  if [ -f "$P/transcripts/$key.json" ]; then
    echo "skip  $name (transcripts/$key.json is there)"
    continue
  fi
  touch "$MARK"
  npx --no-install @veedstudio/openedit-cli transcribe "$P/footage/$name"
  new=$(find "$ROOT/runs" -mindepth 2 -maxdepth 2 -name transcript.json -newer "$MARK" | head -1)
  if [ -z "$new" ]; then
    echo "no new transcript for $name: read the message above"
    rm -f "$MARK"
    exit 1
  fi
  mv "$new" "$P/transcripts/$key.json"
  rmdir "$(dirname "$new")" 2>/dev/null || true
  echo "ok    $name -> transcripts/$key.json"
done
rm -f "$MARK"
rmdir "$ROOT/runs" 2>/dev/null || true
