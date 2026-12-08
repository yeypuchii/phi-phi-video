#!/bin/sh
# The checks of CI:  sh tools/check.sh
#   shell syntax, Python syntax, JavaScript syntax, a test of cues.mjs, a test of new.sh in a scratch copy,
#   and a scan of the tracked files for keys, tokens and private home paths.
# It needs node and python3. It does not need ffmpeg, the CLI, or the internet.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
FAILS=0
ok()   { echo "ok    $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
# the files to check: tracked files in a git repo, else each file outside the ignored folders
files() {
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    { git ls-files; git ls-files --others --exclude-standard; } | sort -u
  else
    find . -type f -not -path './.git/*' -not -path '*/node_modules/*' -not -path '*/.venv*' | sed 's|^\./||'
  fi
}
files > "$TMP/files"

# 1. shell syntax
n=0; for f in $(grep -E '\.sh$' "$TMP/files"); do [ -f "$f" ] || continue; sh -n "$f" || fail "sh -n $f"; n=$((n + 1)); done
ok "shell syntax ($n files)"

# 2. Python syntax (the template has {{...}} only in strings and comments, so it compiles)
n=0; for f in $(grep -E '\.py$' "$TMP/files"); do [ -f "$f" ] || continue
  PYTHONPYCACHEPREFIX="$TMP/pyc" python3 -m py_compile "$f" || fail "py_compile $f"; n=$((n + 1)); done
ok "Python syntax ($n files)"

# 3. JavaScript syntax: .mjs files and the classic scripts (the film kit has ES modules: film-kit checks them with tsc)
n=0; for f in $(grep -E '\.mjs$|^template/motion\.js$' "$TMP/files"); do [ -f "$f" ] || continue
  node --check "$f" || fail "node --check $f"; n=$((n + 1)); done
ok "JavaScript syntax ($n files)"

# 4. cues.mjs gives timed cues
for b in brands/*/cues.mjs; do
  out=$(node "$b" tools/test/transcript.json)
  echo "$out" | grep -q 'data-cue="0.20,' && echo "$out" | grep -q 'data-w="2.60"' && ok "$b" || fail "$b: unexpected output"
  node "$b" tools/test/transcript.json --motion calm | grep -q -- '--in:' || fail "$b --motion calm"
done

# 5. new.sh makes a piece (in a scratch copy, so the real channels do not change)
mkdir -p "$TMP/repo"
cp -R tools template channels brands "$TMP/repo/"
for c in "$TMP"/repo/channels/*/; do
  name=$(basename "$c")
  sh "$TMP/repo/tools/new.sh" "$name" check-piece 2026-01-31 --kind "test" >/dev/null || { fail "new.sh $name"; continue; }
  p=$(ls -d "$c"*-check-piece)
  for f in index.html prep.py build.sh NOTES.md motion.js; do [ -f "$p/$f" ] || fail "new.sh $name: no $f"; done
  grep -q '{{' "$p/NOTES.md" "$p/index.html" "$p/prep.py" "$p/build.sh" && fail "new.sh $name: a {{placeholder}} is left"
  grep -q 'check-piece' "$c/PROJECTS.md" || fail "new.sh $name: no row in PROJECTS.md"
  python3 -I "$p/prep.py" --duration >/dev/null || fail "new.sh $name: prep.py --duration"
  ok "new.sh $name"
done

# Test picture and sound when the media tools are available.
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  python3 -I -B tools/test/test_prep.py && ok "prep.py picture and sound" || fail "prep.py picture and sound"
else
  echo "skip  prep.py picture and sound (needs ffmpeg and ffprobe)"
fi

# 6. no keys, tokens or private home paths in the files
PAT='(sk-[A-Za-z0-9_-]{20,}|sk_live_[A-Za-z0-9]{10,}|AKIA[0-9A-Z]{16}|gh[opsu]_[A-Za-z0-9]{30,}|xox[abp]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|/Users/[A-Za-z0-9._-]+/|/home/[a-z][a-z0-9._-]*/)'
grep -v -E '\.(woff2|png|jpg|ico)$' "$TMP/files" | grep -v '^tools/check.sh$' | while IFS= read -r f; do
  [ -f "$f" ] && grep -I -n -E "$PAT" "$f" /dev/null
done > "$TMP/leaks" || true
if [ -s "$TMP/leaks" ]; then fail "possible keys or private paths:"; cat "$TMP/leaks"; else ok "no keys, tokens or private paths"; fi
for f in .env .open-edit-prefs.json; do grep -qx "$f" "$TMP/files" && fail "$f must not be in git"; done

echo
[ $FAILS -eq 0 ] && echo "all checks passed" || { echo "$FAILS check(s) failed"; exit 1; }
