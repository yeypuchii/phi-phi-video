#!/bin/sh
# Build and render this piece:  sh channels/demo-reel/00-hello/build.sh [--from <s> --to <s>]
#   prep.py cuts media/cut.mp4 and builds audio/master.wav (only what is out of date),
#   render draws index.html over it (--from/--to re-render only that stretch),
#   mux-audio lays the sound on: out/00-hello.mp4 (silent when SOUND is empty, for music added in the app)
set -e
R=$(cd "$(dirname "$0")" && pwd)
cd "$R/../../.."   # the top folder of the repo: channels/<channel>/<piece>/
FPS=30
OE="npx --no-install @veedstudio/openedit-cli"
python3 -I "$R/prep.py"
$OE render "$R/index.html" --out "$R/index-silent.mp4" --fps $FPS --duration "$(python3 -I "$R/prep.py" --duration)" "$@"
mkdir -p "$R/out"
if [ -f "$R/audio/master.wav" ]; then
  $OE mux-audio --video "$R/index-silent.mp4" --audio "$R/audio/master.wav" --out "$R/out/$(basename "$R").mp4" --no-loudnorm
else
  cp "$R/index-silent.mp4" "$R/out/$(basename "$R").mp4"
  echo "no audio/master.wav: out/$(basename "$R").mp4 is silent"
fi
