"""Shared plumbing for the video-studio tools (SKILL.md is the manual).

Every tool runs with `uv run <tool>.py ...`; uv reads each tool's inline
dependency header, so there is no venv to manage. This file has no
third-party imports so any tool can import it.

A project is a folder, by default output/videos/<slug>/ at the repo root (gitignored):
    video.json      the spine: format, style, refs, beats, shots (references/assembly.md)
    spend.jsonl     one line per paid call, written BEFORE the call returns
    refs/ keys/ clips/ motion/ stock/ audio/ build/ critic/
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TOOLS_DIR.parent


def find_root() -> Path:
    """The repo root: $PHI_PHI_ROOT, else the nearest folder above the skill that holds
    a package.json named "phi-phi-video" or a .git folder, else the folder three levels
    above the skill (<root>/.claude/skills/video-studio)."""
    env = os.environ.get("PHI_PHI_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    for d in SKILL_DIR.parents:
        pkg = d / "package.json"
        if pkg.is_file():
            try:
                if json.loads(pkg.read_text()).get("name") == "phi-phi-video":
                    return d
            except (ValueError, OSError):
                pass
        if (d / ".git").exists():
            return d
    return SKILL_DIR.parents[2]


REPO_DIR = find_root()
PROJECTS_DIR = Path(os.environ.get("VIDEO_STUDIO_PROJECTS", REPO_DIR / "output" / "videos")).expanduser()
PRICES = json.loads((TOOLS_DIR / "prices.json").read_text())

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- env

ENV_FILE = REPO_DIR / ".env"
# Aliases: a key set under the first name is also exported under the second, so the
# tools and other programs (HyperFrames, Google's SDKs) find it under either name.
ENV_ALIASES = [("GOOGLE_GENERATIVE_AI_API_KEY", "GEMINI_API_KEY"), ("GOOGLE_API_KEY", "GEMINI_API_KEY")]


def load_env() -> None:
    """Read <repo root>/.env without overriding the shell. Keys never live in the skill."""
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.removeprefix("export ").strip()
            v = v.strip().strip('"').strip("'")
            if v:
                os.environ.setdefault(k, v)
    for src, dst in ENV_ALIASES:
        if os.environ.get(src):
            os.environ.setdefault(dst, os.environ[src])


def need_env(name: str) -> str:
    load_env()
    v = os.environ.get(name)
    if not v:
        die(f"{name} is not set. Export it in the shell, or add it to {ENV_FILE} (see .env.example).")
    return v


# ---------------------------------------------------------------- project

def project_dir(arg: str) -> Path:
    """A project path, or a bare slug under PROJECTS_DIR."""
    p = Path(arg)
    if p.exists() or "/" in arg:
        return p.resolve()
    return (PROJECTS_DIR / arg).resolve()


def load_spec(d: Path) -> dict:
    f = d / "video.json"
    if not f.exists():
        die(f"no video.json in {d}")
    return json.loads(f.read_text())


def save_spec(d: Path, spec: dict) -> None:
    tmp = d / "video.json.tmp"
    tmp.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(d / "video.json")


def canvas(spec: dict) -> tuple[int, int]:
    if spec.get("size"):
        w, h = spec["size"]
        return int(w), int(h)
    return ASPECTS[spec.get("aspect", "16:9")]


def all_shots(spec: dict):
    for beat in spec.get("beats", []):
        for shot in beat.get("shots", []):
            yield beat, shot


def find_shot(spec: dict, shot_id: str) -> tuple[dict, dict]:
    for beat, shot in all_shots(spec):
        if shot["id"] == shot_id:
            return beat, shot
    die(f"no shot {shot_id!r} in video.json")
    raise AssertionError


def rel(d: Path, p: Path) -> str:
    try:
        return str(p.resolve().relative_to(d.resolve()))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- spend

def price(key: str) -> float:
    """USD per unit from prices.json ("unit" says what a unit is)."""
    if key not in PRICES["items"]:
        die(f"prices.json has no row {key!r}; add it with a source before spending")
    return float(PRICES["items"][key]["usd"])


def spent(d: Path) -> float:
    f = d / "spend.jsonl"
    if not f.exists():
        return 0.0
    # An async job writes a "submitted" row (the estimate) and later a "done" or "failed" row
    # (the real cost) under the same task id. Once closed, the estimate stops counting.
    rows = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    closed = {r["task"] for r in rows if r.get("task") and r.get("status") in ("done", "failed")}
    return sum(float(r.get("usd", 0)) for r in rows
               if r.get("status") != "failed" and not (r.get("status") == "submitted" and r.get("task") in closed))


def guard(d: Path, spec: dict, estimate: float, allow_over: bool = False) -> None:
    """Refuse a call that would take the project past budget_usd."""
    budget = float(spec.get("budget_usd", 0))
    so_far = spent(d)
    if budget <= 0:
        die("video.json has no budget_usd; set one (the owner confirms it) before any paid call")
    if so_far + estimate > budget and not allow_over:
        die(f"budget: spent ${so_far:.2f} + this ${estimate:.2f} > budget_usd ${budget:.2f}. "
            "Raise budget_usd with the owner's OK, or pass --allow-over.")
    log(f"spend: ${so_far:.2f} so far, this call ~${estimate:.2f}, budget ${budget:.2f}")


def ledger(d: Path, **row) -> None:
    """Append one row to spend.jsonl. Written on SUBMIT for async jobs so an
    orphaned task (it still bills) can be found and fetched later."""
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}
    with open(d / "spend.jsonl", "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def hash_of(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        if isinstance(p, (dict, list)):
            p = json.dumps(p, sort_keys=True, ensure_ascii=False)
        if isinstance(p, Path):
            p = file_hash(p)
        h.update(str(p).encode())
        h.update(b"\0")
    return h.hexdigest()[:12]


def file_hash(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- media

def run(cmd: list, quiet: bool = True, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if check and r.returncode != 0:
        tail = "\n".join((r.stderr or r.stdout).splitlines()[-25:])
        die(f"{Path(str(cmd[0])).name} failed ({r.returncode}):\n{tail}")
    if not quiet and r.stdout:
        print(r.stdout)
    return r


def probe(p: Path) -> dict:
    r = run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", p])
    return json.loads(r.stdout)


def duration(p: Path) -> float:
    return float(probe(p)["format"]["duration"])


def has_audio(p: Path) -> bool:
    return any(s["codec_type"] == "audio" for s in probe(p)["streams"])


def is_image(p: Path) -> bool:
    return p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
