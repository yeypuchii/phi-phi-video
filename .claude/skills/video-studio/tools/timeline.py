# /// script
# requires-python = ">=3.11"
# dependencies = ["opentimelineio>=0.18", "pillow>=11"]
# ///
"""video.json -> OpenTimelineIO timeline -> MP4, for the animatic and the final cut.

    uv run timeline.py status <project>                  what exists, what is missing, what it will cost
    uv run timeline.py board <project>                   storyboard.jpg + storyboard.md (every shot, its VO line)
    uv run timeline.py build <project> --animatic|--final [--scratch-vo]
    uv run timeline.py render <project> --animatic|--final [--scratch-vo] [--draft]

build   writes build/<mode>.otio. Narration drives time: a beat lasts
        max(sum of its shots' planned durations, its VO + gap), and its shots
        stretch in proportion. The first beat's VO starts after `lead`; the last
        shot holds for `tail`. Tracks: V1 shots (with dissolves as OTIO
        transitions), V2 overlays with alpha, A1 narration, A2 music (ducked
        under A1), A3 native clip sound (Veo audio, stock ambience).
        --animatic uses keyframe stills (Ken Burns) and cards for anything not
        made yet; --final uses generated clips and falls back to the still, loudly.
        --scratch-vo voices beats that have no vo_file with the free system voice
        (macOS `say`, or `espeak-ng` elsewhere), so an animatic can be timed before
        any paid narration.
render  builds, then renders the .otio: every V1 clip normalised to the canvas,
        joined with xfade, overlays composited, audio mixed, loudness normalised
        in two passes to `loudness` (default -14 LUFS, true peak -1.5 dB).
        Writes <project>/animatic.mp4 or final.mp4 and build/<mode>/cuts.json
        (every shot's start and end, which critic.py reads).
        --draft renders at half size with fast settings.

The OTIO file opens in DaVinci Resolve (File > Import > Timeline) for hand
finishing, and `otioconvert -i build/final.otio -o final.fcpxml` hands it to
Final Cut. video.json stays the source of truth: `build` rewrites the .otio.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import textwrap
from pathlib import Path

import opentimelineio as otio
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    FFMPEG, PRICES, all_shots, canvas, die, duration, hash_of, has_audio, is_image, load_spec, log, project_dir, run,
)

XFADE_ALIASES = {"dissolve": "fade", "fadeblack": "fadeblack", "fadewhite": "fadewhite"}
FONT_CANDIDATES = ["/System/Library/Fonts/Supplemental/Georgia.ttf", "/System/Library/Fonts/Helvetica.ttc",
                   "/Library/Fonts/Arial Unicode.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/georgia.ttf"]


def font(size: int) -> ImageFont.ImageFont:
    for f in FONT_CANDIDATES:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def rt(frames: int, fps: int) -> otio.opentime.RationalTime:
    return otio.opentime.RationalTime(frames, fps)


def tr(start: int, dur: int, fps: int) -> otio.opentime.TimeRange:
    return otio.opentime.TimeRange(rt(start, fps), rt(dur, fps))


def parse_transition(s: str | None) -> tuple[str, float] | None:
    if not s or s == "cut":
        return None
    name, _, d = s.partition(":")
    return XFADE_ALIASES.get(name, name), float(d or 0.5)


# ---------------------------------------------------------------- media resolution

def shot_media(d: Path, shot: dict, mode: str) -> tuple[Path | None, str]:
    """(file, note) for a shot in a mode; file None means a placeholder card."""
    lane = shot.get("lane", "gen")
    key = shot.get("key", {}).get("file")
    clip = shot.get("motion", {}).get("file")
    own = shot.get("file")
    exists = lambda p: p and (d / p).exists()  # noqa: E731
    if lane in ("motion", "stock"):
        return (d / own, "") if exists(own) else (None, f"{lane} file not made yet")
    if mode == "final" and lane == "gen":
        if exists(clip):
            return d / clip, ""
        if exists(key):
            return d / key, "FALLBACK: no generated clip, using the still"
        return None, "MISSING: no clip and no keyframe"
    if exists(key):
        return d / key, ""
    return None, "keyframe not made yet"


def placeholder(d: Path, spec: dict, beat: dict, shot: dict, note: str) -> Path:
    w, h = canvas(spec)
    lines = [f"{shot['id']}  ·  {shot.get('lane', 'gen')}  ·  {shot.get('dur', '?')}s", note, "",
             "PICTURE: " + (shot.get("key", {}).get("prompt") or shot.get("note") or shot.get("file") or ""), "",
             "VO: " + (beat.get("vo") or "(no narration)")]
    out = d / "build" / "cards" / f"{shot['id']}-{hash_of(lines, w, h)}.png"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (w, h), (28, 30, 38))
    dr = ImageDraw.Draw(img)
    size = max(18, w // 48)
    f, wrap = font(size), max(20, int(w / (size * 0.55)))
    y = h // 8
    for i, line in enumerate(lines):
        for part in textwrap.wrap(line, wrap) or [""]:
            dr.text((w // 12, y), part, fill=(236, 200, 120) if i == 0 else (225, 225, 230), font=f)
            y += int(size * 1.35)
    img.save(out)
    return out


# ---------------------------------------------------------------- narration timing

def scratch_vo(d: Path, beat: dict) -> Path:
    text = beat["vo"]
    out = d / "build" / "scratch" / f"{beat['id']}-{hash_of(text)}.wav"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        if shutil.which("say"):  # macOS
            aiff = out.with_suffix(".aiff")
            run(["say", "-r", "160", "-o", aiff, text])
            run([FFMPEG, "-y", "-v", "error", "-i", aiff, out])
            aiff.unlink()
        elif shutil.which("espeak-ng") or shutil.which("espeak"):
            run([shutil.which("espeak-ng") or shutil.which("espeak"), "-s", "160", "-w", out, text])
        else:
            die("--scratch-vo needs a free system voice: macOS `say`, or `espeak-ng` (apt install espeak-ng)")
    return out


def vo_for(d: Path, beat: dict, scratch: bool) -> Path | None:
    if beat.get("vo_file") and (d / beat["vo_file"]).exists():
        return d / beat["vo_file"]
    if beat.get("vo") and scratch:
        return scratch_vo(d, beat)
    return None


def plan(d: Path, spec: dict, mode: str, scratch: bool) -> list[dict]:
    """Frame-exact placement of every beat and shot."""
    fps = int(spec.get("fps", 30))
    lead, tail, wpm = float(spec.get("lead", 0.6)), float(spec.get("tail", 1.5)), float(spec.get("wpm", 150))
    t, beats = 0, []
    for bi, beat in enumerate(spec["beats"]):
        shots = beat["shots"]
        planned = sum(float(s["dur"]) for s in shots)
        vo = vo_for(d, beat, scratch)
        if vo:
            vo_dur = duration(vo)
        elif beat.get("vo"):
            vo_dur = len(beat["vo"].split()) / wpm * 60  # estimate until narration exists
        else:
            vo_dur = 0.0
        vo_at = lead if bi == 0 else 0.0
        need = vo_at + vo_dur + (float(beat.get("gap", 0.35)) if vo_dur else 0)
        beat_f = round(max(planned, need) * fps)
        if bi == len(spec["beats"]) - 1:
            beat_f += round(tail * fps)
        placed, used = [], 0
        for si, s in enumerate(shots):
            f = beat_f - used if si == len(shots) - 1 else round(float(s["dur"]) / planned * beat_f)
            media, note = shot_media(d, s, mode)
            placed.append({"shot": s, "start": t + used, "frames": f, "media": media, "note": note})
            used += f
        beats.append({"beat": beat, "start": t, "frames": beat_f, "vo": vo, "vo_at": round(vo_at * fps),
                      "vo_estimated": vo is None and bool(beat.get("vo")), "shots": placed})
        t += beat_f
    return beats


# ---------------------------------------------------------------- OTIO

def build(d: Path, spec: dict, mode: str, scratch: bool) -> Path:
    fps = int(spec.get("fps", 30))
    beats = plan(d, spec, mode, scratch)
    total = sum(b["frames"] for b in beats)
    tl = otio.schema.Timeline(name=f"{spec.get('slug', d.name)} ({mode})")
    tl.global_start_time = rt(0, fps)
    tl.metadata["vs"] = {"mode": mode, "fps": fps, "size": canvas(spec), "total_frames": total,
                         "loudness": spec.get("loudness", -14)}
    v1 = otio.schema.Track(name="V1 shots", kind=otio.schema.TrackKind.Video)
    for b in beats:
        for p in b["shots"]:
            s = p["shot"]
            media = p["media"] or placeholder(d, spec, b["beat"], s, p["note"])
            still = is_image(media)
            src_in = 0 if still else round(float(s.get("in", 0)) * fps)
            ref = otio.schema.ExternalReference(target_url=str(media))
            clip = otio.schema.Clip(name=s["id"], media_reference=ref, source_range=tr(src_in, p["frames"], fps))
            clip.metadata["vs"] = {"beat": b["beat"]["id"], "lane": s.get("lane", "gen"), "still": still,
                                   "move": s.get("move", "in" if still else "none"), "note": p["note"],
                                   "placeholder": p["media"] is None}
            trans = parse_transition(s.get("transition"))
            if trans and len(v1):
                half = rt(round(trans[1] * fps / 2), fps)
                v1.append(otio.schema.Transition(name=trans[0], transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                                                 in_offset=half, out_offset=half, metadata={"vs": {"xfade": trans[0]}}))
            v1.append(clip)
    tl.tracks.append(v1)

    def placed_track(name: str, kind, items: list[tuple[int, otio.schema.Clip]]) -> otio.schema.Track:
        track, cursor = otio.schema.Track(name=name, kind=kind), 0
        for start, clip in sorted(items, key=lambda x: x[0]):
            if start > cursor:
                track.append(otio.schema.Gap(source_range=tr(0, start - cursor, fps)))
            track.append(clip)
            cursor = start + clip.source_range.duration.to_frames()
        return track

    overlays = []
    for i, o in enumerate(spec.get("overlays", [])):
        f = d / o["file"]
        if not f.exists():
            log(f"overlay {o['file']} not made yet; skipped")
            continue
        clip = otio.schema.Clip(name=f"overlay{i}", media_reference=otio.schema.ExternalReference(target_url=str(f)),
                                source_range=tr(0, round(float(o["dur"]) * fps), fps))
        overlays.append((round(float(o["at"]) * fps), clip))
    tl.tracks.append(placed_track("V2 overlays", otio.schema.TrackKind.Video, overlays))

    vo_items = []
    for b in beats:
        if b["vo"]:
            n = round(duration(b["vo"]) * fps)
            clip = otio.schema.Clip(name=f"vo {b['beat']['id']}", media_reference=otio.schema.ExternalReference(target_url=str(b["vo"])),
                                    source_range=tr(0, n, fps))
            vo_items.append((b["start"] + b["vo_at"], clip))
    tl.tracks.append(placed_track("A1 narration", otio.schema.TrackKind.Audio, vo_items))

    music_items = []
    m = spec.get("music") or {}
    if m.get("file") and (d / m["file"]).exists():
        clip = otio.schema.Clip(name="music", media_reference=otio.schema.ExternalReference(target_url=str(d / m["file"])),
                                source_range=tr(round(float(m.get("in", 0)) * fps), total, fps))
        clip.metadata["vs"] = {"gain_db": m.get("gain_db", -16), "duck": m.get("duck", True),
                               "fade_in": m.get("fade_in", 0.5), "fade_out": m.get("fade_out", 3)}
        music_items.append((0, clip))
    tl.tracks.append(placed_track("A2 music", otio.schema.TrackKind.Audio, music_items))

    native = []
    for b in beats:
        for p in b["shots"]:
            s, media = p["shot"], p["media"]
            if s.get("audio_db") is None or not media or is_image(media) or not has_audio(media):
                continue
            clip = otio.schema.Clip(name=f"native {s['id']}", media_reference=otio.schema.ExternalReference(target_url=str(media)),
                                    source_range=tr(round(float(s.get("in", 0)) * fps), p["frames"], fps))
            clip.metadata["vs"] = {"gain_db": float(s["audio_db"])}
            native.append((p["start"], clip))
    tl.tracks.append(placed_track("A3 native", otio.schema.TrackKind.Audio, native))

    out = d / "build" / f"{mode}.otio"
    out.parent.mkdir(parents=True, exist_ok=True)
    otio.adapters.write_to_file(tl, str(out))
    for b in beats:
        if b["vo_estimated"]:
            log(f"{b['beat']['id']}: no narration file, timed from a word-count estimate")
        for p in b["shots"]:
            if p["note"]:
                log(f"{p['shot']['id']}: {p['note']}")
    log(f"wrote {out} ({total / fps:.2f}s)")
    return out


# ---------------------------------------------------------------- render

def encode_args(draft: bool, final: bool) -> list[str]:
    if draft:
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"]
    return ["-c:v", "libx264", "-preset", "slow" if final else "medium", "-crf", "12" if final else "20"]


def normalise(d: Path, clip: otio.schema.Clip, frames: int, fps: int, w: int, h: int, enc: list[str]) -> Path:
    meta = clip.metadata.get("vs", {})
    src = Path(clip.media_reference.target_url)
    src_in = clip.source_range.start_time.to_seconds()
    key = hash_of(src if src.exists() else str(src), src_in, frames, fps, w, h, meta.get("move"), enc)
    out = d / "build" / "shots" / f"{clip.name}-{key}.mp4"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if meta.get("still"):
        W, H, n, move = w * 2, h * 2, frames, meta.get("move", "in")
        z, x, y = {
            "in": (f"1+0.08*on/{n}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
            "out": (f"1.08-0.08*on/{n}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
            "left": ("1.12", f"(iw-iw/zoom)*(1-on/{n})", "ih/2-(ih/zoom/2)"),
            "right": ("1.12", f"(iw-iw/zoom)*on/{n}", "ih/2-(ih/zoom/2)"),
            "up": ("1.12", "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*(1-on/{n})"),
            "down": ("1.12", "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*on/{n}"),
            "none": ("1", "0", "0"),
        }.get(move, ("1", "0", "0"))
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={w}x{h}:fps={fps},setsar=1,format=yuv420p")
        cmd = [FFMPEG, "-y", "-loop", "1", "-framerate", fps, "-i", src, "-vf", vf]
    else:
        vf = f"fps={fps},{fit},format=yuv420p,tpad=stop_mode=clone:stop_duration={frames / fps + 1:.3f}"
        cmd = [FFMPEG, "-y", "-ss", f"{src_in:.3f}", "-i", src, "-vf", vf]
    run(cmd + ["-frames:v", frames, "-an", *enc, "-pix_fmt", "yuv420p", out])
    return out


def render_video(d: Path, tl: otio.schema.Timeline, draft: bool, final: bool) -> tuple[Path, list[dict]]:
    meta = tl.metadata["vs"]
    fps, (w, h) = meta["fps"], meta["size"]
    if draft:
        w, h = (w // 4) * 2, (h // 4) * 2
    enc = encode_args(draft, final)
    v1 = tl.tracks[0]
    items = list(v1)
    clips, cuts = [], []
    for i, it in enumerate(items):
        if not isinstance(it, otio.schema.Clip):
            continue
        rng = v1.range_of_child_at_index(i)
        pre = items[i - 1] if i > 0 and isinstance(items[i - 1], otio.schema.Transition) else None
        post = items[i + 1] if i + 1 < len(items) and isinstance(items[i + 1], otio.schema.Transition) else None
        head = pre.out_offset.to_frames() if pre else 0
        tailf = post.in_offset.to_frames() if post else 0
        frames = it.source_range.duration.to_frames() + head + tailf
        clips.append({"clip": it, "frames": frames, "xin": pre})
        s = rng.start_time.to_frames()
        cuts.append({"shot": it.name, "beat": it.metadata["vs"]["beat"], "lane": it.metadata["vs"]["lane"],
                     "start": s / fps, "end": (s + it.source_range.duration.to_frames()) / fps,
                     "placeholder": it.metadata["vs"]["placeholder"], "note": it.metadata["vs"]["note"]})
    files = []
    for c in clips:
        files.append(normalise(d, c["clip"], c["frames"], fps, w, h, enc))
        log(f"  shot {c['clip'].name} ready")
    inputs, graph = [], []
    for i, f in enumerate(files):
        inputs += ["-i", f]
        graph.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS[s{i}]")
    acc, acc_len = "s0", clips[0]["frames"]
    for i in range(1, len(files)):
        x = clips[i]["xin"]
        if x:
            dur = x.in_offset.to_frames() + x.out_offset.to_frames()
            name = x.metadata.get("vs", {}).get("xfade", "fade")
            graph.append(f"[{acc}][s{i}]xfade=transition={name}:duration={dur / fps:.4f}:offset={(acc_len - dur) / fps:.4f}[j{i}]")
            acc_len += clips[i]["frames"] - dur
        else:
            graph.append(f"[{acc}][s{i}]concat=n=2:v=1:a=0[j{i}]")
            acc_len += clips[i]["frames"]
        acc = f"j{i}"
    k = len(files)
    v2 = tl.tracks[1]
    for j, it in enumerate(v2):
        rng = v2.range_of_child_at_index(j)
        if not isinstance(it, otio.schema.Clip):
            continue
        at, dur = rng.start_time.to_seconds(), rng.duration.to_seconds()
        src = Path(it.media_reference.target_url)
        if src.suffix.lower() == ".webm":
            inputs += ["-c:v", "libvpx-vp9"]
        inputs += ["-i", src]
        graph.append(f"[{k}:v]scale={w}:{h},setpts=PTS-STARTPTS+{at:.4f}/TB[o{k}]")
        graph.append(f"[{acc}][o{k}]overlay=0:0:eof_action=pass:enable='between(t,{at:.4f},{at + dur:.4f})'[ov{k}]")
        acc, k = f"ov{k}", k + 1
    graph.append(f"[{acc}]format=yuv420p[vout]")
    out = d / "build" / ("draft" if draft else "full") / "video.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    run([FFMPEG, "-y", *inputs, "-filter_complex", ";".join(graph), "-map", "[vout]", "-r", fps,
         "-frames:v", meta["total_frames"], *enc, "-pix_fmt", "yuv420p", "-an", out])
    return out, cuts


def render_audio(d: Path, tl: otio.schema.Timeline, draft: bool) -> Path | None:
    total = tl.metadata["vs"]["total_frames"] / tl.metadata["vs"]["fps"]
    inputs, graph, vo_labels, other = [], [], [], []
    n = 0

    def add(track, label_list, gain_key=None):
        nonlocal n
        for j, it in enumerate(track):
            if not isinstance(it, otio.schema.Clip):
                continue
            rng = track.range_of_child_at_index(j)
            src = Path(it.media_reference.target_url)
            inputs.extend(["-i", str(src)])
            at_ms = round(rng.start_time.to_seconds() * 1000)
            s_in, dur = it.source_range.start_time.to_seconds(), it.source_range.duration.to_seconds()
            vs = it.metadata.get("vs", {})
            chain = f"[{n}:a]atrim=start={s_in:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo"
            if gain_key and gain_key in vs:
                chain += f",volume={vs[gain_key]}dB"
            if vs.get("fade_in"):
                chain += f",afade=t=in:d={vs['fade_in']}"
            if vs.get("fade_out"):
                chain += f",afade=t=out:st={max(0, dur - vs['fade_out']):.3f}:d={vs['fade_out']}"
            chain += f",adelay={at_ms}|{at_ms}[a{n}]"
            graph.append(chain)
            label_list.append((f"a{n}", vs))
            n += 1

    add(tl.tracks[2], vo_labels)
    music = []
    add(tl.tracks[3], music, "gain_db")
    add(tl.tracks[4], other, "gain_db")
    if not (vo_labels or music or other):
        return None
    final = []
    if vo_labels:
        graph.append("".join(f"[{l}]" for l, _ in vo_labels) + f"amix=inputs={len(vo_labels)}:normalize=0:duration=longest,apad=whole_dur={total:.3f}[vobus]")
        if music and music[0][1].get("duck", True):
            graph.append("[vobus]asplit=2[vo][vokey]")
            graph.append(f"[{music[0][0]}]apad=whole_dur={total:.3f}[mpad]")
            graph.append("[mpad][vokey]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=450:makeup=1[musd]")
            final += ["[vo]", "[musd]"]
            music = music[1:]
        else:
            final.append("[vobus]")
    final += [f"[{l}]" for l, _ in music + other]
    graph.append("".join(final) + f"amix=inputs={len(final)}:normalize=0:duration=longest,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[mix]")
    mix = d / "build" / ("draft" if draft else "full") / "mix.wav"
    run([FFMPEG, "-y", *inputs, "-filter_complex", ";".join(graph), "-map", "[mix]", "-c:a", "pcm_s24le", mix])
    return mix


def loudnorm(mix: Path, target: float) -> list[str]:
    r = run([FFMPEG, "-hide_banner", "-i", mix, "-af", f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    txt = r.stderr
    m = json.loads(txt[txt.rindex("{"): txt.rindex("}") + 1])
    return ["-af", (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                    f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
                    "aresample=48000")]


def render(d: Path, spec: dict, mode: str, scratch: bool, draft: bool) -> Path:
    tl = otio.adapters.read_from_file(str(build(d, spec, mode, scratch)))
    log("rendering picture")
    video, cuts = render_video(d, tl, draft, mode == "final")
    log("mixing sound")
    mix = render_audio(d, tl, draft)
    out = d / (f"{mode}-draft.mp4" if draft else f"{mode}.mp4")
    cmd = [FFMPEG, "-y", "-i", video]
    if mix:
        cmd += ["-i", mix, *loudnorm(mix, float(tl.metadata["vs"]["loudness"])), "-c:a", "aac", "-b:a", "192k", "-map", "0:v", "-map", "1:a"]
    run(cmd + ["-c:v", "copy", "-movflags", "+faststart", "-shortest", out])
    (d / "build" / mode).mkdir(parents=True, exist_ok=True)
    (d / "build" / mode / "cuts.json").write_text(json.dumps(cuts, indent=2))
    ph = [c["shot"] for c in cuts if c["placeholder"]]
    log(f"wrote {out} ({duration(out):.2f}s)" + (f"; placeholder cards for {', '.join(ph)}" if ph else ""))
    return out


# ---------------------------------------------------------------- status / board

def cost_row(spec: dict, shot: dict) -> float:
    """What gen.py would charge for this shot's missing keyframe and clip, from the same model table."""
    models = PRICES["models"]
    est = 0.0
    lane = shot.get("lane", "gen")
    k, mo = shot.get("key", {}), shot.get("motion", {})
    if lane in ("gen", "still") and not k.get("file") and k.get("prompt"):
        est += models[k.get("model") or spec.get("image_model", "still")]["usd"]
    if lane == "gen" and not mo.get("file"):
        m = models[mo.get("model") or spec.get("video_model", "motion")]
        opts = sorted(m.get("durations", [5]))
        secs = next((x for x in opts if x >= float(shot.get("dur", 5)) - 0.05), opts[-1])
        est += (m.get("usd_audio", m["usd"]) if mo.get("audio") else m["usd"]) * secs
    return est


def cmd_status(d: Path, spec: dict) -> None:
    from common import spent
    rows, remaining = [], 0.0
    for _, s in all_shots(spec):
        lane = s.get("lane", "gen")
        key = s.get("key", {}).get("file")
        clip = s.get("motion", {}).get("file") if lane == "gen" else s.get("file")
        have = lambda p: "yes" if p and (d / p).exists() else "-"  # noqa: E731
        c = cost_row(spec, s)
        remaining += c
        rows.append(f"{s['id']:<10} {lane:<7} {s.get('dur', '?'):>4}s  key:{have(key):<4} clip:{have(clip):<4} ~${c:.2f}")
    vo = sum(1 for b in spec["beats"] if b.get("vo_file") and (d / b["vo_file"]).exists())
    print("\n".join(rows))
    print(f"\nnarration: {vo}/{sum(1 for b in spec['beats'] if b.get('vo'))} beats voiced; "
          f"music: {'yes' if (spec.get('music') or {}).get('file') and (d / spec['music']['file']).exists() else '-'}")
    print(f"spent ${spent(d):.2f} of ${float(spec.get('budget_usd', 0)):.2f}; images+video still to make ~${remaining:.2f}")


def cmd_board(d: Path, spec: dict) -> None:
    w, h = canvas(spec)
    tw = 480
    th = round(tw * h / w)
    cells, md = [], [f"# Storyboard: {spec.get('title', d.name)}\n", f"{spec.get('aspect', '16:9')} · {spec.get('fps', 30)} fps\n"]
    for beat in spec["beats"]:
        md.append(f"\n## {beat['id']}\n\n> {beat.get('vo') or '(no narration)'}\n")
        for s in beat["shots"]:
            media, note = shot_media(d, s, "animatic")
            if media and not is_image(media):
                grab = d / "build" / "board" / f"{s['id']}.png"
                grab.parent.mkdir(parents=True, exist_ok=True)
                run([FFMPEG, "-y", "-ss", f"{min(1.0, duration(media) / 2):.2f}", "-i", media, "-frames:v", 1, grab])
                media = grab
            img = Image.open(media or placeholder(d, spec, beat, s, note)).convert("RGB")
            img = img.resize((tw, th)) if img.size[0] / img.size[1] == tw / th else _cover(img, tw, th)
            cells.append((img, f"{s['id']}  {s.get('lane', 'gen')}  {s.get('dur')}s"))
            md.append(f"- **{s['id']}** ({s.get('lane', 'gen')}, {s.get('dur')}s{', ' + s['transition'] if s.get('transition') else ''}): "
                      f"{s.get('key', {}).get('prompt') or s.get('note') or s.get('file') or ''}"
                      + (f"\n  - motion: {s['motion'].get('prompt')}" if s.get("motion", {}).get("prompt") else ""))
    cols = 4 if w >= h else 6
    rows = math.ceil(len(cells) / cols)
    sheet = Image.new("RGB", (cols * (tw + 12) + 12, rows * (th + 44) + 12), (18, 18, 22))
    dr, f = ImageDraw.Draw(sheet), font(18)
    for i, (img, label) in enumerate(cells):
        x, y = 12 + (i % cols) * (tw + 12), 12 + (i // cols) * (th + 44)
        sheet.paste(img, (x, y))
        dr.text((x, y + th + 8), label, fill=(230, 230, 235), font=f)
    sheet.save(d / "storyboard.jpg", quality=88)
    (d / "storyboard.md").write_text("\n".join(md) + "\n")
    print(f"wrote {d / 'storyboard.jpg'} and {d / 'storyboard.md'}")


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    s = max(w / img.width, h / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)))
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["status", "board", "build", "render"])
    p.add_argument("project")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--animatic", action="store_true")
    g.add_argument("--final", action="store_true")
    p.add_argument("--scratch-vo", action="store_true")
    p.add_argument("--draft", action="store_true")
    a = p.parse_args()
    d = project_dir(a.project)
    spec = load_spec(d)
    if not shutil.which("ffmpeg"):
        die("ffmpeg missing")
    if a.cmd == "status":
        return cmd_status(d, spec)
    if a.cmd == "board":
        return cmd_board(d, spec)
    if not (a.animatic or a.final):
        die("say --animatic or --final")
    mode = "final" if a.final else "animatic"
    if a.cmd == "build":
        build(d, spec, mode, a.scratch_vo)
    else:
        render(d, spec, mode, a.scratch_vo, a.draft)


if __name__ == "__main__":
    main()
