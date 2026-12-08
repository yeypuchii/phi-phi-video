# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "pillow>=11"]
# ///
"""Check a rendered video before anyone sees it: picture, sound, words, timing.

    uv run critic.py <project> [--video final.mp4] [--no-asr] [--gemini] [--lang en]
    uv run critic.py <file.mp4> [--script narration.txt] [--no-asr] [--gemini]

Writes <project>/critic/ (or <file>.critic/ beside a bare file):
    report.md       PASS / WARN / FAIL per check, the transcript diff, Gemini's notes
    sheet-NN.jpg    three frames per shot (10%, 50%, 90%) labelled with shot and time.
                    READ EVERY SHEET: the eye catches what the detectors cannot
                    (morphing hands, a face that changes between shots, gibberish
                    text, a cut on the wrong word).
    transcript.json the ASR words with times (cached by the video's hash)

Checks:
    format     size and fps match video.json, H.264 yuv420p, audio present, duration
               matches the timeline (build/<mode>/cuts.json) within one frame
    loudness   EBU R128: integrated within 1 LU of the target, true peak <= -1.0 dBTP
    black      black frames longer than 0.25 s outside a planned fade
    freeze     frozen picture longer than 1.5 s in a generated or stock shot (a stalled model)
    silence    dead air longer than 1.5 s once narration has started
    cards      any placeholder card or still-for-clip fallback left in a final cut
    words      ElevenLabs Scribe transcript against the script: word error rate, every
               dropped, added or changed word, narration cut off at the end
    sync       each beat's first words land within 0.6 s of where the timeline put them
    gemini     (--gemini, paid, a few cents a minute, needs GEMINI_API_KEY) Gemini watches the file with its
               sound and answers the rubric in references/critic.md as JSON
Exit status 1 when anything FAILs.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import os
import re
import sys
import time
import unicodedata
from fractions import Fraction
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    FFMPEG, PRICES, canvas, die, duration, file_hash, ledger, load_env, load_spec, log, need_env, probe, project_dir, run,
)

results: list[tuple[str, str, str]] = []


def report(level: str, what: str, detail: str) -> None:
    results.append((level, what, detail))
    log(f"{level:<4} {what}: {detail}")


# ---------------------------------------------------------------- ffmpeg checks

def detect(video: Path, vf: str | None, af: str | None) -> str:
    cmd = [FFMPEG, "-hide_banner", "-nostats", "-i", video]
    if vf:
        cmd += ["-vf", vf]
    if af:
        cmd += ["-af", af]
    return run(cmd + ["-f", "null", "-"], check=False).stderr


def spans(text: str, start_key: str, end_key: str) -> list[tuple[float, float]]:
    starts = [float(x) for x in re.findall(rf"{start_key}:\s*(-?[\d.]+)", text)]
    ends = [float(x) for x in re.findall(rf"{end_key}:\s*(-?[\d.]+)", text)]
    return list(zip(starts, ends + [math.inf] * (len(starts) - len(ends)), strict=False))


def shot_at(cuts: list[dict], t: float) -> dict | None:
    for c in cuts:
        if c["start"] <= t < c["end"]:
            return c
    return None


def check_format(video: Path, spec: dict | None, cuts: list[dict]) -> float:
    info = probe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    fps = float(Fraction(v["r_frame_rate"]))
    size = (v["width"], v["height"])
    if spec:
        want = tuple(canvas(spec))
        report("PASS" if size == want else "FAIL", "format.size", f"{size[0]}x{size[1]} (video.json {want[0]}x{want[1]})")
        want_fps = float(spec.get("fps", 30))
        report("PASS" if abs(fps - want_fps) < 0.01 else "FAIL", "format.fps", f"{fps:g} (video.json {want_fps:g})")
    report("PASS" if v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p" else "WARN", "format.codec",
           f"{v['codec_name']} {v.get('pix_fmt')} (h264 yuv420p plays everywhere)")
    has_a = any(s["codec_type"] == "audio" for s in info["streams"])
    report("PASS" if has_a else "FAIL", "format.audio", "audio stream present" if has_a else "NO AUDIO STREAM")
    if cuts:
        planned = cuts[-1]["end"]
        report("PASS" if abs(dur - planned) <= 1 / fps + 0.05 else "WARN", "format.duration", f"{dur:.2f}s (timeline {planned:.2f}s)")
    else:
        report("PASS", "format.duration", f"{dur:.2f}s")
    return dur


def check_loudness(video: Path, target: float) -> None:
    txt = detect(video, None, "ebur128=peak=true")
    summ = txt[txt.rfind("Summary:"):]
    i = re.search(r"I:\s*(-?[\d.]+) LUFS", summ)
    tp = re.search(r"Peak:\s*(-?[\d.]+) dBFS", summ)
    lra = re.search(r"LRA:\s*(-?[\d.]+) LU", summ)
    if not i:
        report("FAIL", "loudness", "could not measure (silent?)")
        return
    iv = float(i[1])
    report("PASS" if abs(iv - target) <= 1 else "WARN", "loudness.integrated", f"{iv:.1f} LUFS (target {target})")
    if tp:
        t = float(tp[1])
        report("PASS" if t <= -1.0 else "FAIL", "loudness.true_peak", f"{t:.1f} dBTP (ceiling -1.0)")
    if lra:
        report("PASS" if float(lra[1]) <= 15 else "WARN", "loudness.range", f"{float(lra[1]):.1f} LU")


def check_picture(video: Path, cuts: list[dict], mode: str) -> None:
    txt = detect(video, "blackdetect=d=0.25:pix_th=0.08,freezedetect=n=-55dB:d=1.5", None)
    blacks = spans(txt, "black_start", "black_end")
    bad = [(a, b) for a, b in blacks if not (a < 0.6 or (cuts and b > cuts[-1]["end"] - 0.6))]
    report("PASS" if not bad else "WARN", "picture.black",
           "none" if not bad else "; ".join(f"{a:.2f}-{b:.2f}s ({(shot_at(cuts, a) or {}).get('shot', '?')})" for a, b in bad))
    freezes = spans(txt, "freeze_start", "freeze_end")
    flagged = []
    for a, b in freezes:
        c = shot_at(cuts, a + 0.05)
        if c is None or c["lane"] in ("gen", "stock"):
            flagged.append(f"{a:.2f}-{b:.2f}s ({c['shot'] if c else '?'}, {c['lane'] if c else '?'})")
    report("PASS" if not flagged else "WARN", "picture.freeze", "none in generated or stock shots" if not flagged else "; ".join(flagged))
    if mode == "final":
        ph = [c["shot"] for c in cuts if c.get("placeholder")]
        fb = [c["shot"] for c in cuts if "FALLBACK" in (c.get("note") or "")]
        report("FAIL" if ph else "PASS", "picture.cards", "placeholder cards in: " + ", ".join(ph) if ph else "no placeholder cards")
        if fb:
            report("WARN", "picture.fallback", "still used where a clip was planned: " + ", ".join(fb))


def check_silence(video: Path, first_vo: float, end: float) -> None:
    txt = detect(video, None, "silencedetect=noise=-45dB:d=1.5")
    gaps = [(a, b) for a, b in spans(txt, "silence_start", "silence_end") if a > first_vo and a < end - 2.0]
    report("PASS" if not gaps else "WARN", "sound.dead_air", "none" if not gaps else "; ".join(f"{a:.2f}-{min(b, end):.2f}s" for a, b in gaps))


# ---------------------------------------------------------------- contact sheets

def font(size: int):
    for f in ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def sheets(video: Path, cuts: list[dict], dur: float, out: Path) -> list[Path]:
    if not cuts:
        step = max(1.0, dur / 24)
        cuts = [{"shot": f"t{int(t)}", "start": t, "end": min(dur, t + step)} for t in [i * step for i in range(int(dur / step))]]
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    for c in cuts:
        row = []
        for frac in (0.1, 0.5, 0.9):
            t = min(c["start"] + (c["end"] - c["start"]) * frac, max(0.0, dur - 0.1))  # a short render must not crash the sheet
            f = frames_dir / f"{c['shot']}-{int(frac * 100):02d}.jpg"
            run([FFMPEG, "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", 1, "-vf", "scale=400:-2", "-q:v", 3, f])
            row.append((f, t))
        tiles.append((c, row))
    paths, per = [], 8
    for n in range(0, len(tiles), per):
        chunk = tiles[n:n + per]
        sample = Image.open(chunk[0][1][0][0])
        tw, th = sample.size
        sheet = Image.new("RGB", (3 * (tw + 8) + 200, len(chunk) * (th + 8) + 8), (16, 16, 20))
        dr, f = ImageDraw.Draw(sheet), font(16)
        for r, (c, row) in enumerate(chunk):
            y = 8 + r * (th + 8)
            dr.text((8, y + 4), f"{c['shot']}\n{c.get('lane', '')}\n{c['start']:.2f}-{c['end']:.2f}s", fill=(236, 200, 120), font=f)
            for k, (fp, t) in enumerate(row):
                sheet.paste(Image.open(fp), (200 + k * (tw + 8), y))
                dr.text((204 + k * (tw + 8), y + 4), f"{t:.2f}s", fill=(255, 255, 255), font=f)
        p = out / f"sheet-{n // per + 1:02d}.jpg"
        sheet.save(p, quality=85)
        paths.append(p)
    return paths


# ---------------------------------------------------------------- words

def norm_words(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"\[[^\]]*\]|<[^>]*>", " ", text)  # audio tags: [warmly], <short pause>
    return [w for w in re.split(r"[^\w\u0900-\u0DFF']+", text) if w]


def transcribe(video: Path, out: Path, lang: str | None, d: Path | None) -> dict:
    cache = out / "transcript.json"
    h = file_hash(video)
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get("video_hash") == h:
            return c
    audio = out / "asr.mp3"
    run([FFMPEG, "-y", "-v", "error", "-i", video, "-vn", "-ac", 1, "-ar", 16000, "-b:a", "64k", audio])
    key = need_env("ELEVENLABS_API_KEY")
    data = {"model_id": "scribe_v2", "timestamps_granularity": "word", "tag_audio_events": "false"}
    if lang:
        data["language_code"] = lang
    with open(audio, "rb") as f:
        r = httpx.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": key},
                       data=data, files={"file": ("asr.mp3", f, "audio/mpeg")}, timeout=300)
    if r.status_code >= 400:
        die(f"Scribe {r.status_code}: {r.text[:400]}")
    res = r.json()
    words = [{"w": w["text"], "a": w["start"], "b": w["end"]} for w in res.get("words", []) if w.get("type", "word") == "word"]
    c = {"video_hash": h, "text": res.get("text", ""), "language": res.get("language_code"), "words": words}
    if d:
        mins = duration(video) / 60
        ledger(d, provider="elevenlabs", model="scribe_v2", kind="critic", units={"minutes": round(mins, 2)},
               usd=round(mins * PRICES["items"]["stt.scribe_v2"]["usd"], 4), status="done")
    cache.write_text(json.dumps(c, ensure_ascii=False, indent=1))
    return c


def check_words(expected: str, tr: dict, dur: float) -> None:
    exp, got = norm_words(expected), norm_words(" ".join(w["w"] for w in tr["words"]))
    sm = difflib.SequenceMatcher(a=exp, b=got, autojunk=False)
    errs, diffs = 0, []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        errs += max(i2 - i1, j2 - j1)
        ctx = " ".join(exp[max(0, i1 - 3):i1])
        diffs.append(f"  - {op}: script \"{' '.join(exp[i1:i2])}\" / heard \"{' '.join(got[j1:j2])}\" (after \"...{ctx}\")")
    wer = errs / max(1, len(exp))
    level = "PASS" if wer <= 0.03 else "WARN" if wer <= 0.08 else "FAIL"
    report(level, "words.wer", f"{wer:.1%} over {len(exp)} script words ({errs} differences)")
    if diffs:
        results.append(("INFO", "words.diff", "\n" + "\n".join(diffs[:40])))
    if tr["words"]:
        last = tr["words"][-1]["b"]
        report("PASS" if last <= dur - 0.3 else "FAIL", "words.cutoff", f"last word ends {last:.2f}s of {dur:.2f}s")


def check_sync(spec: dict, cuts: list[dict], tr: dict) -> None:
    got = [(norm_words(w["w"]), w["a"]) for w in tr["words"]]
    flat = [(t, a) for ws, a in got for t in ws]
    tokens = [t for t, _ in flat]
    lead = float(spec.get("lead", 0.6))
    late = []
    for i, beat in enumerate(spec["beats"]):
        head = norm_words(beat.get("vo") or "")[:3]
        start = next((c["start"] for c in cuts if c.get("beat") == beat["id"]), None)
        if len(head) < 2 or start is None:
            continue
        want = start + (lead if i == 0 else 0)
        hit = next((flat[k][1] for k in range(len(tokens) - len(head) + 1) if tokens[k:k + len(head)] == head), None)
        if hit is None:
            late.append(f"{beat['id']}: opening words not heard")
        elif abs(hit - want) > 0.6:
            late.append(f"{beat['id']}: heard at {hit:.2f}s, placed at {want:.2f}s")
    report("PASS" if not late else "WARN", "words.sync", "every beat starts where placed" if not late else "; ".join(late))


# ---------------------------------------------------------------- gemini

RUBRIC = (Path(__file__).parent.parent / "references" / "critic.md")


def gemini_review(video: Path, d: Path | None, brief: str, model: str) -> None:
    key = need_env("GEMINI_API_KEY")
    base = "https://generativelanguage.googleapis.com"
    size = video.stat().st_size
    start = httpx.post(f"{base}/upload/v1beta/files", params={"key": key}, timeout=60, headers={
        "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Length": str(size), "X-Goog-Upload-Header-Content-Type": "video/mp4"},
        json={"file": {"display_name": video.name}})
    start.raise_for_status()
    up = httpx.post(start.headers["x-goog-upload-url"], timeout=600, content=video.read_bytes(),
                    headers={"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize"})
    up.raise_for_status()
    f = up.json()["file"]
    while f.get("state") == "PROCESSING":
        time.sleep(3)
        f = httpx.get(f"{base}/v1beta/{f['name']}", params={"key": key}, timeout=60).json()
    if f.get("state") != "ACTIVE":
        die(f"Gemini file state {f.get('state')}")
    rubric = RUBRIC.read_text().split("<!-- rubric -->")[1] if RUBRIC.exists() else ""
    prompt = (f"You are a strict film editor reviewing a finished video before release. The brief:\n{brief}\n\n"
              f"Answer this rubric:\n{rubric}\n\nReturn JSON: {{\"verdict\": \"ship|fix|reshoot\", \"findings\": "
              "[{\"t\": seconds, \"severity\": \"high|medium|low\", \"what\": str, \"fix\": str}], \"strengths\": [str]}. "
              "Cite a timestamp for every finding. Do not praise what is merely acceptable.")
    r = httpx.post(f"{base}/v1beta/models/{model}:generateContent", params={"key": key}, timeout=600, json={
        "contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": f["uri"]}}, {"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
    httpx.delete(f"{base}/v1beta/{f['name']}", params={"key": key}, timeout=60)
    if r.status_code >= 400:
        report("WARN", "gemini", f"{r.status_code}: {r.text[:300]}")
        return
    body = r.json()
    usage = body.get("usageMetadata", {})
    if d:
        p = PRICES["items"].get(f"critic.{model}", {})
        usd = usage.get("promptTokenCount", 0) / 1e6 * p.get("usd_in_per_m", 0) + (usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)) / 1e6 * p.get("usd_out_per_m", 0)
        ledger(d, provider="gemini", model=model, kind="critic", units=usage, usd=round(usd, 4), status="done")
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    try:
        g = json.loads(text)
    except json.JSONDecodeError:
        results.append(("INFO", "gemini.raw", text[:3000]))
        return
    level = {"ship": "PASS", "fix": "WARN", "reshoot": "FAIL"}.get(g.get("verdict"), "WARN")
    report(level, "gemini.verdict", g.get("verdict", "?"))
    lines = [f"  - {x.get('t', '?')}s [{x.get('severity')}] {x.get('what')} -> {x.get('fix')}" for x in g.get("findings", [])]
    results.append(("INFO", "gemini.findings", "\n" + "\n".join(lines) if lines else " none"))


# ---------------------------------------------------------------- main

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", help="a project (folder or slug) or an .mp4")
    p.add_argument("--video", help="inside a project, which file (default final.mp4, else animatic.mp4)")
    p.add_argument("--script", help="for a bare file: the narration text to check the words against")
    p.add_argument("--no-asr", action="store_true")
    p.add_argument("--gemini", action="store_true")
    p.add_argument("--gemini-model", default=PRICES["defaults"]["critic"])
    p.add_argument("--lang", help="ISO code for Scribe (default: auto-detect)")
    a = p.parse_args()

    spec, cuts, d, mode = None, [], None, "final"
    if a.target.endswith((".mp4", ".mov", ".webm")):
        video = Path(a.target).resolve()
        out = video.with_suffix(".critic")
        expected = Path(a.script).read_text() if a.script else ""
    else:
        d = project_dir(a.target)
        spec = load_spec(d)
        video = d / (a.video or ("final.mp4" if (d / "final.mp4").exists() else "animatic.mp4"))
        mode = "animatic" if "animatic" in video.name else "final"
        cf = d / "build" / mode / "cuts.json"
        cuts = json.loads(cf.read_text()) if cf.exists() else []
        out = d / "critic" / video.stem
        expected = " ".join(b.get("vo") or "" for b in spec["beats"])
    if not video.exists():
        die(f"{video} not found")
    out.mkdir(parents=True, exist_ok=True)

    dur = check_format(video, spec, cuts)
    check_loudness(video, float((spec or {}).get("loudness", -14)))
    check_picture(video, cuts, mode)
    check_silence(video, float((spec or {}).get("lead", 0.6)) + 0.5, dur)
    sheet_paths = sheets(video, cuts, dur, out)
    load_env()
    if not a.no_asr and not os.environ.get("ELEVENLABS_API_KEY"):
        report("WARN", "words", "skipped: ELEVENLABS_API_KEY is not set (the transcript needs it); pass --no-asr to silence this")
        a.no_asr = True
    if not a.no_asr and (expected.strip() or not spec):
        tr = transcribe(video, out, a.lang, d)
        if expected.strip():
            check_words(expected, tr, dur)
            if spec and cuts:
                check_sync(spec, cuts, tr)
        else:
            results.append(("INFO", "words.heard", tr["text"][:2000]))
    if a.gemini:
        brief = (d / "brief.md").read_text() if d and (d / "brief.md").exists() else "(no brief given)"
        gemini_review(video, d, brief, a.gemini_model)

    fails = [r for r in results if r[0] == "FAIL"]
    warns = [r for r in results if r[0] == "WARN"]
    lines = [f"# Critic: {video.name}\n", f"{len(fails)} FAIL, {len(warns)} WARN\n", "| | check | detail |", "|---|---|---|"]
    lines += [f"| {lv} | {w} | {det.replace('|', '/')} |" for lv, w, det in results if "\n" not in det]
    for _, w, det in results:
        if "\n" in det:
            lines += [f"\n## {w}\n", det]
    lines += ["\n## Contact sheets (read every one)\n"] + [f"- {s}" for s in sheet_paths]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"\n{out / 'report.md'}")
    for s in sheet_paths:
        print(s)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
