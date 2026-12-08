# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Is this machine ready to make a video? Free and read-only. Run it at the start of every job.

    uv run .claude/skills/video-studio/tools/doctor.py

FAIL  a thing every video needs (uv, ffmpeg, ffprobe). Exit status 1.
WARN  a thing only some lanes need (a provider key, yt-dlp, HyperFrames, Manim, LaTeX).
      The line says which lane stops without it. Exit status stays 0.
The only network call is a free read of the ElevenLabs subscription, when that key is set.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ENV_FILE, PROJECTS_DIR, REPO_DIR, load_env  # noqa: E402

ok = True
MAC = platform.system() == "Darwin"


def line(level: str, what: str, detail: str) -> None:
    global ok
    ok = ok and level != "FAIL"
    print(f"{level:<4} {what:<20} {detail}")


def version(cmd: list[str]) -> str | None:
    if not shutil.which(cmd[0]):
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = (r.stdout or r.stderr).strip().splitlines()
    return (out[0] if out else "present") if r.returncode == 0 else None


def install(mac: str, other: str) -> str:
    return mac if MAC else other


def main() -> None:
    load_env()
    print(f"repo root: {REPO_DIR}")
    print(f"keys from: the shell, then {ENV_FILE}{'' if ENV_FILE.exists() else ' (not found)'}\n")

    tools = [
        # name, command, required, why, install hint
        ("uv", ["uv", "--version"], True, "runs every tool", "https://docs.astral.sh/uv/getting-started/installation/"),
        ("ffmpeg", ["ffmpeg", "-version"], True, "render, mix, critic",
         install("brew install ffmpeg", "apt install ffmpeg (or your package manager)")),
        ("ffprobe", ["ffprobe", "-version"], True, "render, critic", "ships with ffmpeg"),
        ("yt-dlp", ["yt-dlp", "--version"], False, "stock lane (stock.py)", install("brew install yt-dlp", "pipx install yt-dlp")),
        ("node", ["node", "--version"], False, "film kit, Revideo, HyperFrames", "https://nodejs.org (v20 or later)"),
        ("hyperframes", ["hyperframes", "--version"], False, "motion lane: HyperFrames", "npm i -g hyperframes"),
        ("manim", ["manim", "--version"], False, "motion lane: Manim", "uv tool install manim"),
        ("latex", ["latex", "--version"], False, "Manim MathTex and numbered axes",
         install("brew install --cask basictex (see references/lanes.md)", "apt install texlive-latex-extra")),
        ("otiotool", ["otiotool", "--help"], False, "inspect .otio files by hand", "uv tool install opentimelineio"),
    ]
    for name, cmd, need, why, fix in tools:
        v = version(cmd)
        if v:
            line("PASS", name, v[:70])
        else:
            line("FAIL" if need else "WARN", name, f"missing ({why}): {fix}")

    if shutil.which("say"):
        line("PASS", "scratch voice", "macOS say (timeline.py --scratch-vo)")
    elif shutil.which("espeak-ng") or shutil.which("espeak"):
        line("PASS", "scratch voice", "espeak (timeline.py --scratch-vo)")
    else:
        line("WARN", "scratch voice", "no `say` or `espeak-ng`: --scratch-vo will not work (apt install espeak-ng)")

    keys = [
        ("RUNWARE_API_KEY", "reference images, keyframes, AI video (gen.py)"),
        ("GEMINI_API_KEY", "Gemini TTS narration, critic --gemini"),
        ("ELEVENLABS_API_KEY", "ElevenLabs narration, music, sound effects, critic transcript"),
    ]
    for key, why in keys:
        if os.environ.get(key):
            line("PASS", key, f"set ({why})")
        else:
            line("WARN", key, f"not set: no {why}")
    if not any(os.environ.get(k) for k in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY")):
        line("WARN", "narration", "no Gemini or ElevenLabs key: only the free --scratch-vo voice is available")

    key = os.environ.get("ELEVENLABS_API_KEY")
    if key:
        req = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                s = json.loads(r.read())
            left = s["character_limit"] - s["character_count"]
            line("PASS" if left > 5000 else "WARN", "eleven credits",
                 f"{left:,} of {s['character_limit']:,} left ({s.get('tier', '?')})")
        except (urllib.error.URLError, ValueError, KeyError, TimeoutError) as e:
            line("WARN", "eleven credits", f"could not read the subscription ({type(e).__name__})")

    line("PASS", "projects", str(PROJECTS_DIR))
    print("\nPrices change. Check tools/prices.json against the provider before each paid call.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
