#!/bin/sh
# Check the setup:  sh tools/doctor.sh
# ok: ready.  warn: an optional part is missing.  FAIL: correct it before you build a piece.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
FAILS=0
ok()   { echo "ok    $*"; }
warn() { echo "warn  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }
# true when version $1 is at least $2 (dotted numbers)
atleast() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -t. -k1,1n -k2,2n -k3,3n | head -1)" = "$2" ]; }

if command -v node >/dev/null; then
  v=$(node --version | sed 's/^v//')
  if atleast "$v" 20.18.1; then ok "node $v"; else fail "node $v: version 20.18.1 or later is necessary"; fi
else fail "node is missing: install Node.js 20.18 or later"; fi

if command -v python3 >/dev/null; then
  v=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
  if atleast "$v" 3.10; then ok "python3 $v"; else fail "python3 $v: version 3.10 or later is necessary"; fi
else fail "python3 is missing"; fi

for t in ffmpeg ffprobe; do
  if command -v $t >/dev/null; then ok "$t $($t -version | head -1 | awk '{print $3}')"; else fail "$t is missing (macOS: brew install ffmpeg)"; fi
done
if command -v ffmpeg >/dev/null; then
  ffmpeg -hide_banner -filters 2>/dev/null | grep -q ' zscale ' && ok "ffmpeg has zscale (HDR tone mapping)" \
    || warn "ffmpeg has no zscale: iPhone HLG clips look flat; add a grade (docs/lessons.md)"
fi

if [ -x node_modules/.bin/openedit ]; then ok "open-edit CLI $(node -p "require('./node_modules/@veedstudio/openedit-cli/package.json').version")"
else fail "the open-edit CLI is not installed: run npm install (or sh tools/setup.sh)"; fi
[ -f .claude/skills/open-edit/SKILL.md ] && ok "open-edit skill" || warn "the open-edit skill is not installed: run sh tools/setup.sh"

command -v uv >/dev/null && ok "uv $(uv --version | awk '{print $2}')" || warn "uv is missing: the content bank and the video-studio tools need it"
[ -x tools/.venv-bank/bin/python ] && ok "content bank tool" || warn "the content bank tool is not installed (optional): sh tools/bank.sh setup"

if [ -f .env ]; then
  for k in RUNWARE_API_KEY ELEVENLABS_API_KEY GEMINI_API_KEY FAL_KEY; do
    grep -q "^$k=..*" .env && ok "$k is set" || warn "$k is not set (optional)"
  done
else
  warn "no .env: the paid services are off (optional; sh tools/setup.sh makes it)"
fi

echo
if [ $FAILS -gt 0 ]; then echo "$FAILS problem(s). Correct each FAIL line."; exit 1; fi
echo "ready. Build the example: sh channels/demo-reel/00-hello/build.sh"
