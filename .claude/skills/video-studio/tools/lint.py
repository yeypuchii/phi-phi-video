# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Lint the narration in video.json before any voice is paid for.

    uv run lint.py <project> [--target-sec 60]

Catches the machine cadence references/brief-and-script.md bans: runs of short
punchy sentences, stat-stacking, "not X, it's Y", reflexive triads, stock
phrases, rhetorical-question openers, dashes and exclamation marks, digits the
voice has to guess at. Also checks the word budget against the length.
English gets the lexical checks; other scripts get the structural ones.
Exit 1 on any FAIL. A WARN is fixed or defended in one line to the owner.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import load_spec, project_dir  # noqa: E402

STOCK = [
    "here's the thing", "let's dive", "dive in", "delve", "buckle up", "game-changer", "game changer",
    "seamless", "tapestry", "testament to", "in today's", "fast-paced world", "at the end of the day", "imagine a world",
    "ever wondered", "the answer? ", "but here's", "spoiler", "plot twist", "the best part",
    "nothing short of", "a new era", "revolutionize",
    "in conclusion", "in short,", "to sum up", "whether you're", "look no further", "magic happens",
    "that's it.", "simple as that", "let that sink in", "think about it", "picture this",
]
AMBIGUOUS = ["journey", "landscape", "navigate", "elevate", "empower", "unlock", "the secret", "it turns out", "and that's"]
NOT_X = re.compile(r"\b(it'?s not (just )?|isn'?t (just |about )|not only\b|not just\b|more than just\b)", re.I)
TRIAD = re.compile(r"\b[\w'-]+(?: [\w'-]+){0,2}, [\w'-]+(?: [\w'-]+){0,2},? (?:and|or) [\w'-]+", re.I)
NUMBER = re.compile(r"\b\d[\d,.]*%?|\b(percent|million|billion|thousand|hundred|half|twice|thrice)\b", re.I)

out: list[tuple[str, str]] = []


def say(level: str, msg: str) -> None:
    out.append((level, msg))


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text.strip()) if s.strip()]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project")
    p.add_argument("--target-sec", type=float, help="intended length (default: video.json target_sec)")
    a = p.parse_args()
    spec = load_spec(project_dir(a.project))
    wpm = float(spec.get("wpm", 150))
    beats = spec.get("beats", [])
    all_text = " ".join(b.get("vo") or "" for b in beats)
    latin = sum(c.isascii() for c in all_text) > 0.8 * max(1, len(all_text))

    sents = [s for b in beats for s in sentences(b.get("vo") or "")]
    lens = [len(s.split()) for s in sents]
    if sents:
        short = sum(1 for n in lens if n < 7)
        if short / len(sents) > 0.25:
            say("WARN", f"{short}/{len(sents)} sentences under 7 words; a professor explains in full sentences")
        run = 0
        for s, n in zip(sents, lens, strict=True):
            run = run + 1 if n < 6 else 0
            if run == 2:
                say("FAIL", f"two short sentences in a row (punchy cadence): ...{s!r}")
        if max(lens) > 38:
            say("WARN", f"a {max(lens)}-word sentence; the voice will run out of breath")

    for b in beats:
        vo = b.get("vo") or ""
        bid = b["id"]
        if re.search(r"[—–]| -- | - ", vo):
            say("FAIL", f"{bid}: dash in narration (the style default, and TTS reads it badly); use a comma or a full stop")
        if "!" in vo:
            say("WARN", f"{bid}: exclamation mark")
        if re.search(r"\d", vo):
            say("WARN", f"{bid}: digits; write numbers the way they are said")
        if "(" in vo or "/" in vo:
            say("WARN", f"{bid}: parentheses or slash; the ear cannot hear them")
        nums = len(NUMBER.findall(vo))
        if nums > 1:
            say("WARN", f"{bid}: {nums} numbers in one beat; keep the one that changes understanding")
        if latin:
            low = vo.lower()
            for phrase in STOCK:
                if phrase in low:
                    say("FAIL", f"{bid}: stock phrase {phrase.strip()!r}")
            for phrase in AMBIGUOUS:
                if re.search(rf"\b{re.escape(phrase)}", low):
                    say("WARN", f"{bid}: {phrase!r} is a stock word unless it is literal here")
            if NOT_X.search(vo):
                say("WARN", f"{bid}: 'not X, it's Y' framing; state Y")
            for m in TRIAD.finditer(vo):
                say("WARN", f"{bid}: triad {m.group(0)!r}; two, or one vivid one, is usually truer")
        planned = sum(float(s.get("dur", 0)) for s in b.get("shots", []))
        need = len(vo.split()) / wpm * 60
        if planned and need > planned * 1.3:
            say("WARN", f"{bid}: narration needs ~{need:.1f}s but its shots plan {planned:.1f}s; shots will stretch")
    if beats and (beats[0].get("vo") or "").strip().endswith("?"):
        say("WARN", "opens on a question; open on an image and a statement")
    if sum(s.endswith("?") for s in sents) > 2:
        say("WARN", "more than two rhetorical questions")

    target = a.target_sec or spec.get("target_sec")
    if target:
        budget = (float(target) - float(spec.get("lead", 0.6)) - float(spec.get("tail", 1.5))) * wpm / 60 * 0.9
        words = len(all_text.split())
        if words > budget * 1.05:
            say("FAIL", f"{words} words for {target}s; budget ~{budget:.0f} at {wpm:.0f} wpm with room to breathe")
        elif words < budget * 0.6:
            say("WARN", f"{words} words for {target}s (budget ~{budget:.0f}); fine if the picture carries it")
        else:
            say("PASS", f"{words} words, budget ~{budget:.0f} for {target}s at {wpm:.0f} wpm")

    for level, msg in out:
        print(f"{level:<4} {msg}")
    if not any(l != "PASS" for l, _ in out):
        print("PASS narration reads clean")
    sys.exit(1 if any(l == "FAIL" for l, _ in out) else 0)


if __name__ == "__main__":
    main()
