# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Narration, music and sound effects, cached and logged against the budget.

    uv run audio.py vo <project> [--beat b01 ...] [--engine gemini|eleven] [--takes 2] [--allow-over]
    uv run audio.py music <project> [--seconds N] [--allow-over]
    uv run audio.py sfx <project> "<description>" --as <name> [--seconds 3]
    uv run audio.py voices [--engine gemini|eleven]
    uv run audio.py audition <project> "<one line>" --voices Sulafat,Charon,Gacrux   (voice casting)

vo     voices every beat (or the named ones) with video.json "voice", writes
       audio/vo/<beat>-<hash>.wav and sets beat.vo_file. Cached by text + voice +
       direction, so re-running only voices what changed. --takes N keeps N takes
       per beat (audio/vo/<beat>-<hash>-tK.wav) for the owner to pick; the first
       becomes vo_file.
       gemini: the TTS model in prices.json defaults.tts. `voice.direction` is the
         director's note (who is speaking, to whom, the mood, the pace), and a beat
         may add its own `direction`. Angle-bracket tags such as <short pause>,
         <breath>, <sigh> and <laugh> work inside the text.
       eleven: `voice.voice_id`, model eleven_v3 unless `voice.model`, where tags such as
         [warmly], [thoughtfully], [whispers] steer delivery.
music  one instrumental bed from video.json "music.prompt" (ElevenLabs music_v2),
       as long as the timeline plus two seconds (or --seconds), into audio/music-<hash>.mp3;
       sets music.file. Put the arc in the prompt: "builds gently, resolves at the end".
sfx    one effect from ElevenLabs sound generation into audio/sfx/<name>.mp3.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import wave
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    FFMPEG, PRICES, die, duration, guard, hash_of, ledger, load_spec, log, need_env, price, project_dir, run, save_spec,
)

GEMINI = "https://generativelanguage.googleapis.com/v1beta"
MUSIC_MODEL = "music_v2"  # verified 2026-09-30
PROMPT_V = 3  # bump when gemini_tts changes how it builds the prompt, so cached takes are redone
ELEVEN = "https://api.elevenlabs.io/v1"


# ---------------------------------------------------------------- gemini tts

def gemini_tts(text: str, voice: str, direction: str, model: str, out: Path) -> dict:
    """Gemini 3.8 TTS: the text is a verbatim transcript, so delivery goes in
    speech_metadata.style (a note placed in the text gets read aloud, verified
    2026-09-30), and point-in-time events are angle-bracket tags inside the text:
    <short pause>, <breath>, <sigh>, <laugh>, <cough>."""
    key = need_env("GEMINI_API_KEY")
    part: dict = {"text": text.strip()}
    if direction:
        part["speech_metadata"] = {"style": direction.strip()}
    body = {
        "contents": [{"role": "user", "parts": [part]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": voice}}},
    }
    r = httpx.post(f"{GEMINI}/models/{model}:generateContent", params={"key": key}, json=body, timeout=300)
    if r.status_code >= 400:
        die(f"Gemini TTS {r.status_code}: {r.text[:500]}")
    data = r.json()
    audio = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    if audio[:4] == b"RIFF":  # 3.8 returns a complete WAV
        out.write_bytes(audio)
    else:  # older models return headerless 24 kHz PCM
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(audio)
    return data.get("usageMetadata", {})


def gemini_cost(usage: dict, model: str) -> float:
    p = PRICES["items"].get(f"tts.{model}", {})
    return (usage.get("promptTokenCount", 0) / 1e6 * p.get("usd_in_per_m", 0)
            + usage.get("candidatesTokenCount", 0) / 1e6 * p.get("usd_out_per_m", 0))


# ---------------------------------------------------------------- elevenlabs

def eleven_post(path: str, body: dict, out: Path, params: dict | None = None) -> None:
    key = need_env("ELEVENLABS_API_KEY")
    with httpx.stream("POST", f"{ELEVEN}{path}", params=params, json=body, timeout=600,
                      headers={"xi-api-key": key, "accept": "audio/mpeg"}) as r:
        if r.status_code >= 400:
            r.read()
            die(f"ElevenLabs {path} {r.status_code}: {r.text[:500]}")
        with open(out, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)


def eleven_tts(text: str, v: dict, out: Path) -> None:
    body = {"text": text, "model_id": v.get("model", "eleven_v3"),
            "voice_settings": {"stability": v.get("stability", 0.5), "similarity_boost": v.get("similarity", 0.8)}}
    if v.get("language_code"):
        body["language_code"] = v["language_code"]
    eleven_post(f"/text-to-speech/{v['voice_id']}", body, out, {"output_format": "mp3_44100_192"})


def to_wav(src: Path, dst: Path) -> None:
    run([FFMPEG, "-y", "-v", "error", "-i", src, "-ar", 48000, "-ac", 1, dst])
    src.unlink()


# ---------------------------------------------------------------- commands

def cmd_vo(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    v = spec.get("voice") or die("video.json has no voice")
    engine = a.engine or v.get("engine", "gemini")
    model = v.get("model") or (PRICES["defaults"]["tts"] if engine == "gemini" else "eleven_v3")
    beats = [b for b in spec["beats"] if b.get("vo") and (not a.beat or b["id"] in a.beat)]
    (d / "audio" / "vo").mkdir(parents=True, exist_ok=True)
    todo = []
    for b in beats:
        direction = " ".join(x for x in [v.get("direction", ""), b.get("direction", "")] if x)
        h = hash_of(engine, model, v.get("voice") or v.get("voice_id"), direction, b["vo"], PROMPT_V)
        takes = [d / "audio" / "vo" / (f"{b['id']}-{h}.wav" if k == 0 else f"{b['id']}-{h}-t{k + 1}.wav") for k in range(a.takes)]
        missing = [t for t in takes if not t.exists()]
        if missing:
            todo.append((b, direction, takes, missing))
        else:
            b["vo_file"] = str(takes[0].relative_to(d))
    if engine == "gemini":
        est = sum(len(b["vo"]) / 4 * 30 * len(m) for b, _, _, m in todo) / 1e6 * PRICES["items"].get(f"tts.{model}", {}).get("usd_out_per_m", 0) * 1.3
    else:
        est = sum(len(b["vo"]) * len(m) for b, _, _, m in todo) * price("tts.eleven_v3")
    if todo:
        guard(d, spec, est, a.allow_over)
    for b, direction, takes, missing in todo:
        for t in missing:
            log(f"voicing {b['id']} -> {t.name}")
            if engine == "gemini":
                usage = gemini_tts(b["vo"], v["voice"], direction, model, t)
                ledger(d, provider="gemini", model=model, kind="vo", beat=b["id"], units=usage,
                       usd=round(gemini_cost(usage, model), 5), file=str(t.relative_to(d)), status="done")
            else:
                mp3 = t.with_suffix(".mp3")
                eleven_tts(b["vo"], v, mp3)
                to_wav(mp3, t)
                ledger(d, provider="elevenlabs", model=model, kind="vo", beat=b["id"], units={"chars": len(b["vo"])},
                       usd=round(len(b["vo"]) * price("tts.eleven_v3"), 5), file=str(t.relative_to(d)), status="done")
            log(f"  {duration(t):.2f}s")
        b["vo_file"] = str(takes[0].relative_to(d))
    save_spec(d, spec)
    log(f"narration: {len(beats)} beats voiced ({len(todo)} new)")


def cmd_music(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    m = spec.get("music") or die("video.json has no music block")
    prompt = m.get("prompt") or die("music.prompt is empty")
    secs = a.seconds
    if not secs:
        otio = d / "build" / "animatic.otio"
        if not otio.exists():
            die("render the animatic first (its length sets the music length), or pass --seconds")
        meta = json.loads(otio.read_text())["metadata"]["vs"]
        secs = meta["total_frames"] / meta["fps"] + 2
    secs = max(10.0, min(300.0, float(secs)))
    h = hash_of(MUSIC_MODEL, prompt, round(secs, 1), m.get("plan"))
    out = d / "audio" / f"music-{h}.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        est = secs / 60 * price("music.eleven")
        guard(d, spec, est, a.allow_over)
        body = {"model_id": MUSIC_MODEL}  # the endpoint still defaults to music_v1
        if m.get("plan"):
            body["composition_plan"] = m["plan"]
        else:  # force_instrumental applies to prompt mode only
            body.update(prompt=prompt, music_length_ms=int(secs * 1000), force_instrumental=m.get("instrumental", True))
        log(f"composing {secs:.1f}s of music")
        ledger(d, provider="elevenlabs", model=MUSIC_MODEL, kind="music", units={"seconds": secs}, usd=round(est, 4),
               file=str(out.relative_to(d)), status="submitted")
        eleven_post("/music", body, out, {"output_format": "mp3_44100_192"})
    m["file"] = str(out.relative_to(d))
    save_spec(d, spec)
    log(f"music: {out} ({duration(out):.1f}s)")


def cmd_sfx(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    out = d / "audio" / "sfx" / f"{a.name}.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        die(f"{out} exists")
    est = price("sfx.eleven")
    guard(d, spec, est, a.allow_over)
    body = {"text": a.description, "prompt_influence": 0.5}
    if a.seconds:
        body["duration_seconds"] = a.seconds
    eleven_post("/sound-generation", body, out)
    ledger(d, provider="elevenlabs", model="sfx", kind="sfx", units={"seconds": a.seconds}, usd=est,
           file=str(out.relative_to(d)), status="done")
    log(f"sfx: {out}")


def cmd_voices(a) -> None:
    if a.engine == "eleven":
        key = need_env("ELEVENLABS_API_KEY")
        r = httpx.get(f"{ELEVEN.replace('/v1', '/v2')}/voices", params={"page_size": 100}, headers={"xi-api-key": key}, timeout=60)
        if r.status_code >= 400:
            die(f"ElevenLabs voices {r.status_code}: {r.text[:300]}")
        for v in r.json().get("voices", []):
            labels = ", ".join(str(x) for x in (v.get("labels") or {}).values())
            print(f"{v['voice_id']}  {v.get('name', '')[:40]:<40}  {labels[:60]}")
        return
    print(Path(__file__).parent.parent.joinpath("references", "voice-and-music.md").read_text().split("<!-- voices -->")[1])


def cmd_audition(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    v = spec.get("voice") or {}
    model = v.get("model") or PRICES["defaults"]["tts"]
    out_dir = d / "audio" / "audition"
    out_dir.mkdir(parents=True, exist_ok=True)
    guard(d, spec, 0.01 * len(a.voices.split(",")), a.allow_over)
    for name in a.voices.split(","):
        out = out_dir / f"{name.strip()}-{hash_of(a.line, v.get('direction'), model, PROMPT_V)}.wav"
        if not out.exists():
            usage = gemini_tts(a.line, name.strip(), v.get("direction", ""), model, out)
            ledger(d, provider="gemini", model=model, kind="audition", units=usage, usd=round(gemini_cost(usage, model), 5),
                   file=str(out.relative_to(d)), status="done")
        print(out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("vo")
    s.add_argument("project")
    s.add_argument("--beat", nargs="*")
    s.add_argument("--engine", choices=["gemini", "eleven"])
    s.add_argument("--takes", type=int, default=1)
    s.add_argument("--allow-over", action="store_true")
    s = sub.add_parser("music")
    s.add_argument("project")
    s.add_argument("--seconds", type=float)
    s.add_argument("--allow-over", action="store_true")
    s = sub.add_parser("sfx")
    s.add_argument("project")
    s.add_argument("description")
    s.add_argument("--as", dest="name", required=True)
    s.add_argument("--seconds", type=float)
    s.add_argument("--allow-over", action="store_true")
    s = sub.add_parser("voices")
    s.add_argument("--engine", choices=["gemini", "eleven"], default="gemini")
    s = sub.add_parser("audition")
    s.add_argument("project")
    s.add_argument("line")
    s.add_argument("--voices", required=True)
    s.add_argument("--allow-over", action="store_true")
    a = p.parse_args()
    {"vo": cmd_vo, "music": cmd_music, "sfx": cmd_sfx, "voices": cmd_voices, "audition": cmd_audition}[a.cmd](a)


if __name__ == "__main__":
    main()
