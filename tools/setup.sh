#!/bin/sh
# One-time setup:  sh tools/setup.sh
#   1. installs the open-edit CLI (npm install) when node_modules/ is missing
#   2. copies the open-edit agent skill from the CLI package to .claude/skills/ and .agents/skills/
#   3. makes .env from .env.example when .env is missing (then put your keys in .env)
# Run it again after an update of the CLI, to get the new skill.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
[ -d node_modules/@veedstudio/openedit-cli ] || npm install --no-audit --no-fund
SKILL=node_modules/@veedstudio/openedit-cli/.claude/skills/open-edit
if [ -d "$SKILL" ]; then
  for d in .claude/skills .agents/skills; do
    mkdir -p "$d"
    rm -rf "$d/open-edit"
    cp -R "$SKILL" "$d/open-edit"
  done
  echo "ok    the open-edit skill is in .claude/skills/ and .agents/skills/"
else
  echo "warn  the CLI package has no skill folder at $SKILL"
fi
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
  echo "ok    made .env from .env.example: put your keys in it (all are optional)"
fi
echo "Next: sh tools/doctor.sh"
