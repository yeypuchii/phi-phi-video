#!/bin/sh
# Start a new piece:  sh tools/new.sh <channel> <slug> [post-date YYYY-MM-DD] [number] --kind "<kind>" --motion "<motion>"
#   channel  a folder in channels/ (one with a PROJECTS.md), such as demo-reel or pov-montage
#   slug     lowercase words with hyphens, such as morning-routine
#   number   the piece number in that channel; default: one more than the highest number there
#   --kind   the kind of video, such as "talk to camera with subtitles" or "motion graphics over a voice-over"
#   --motion the motion this piece needs: "expressive" (the default), "calm", "cut to the beat", "library <slug>"
#            (docs/motion.md). The channel rules set the look, not the motion.
# Makes channels/<channel>/<NN>-<slug>/: the shared files from template/ (motion.js too), then the channel's own
# template/ on top (except its extras/), and brands/<brand>/web as brand/ when channel.conf names a brand.
# Adds a row to channels/<channel>/PROJECTS.md.
# channel.conf (optional, key=value lines):  brand=studio   where=Instagram Reel
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
USAGE='usage: sh tools/new.sh <channel> <slug> [post-date YYYY-MM-DD] [number] --kind "<kind of video>" --motion "<motion>"'
KIND=
MOTION=
N=0
while [ $# -gt 0 ]; do
  case "$1" in
    --kind | --motion )
      [ $# -ge 2 ] || { echo "$1 needs a value"; echo "$USAGE"; exit 1; }
      case "$1" in --kind ) KIND=$2 ;; * ) MOTION=$2 ;; esac
      shift 2 ;;
    * ) N=$((N + 1)); eval "ARG$N=\$1"; shift ;;
  esac
done
CHANNEL=${ARG1:-}
CHANNEL=${CHANNEL%/}
CHANNEL=${CHANNEL#channels/}
SLUG=${ARG2:-}
DATE=${ARG3:-}
NUM=${ARG4:-}

if [ -z "$CHANNEL" ] || [ ! -f "$ROOT/channels/$CHANNEL/PROJECTS.md" ]; then
  echo "$USAGE"
  echo "channels: $(cd "$ROOT/channels" && ls -d */PROJECTS.md 2>/dev/null | sed 's|/PROJECTS.md||' | tr '\n' ' ')"
  echo "To make a channel, copy channels/demo-reel (docs/channels.md)."
  exit 1
fi
case "$SLUG" in
  "" | *[!a-z0-9-]* | -* ) echo "slug: lowercase letters, digits and hyphens, such as morning-routine"; exit 1 ;;
esac
case "$DATE" in
  "" | [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] ) ;;
  * ) echo "post date must be YYYY-MM-DD"; exit 1 ;;
esac
case "$NUM" in
  *[!0-9]* ) echo "number must be digits"; exit 1 ;;
esac

A="$ROOT/channels/$CHANNEL"
CHPATH="channels/$CHANNEL"
# channel.conf: key=value lines (brand, where); read with sed, never run as a script
conf() { [ -f "$A/channel.conf" ] && sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*//p" "$A/channel.conf" | tail -1 | tr -d '\r'; }
BRAND=$(conf brand)
WHERE=$(conf where)
WHERE=${WHERE:-Instagram Reel}
if [ -z "$NUM" ]; then
  NUM=$(ls "$A" | awk -F- '/^[0-9]+-/ { n = $1 + 0; if (n > m) m = n } END { print m + 1 }')
fi
NN=$(printf %02d "$(echo "$NUM" | sed 's/^0*\([0-9]\)/\1/')")
PIECE="$NN-$SLUG"
P="$A/$PIECE"
[ -e "$P" ] && { echo "$CHPATH/$PIECE is there already"; exit 1; }
ls "$A" | grep -q "^$NN-" && { echo "number $NN is taken in $CHPATH: $(ls "$A" | grep "^$NN-")"; exit 1; }
if [ -n "$BRAND" ] && [ ! -d "$ROOT/brands/$BRAND/web" ]; then
  echo "channel.conf names the brand $BRAND, but brands/$BRAND/web is not there"; exit 1
fi

TITLE=$(echo "$SLUG" | tr '-' ' ' | awk '{ $1 = toupper(substr($1, 1, 1)) substr($1, 2); print }')
TODAY=$(date +%Y-%m-%d)
SHOWDATE=${DATE:-"(post date to be set)"}
# the kind and the motion are free text: one line, "|" kept out of the table, the characters that sed reads escaped
sedtext() { printf '%s' "$1" | tr '\n' ' ' | sed -e 's/|/\\|/g' -e 's/[\\&|]/\\&/g'; }
SHOWKIND=$(sedtext "${KIND:-(not set: ask the user)}")
SHOWMOTION=$(sedtext "${MOTION:-expressive (the default)}")
SHOWWHERE=$(sedtext "$WHERE")
fill() {
  sed -e "s|{{TITLE}}|$TITLE|g" -e "s|{{DATE}}|$SHOWDATE|g" -e "s|{{PIECE}}|$PIECE|g" -e "s|{{NUM}}|$NN|g" \
      -e "s|{{CHPATH}}|$CHPATH|g" -e "s|{{CHANNEL}}|$CHANNEL|g" -e "s|{{TODAY}}|$TODAY|g" \
      -e "s|{{KIND}}|$SHOWKIND|g" -e "s|{{MOTION}}|$SHOWMOTION|g" -e "s|{{WHERE}}|$SHOWWHERE|g" \
      -e "s|{{BRAND}}|${BRAND:-none}|g" "$1" > "$2"
}

mkdir -p "$P/footage" "$P/transcripts" "$P/media" "$P/audio" "$P/qa" "$P/out"
[ -n "$BRAND" ] && cp -R "$ROOT/brands/$BRAND/web" "$P/brand"
for f in prep.py build.sh NOTES.md; do
  fill "$ROOT/template/$f" "$P/$f"
done
cp "$ROOT/template/motion.js" "$P/motion.js"
# the channel's own template on top: text files get the names filled in, other files (fonts) are copied
[ -d "$A/template" ] && (cd "$A/template" && find . -type f -not -path './extras/*' -not -name '.DS_Store') | while IFS= read -r f; do
  mkdir -p "$P/$(dirname "$f")"
  case "$f" in
    *.html | *.md | *.py | *.sh | *.css | *.js ) fill "$A/template/$f" "$P/$f" ;;
    * ) cp "$A/template/$f" "$P/$f" ;;
  esac
done

# the new row goes at the end of the first table in PROJECTS.md (the pieces in progress)
ROW="| $NN | [$PIECE]($PIECE/NOTES.md) | ${DATE:-–} | $SHOWWHERE | footage | – |"
awk -v row="$ROW" '
  !done && intable && !/^\|/ { print row; done = 1 }
  /^\|/ { intable = 1 }
  { print }
  END { if (!done) print row }
' "$A/PROJECTS.md" > "$A/PROJECTS.md.tmp" && mv "$A/PROJECTS.md.tmp" "$A/PROJECTS.md"

echo "$CHPATH/$PIECE is ready."
[ -z "$KIND" ] && echo "  The kind of video is not set. Ask for it, and write it in the table of NOTES.md."
[ -z "$MOTION" ] && echo "  Motion: expressive (the default). Give --motion for another motion."
echo "  1. Put the clips in $CHPATH/$PIECE/footage/"
echo "  2. sh tools/transcribe.sh $CHPATH/$PIECE"
echo "  3. Write the brief in NOTES.md, the shots and sound in prep.py, the type in index.html"
echo "  4. sh $CHPATH/$PIECE/build.sh"
