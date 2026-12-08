# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Reference images, keyframes and video clips through Runware, one key for every model.

    uv run gen.py ref <project> <name> [--from photo.jpg] [--model sheet] [--n 2]
    uv run gen.py key <project> [shot ...] [--model still] [--n 1] [--redo] [--dry-run]
    uv run gen.py vid <project> [shot ...] [--model motion|veo|...] [--seconds N] [--redo] [--dry-run]
    uv run gen.py recover <project>          fetch any submitted video task the ledger never saw finish
    uv run gen.py models                     the aliases, their Runware ids, prices, sizes and durations

ref   makes refs/<name>.png from refs.<name>.desc + style (a clean character or place
      sheet on a plain ground), or imports a real photo with --from. Every keyframe that
      lists the name in key.refs is conditioned on it: this is what keeps a face the
      same across a film.
key   one keyframe per gen/still shot without key.file (or the named shots), prompt =
      key.prompt + the descriptions of its refs + style (+ "Avoid: " negative).
      key.refs may name "@<shot>" to condition on another shot's keyframe (continuity
      of place, light and wardrobe). --n 2 keeps alternates in key.alts for the owner.
vid   image-to-video for gen shots that have a keyframe and no clip. The keyframe is the
      first frame; motion.last (a shot id or a file) adds a last frame on models that take
      one. motion.refs adds subject references on models that allow them with a first frame.
      motion.request merges raw Runware fields for one shot. Seconds = the
      shot's stretched length in build/animatic.otio, rounded up to a length the model
      allows. Submissions are logged to spend.jsonl BEFORE polling (a submitted task
      bills even if this process dies; `recover` fetches it). One failure never stops
      the others. motion.audio: true asks for the model's native sound (off by default:
      narration and music carry the film; set audio_db on the shot to hear it).
Every paid call checks budget_usd first and records Runware's own cost after.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    PRICES, all_shots, die, file_hash, find_shot, guard, hash_of, ledger, load_spec, log, need_env, project_dir, save_spec,
)

API = "https://api.runware.ai/v1"
MODELS = PRICES["models"]


def rw(tasks: list[dict], timeout: float = 600) -> list[dict]:
    key = need_env("RUNWARE_API_KEY")
    r = httpx.post(API, json=tasks, timeout=timeout, headers={"Authorization": f"Bearer {key}"})
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(json.dumps(body["errors"])[:800])
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {json.dumps(body)[:800]}")
    return body.get("data", [])


def deep_merge(into: dict, extra: dict) -> dict:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            deep_merge(into[k], v)
        else:
            into[k] = v
    return into


def model(alias: str, kind: str) -> dict:
    m = MODELS.get(alias) or next((v for v in MODELS.values() if v["air"] == alias), None)
    if not m:
        die(f"unknown model {alias!r}; `uv run gen.py models` lists them")
    if m["kind"] != kind:
        die(f"{alias} is a {m['kind']} model, not {kind}")
    return m


def size_for(m: dict, aspect: str) -> tuple[int, int]:
    sizes = m.get("sizes", {})
    if aspect not in sizes:
        die(f"{m['air']} has no size for {aspect} in prices.json; add one it accepts")
    w, h = sizes[aspect]
    return int(w), int(h)


# ---------------------------------------------------------------- uploads (cached per project)

def upload(d: Path, f: Path) -> str:
    """Runware imageUUID for a local file, uploaded once per content hash."""
    cache_f = d / "build" / "uploads.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    h = file_hash(f)
    if h in cache:
        return cache[h]
    mime = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
    data = f"data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"
    [res] = rw([{"taskType": "imageUpload", "taskUUID": str(uuid.uuid4()), "image": data}])
    cache[h] = res["imageUUID"]
    cache_f.parent.mkdir(parents=True, exist_ok=True)
    cache_f.write_text(json.dumps(cache, indent=1))
    return cache[h]


def download(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)


# ---------------------------------------------------------------- images

def image_task(m: dict, prompt: str, w: int, h: int, refs: list[str], n: int, extra: dict | None = None) -> dict:
    t = {"taskType": "imageInference", "taskUUID": str(uuid.uuid4()), "model": m["air"], "positivePrompt": prompt,
         "width": w, "height": h, "numberResults": n, "outputType": "URL", "outputFormat": "PNG",
         "deliveryMethod": "sync", "includeCost": True}
    if refs:
        t["inputs"] = {"referenceImages": refs}
    deep_merge(t, m.get("request", {}))
    if extra:
        deep_merge(t, extra)
    return t


def run_image(d: Path, spec: dict, m: dict, prompt: str, refs: list[str], n: int, stem: str, kind: str, dry: bool,
              redo: bool = False) -> list[Path]:
    folder = d / ("refs" if kind == "ref" else "keys")
    if (folder / f"{stem}.png").exists() and not redo:  # this exact request was made before
        log(f"  cached {stem}")
        return [folder / f"{stem}.png", *sorted(folder.glob(f"{stem}-v*.png"))]
    w, h = size_for(m, spec.get("aspect", "16:9") if kind != "ref" else m.get("ref_aspect", "1:1"))
    task = image_task(m, prompt, w, h, refs, n)
    est = m["usd"] * n
    if dry:
        if refs:
            task["inputs"] = {"referenceImages": [f"<{len(refs)} uploads>"]}
        print(json.dumps(task, indent=1))
        log(f"~${est:.3f}")
        return []
    guard(d, spec, est, allow_over=False)
    try:
        res = rw([task])
    except RuntimeError as e:
        ledger(d, provider="runware", model=m["air"], kind=kind, target=stem, usd=0, status="failed", error=str(e)[:300])
        log(f"FAILED {stem}: {e}")
        return []
    outs = []
    for i, r in enumerate(res):
        out = folder / (f"{stem}.png" if i == 0 else f"{stem}-v{i + 1}.png")
        download(r["imageURL"], out)
        ledger(d, provider="runware", model=m["air"], kind=kind, target=stem, usd=r.get("cost", m["usd"]),
               file=str(out.relative_to(d)), task=r.get("taskUUID"), seed=r.get("seed"), status="done")
        outs.append(out)
    return outs


def cmd_ref(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    refs = spec.setdefault("refs", {})
    r = refs.setdefault(a.name, {})
    (d / "refs").mkdir(parents=True, exist_ok=True)
    if a.src:
        src = Path(a.src)
        out = d / "refs" / f"{a.name}{src.suffix.lower()}"
        out.write_bytes(src.read_bytes())
        r["file"] = str(out.relative_to(d))
        save_spec(d, spec)
        log(f"imported {out}")
        return
    desc = r.get("desc") or die(f"refs.{a.name}.desc is empty; describe it first")
    m = model(a.model, "image")
    prompt = (f"Reference sheet: {desc}. Full figure and a close portrait side by side, neutral pose, even soft light, "
              f"plain light-grey background, no text. Style: {spec.get('style', '')}")
    stem = f"{a.name}-{hash_of(prompt, m['air'], m.get('request', {}))}"
    outs = run_image(d, spec, m, prompt, [], a.n, stem, "ref", a.dry_run, a.redo)
    if outs:
        r["file"] = str(outs[0].relative_to(d))
        r["alts"] = [str(o.relative_to(d)) for o in outs[1:]]
        save_spec(d, spec)
        log(f"ref {a.name}: {', '.join(str(o) for o in outs)}")


def ref_uploads(d: Path, spec: dict, names: list[str]) -> tuple[list[str], list[str], list[Path]]:
    """(uploaded ids, descriptions, files) for key.refs entries: a ref name or @shot."""
    ids, descs, files = [], [], []
    for n in names:
        if n.startswith("@"):
            _, other = find_shot(spec, n[1:])
            f = other.get("key", {}).get("file")
            if not f or not (d / f).exists():
                die(f"{n}: that shot has no keyframe yet; make it first")
            ids.append(upload(d, d / f))
            files.append(d / f)
            continue
        r = spec.get("refs", {}).get(n) or die(f"no ref {n!r} in video.json")
        if r.get("file") and (d / r["file"]).exists():
            ids.append(upload(d, d / r["file"]))
            files.append(d / r["file"])
        descs.append(f"{n}: {r.get('desc', '')}".strip())
    return ids, descs, files


def cmd_key(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    made = 0
    for _, s in all_shots(spec):
        if a.shots and s["id"] not in a.shots:
            continue
        if s.get("lane", "gen") not in ("gen", "still") and not a.shots:
            continue
        k = s.setdefault("key", {})
        have = k.get("file") and (d / k["file"]).exists()
        # A file not named <shot>-<hash> was placed by hand: never replace it without --redo.
        if have and not a.redo and not re.fullmatch(rf"{re.escape(s['id'])}-[0-9a-f]{{12}}(-v\d+)?", Path(k["file"]).stem):
            continue
        if not k.get("prompt"):
            if not have:
                log(f"{s['id']}: no key.prompt, skipped")
            continue
        m = model(a.model or k.get("model") or spec.get("image_model", "still"), "image")
        ids, descs, files = ref_uploads(d, spec, k.get("refs", []))
        prompt = k["prompt"]
        if descs:
            prompt += "\nCharacters and places (match the reference images exactly): " + "; ".join(descs)
        prompt += f"\nStyle: {spec.get('style', '')}"
        if spec.get("negative"):
            prompt += f"\nAvoid: {spec['negative']}"
        stem = f"{s['id']}-{hash_of(prompt, m['air'], m.get('request', {}), *files)}"
        if have and Path(k["file"]).stem == stem and not a.redo:
            continue  # up to date
        log(f"key {s['id']} ({m['air']})" + (" [the prompt or refs changed]" if have and not a.redo else ""))
        outs = run_image(d, spec, m, prompt, ids, a.n, stem, "key", a.dry_run, a.redo)
        if outs:
            k["file"] = str(outs[0].relative_to(d))
            k["alts"] = [str(o.relative_to(d)) for o in outs[1:]]
            save_spec(d, spec)
            made += 1
    log(f"keyframes made: {made}")


# ---------------------------------------------------------------- video

def stretched_seconds(d: Path, shot_id: str) -> float | None:
    f = d / "build" / "animatic.otio"
    if not f.exists():
        return None
    tl = json.loads(f.read_text())
    fps = tl["metadata"]["vs"]["fps"]
    for item in tl["tracks"]["children"][0]["children"]:
        if item.get("OTIO_SCHEMA", "").startswith("Clip") and item["name"] == shot_id:
            return item["source_range"]["duration"]["value"] / fps
    return None


def allowed_seconds(m: dict, want: float) -> int:
    opts = sorted(m.get("durations", [5]))
    return next((x for x in opts if x >= want - 0.05), opts[-1])


def cmd_vid(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    jobs = []
    for _, s in all_shots(spec):
        if s.get("lane", "gen") != "gen" or (a.shots and s["id"] not in a.shots):
            continue
        mo = s.setdefault("motion", {})
        k = s.get("key", {})
        if not k.get("file") or not (d / k["file"]).exists():
            log(f"{s['id']}: no keyframe yet, skipped")
            continue
        if not mo.get("prompt"):
            log(f"{s['id']}: no motion.prompt, skipped")
            continue
        m = model(a.model or mo.get("model") or spec.get("video_model", "motion"), "video")
        req = hash_of(mo["prompt"], d / k["file"], m["air"], m.get("request", {}), mo.get("last", ""),
                      bool(mo.get("audio")), mo.get("request", {}))
        if mo.get("file") and (d / mo["file"]).exists() and not a.redo:
            if mo.get("req") and mo["req"] != req:
                log(f"{s['id']}: the keyframe, motion prompt or model changed since its clip was made; "
                    f"`gen.py vid <p> {s['id']} --redo` pays for a new one")
            continue
        want = a.seconds or stretched_seconds(d, s["id"]) or float(s.get("dur", 5))
        secs = allowed_seconds(m, want)
        if secs + 0.05 < want:
            log(f"{s['id']}: needs {want:.1f}s, {m['air']} gives at most {secs}s; the last frame will hold")
        frames = [{"image": upload(d, d / k["file"]), "frame": "first"}]
        if mo.get("last") and m.get("last_frame"):
            lf = d / mo["last"] if (d / mo["last"]).exists() else d / find_shot(spec, mo["last"])[1]["key"]["file"]
            frames.append({"image": upload(d, lf), "frame": "last"})
        inputs: dict = {"frameImages": frames}
        if mo.get("refs") and m.get("refs_with_frames"):
            inputs["referenceImages"] = ref_uploads(d, spec, mo["refs"])[0]
        task = {"taskType": "videoInference", "taskUUID": str(uuid.uuid4()), "model": m["air"],
                "positivePrompt": f"{mo['prompt']}. {spec.get('motion_suffix', '')}".strip(), "duration": secs,
                "outputType": "URL", "outputFormat": "MP4", "outputQuality": 95,
                "deliveryMethod": "async", "includeCost": True, "numberResults": 1, "inputs": inputs}
        if m.get("sizes"):  # models that take width/height alongside a first frame
            task["width"], task["height"] = size_for(m, spec.get("aspect", "16:9"))
        # Each model's own request fields live in prices.json: "request" always, "audio_on" /
        # "audio_off" by motion.audio. Runware names differ per model (Seedance: settings.audio,
        # Veo: providerSettings.google.generateAudio), so they are data, not code.
        deep_merge(task, m.get("request", {}))
        deep_merge(task, m.get("audio_on" if mo.get("audio") else "audio_off", {}))
        deep_merge(task, mo.get("request", {}))
        est = (m.get("usd_audio", m["usd"]) if mo.get("audio") else m["usd"]) * secs
        jobs.append((s, m, task, est, req))
    if not jobs:
        log("nothing to generate")
        return
    total = sum(j[3] for j in jobs)
    if a.dry_run:
        for s, m, task, est, _ in jobs:
            log(f"{s['id']}: {m['air']} {task['duration']}s ~${est:.2f}")
            frames = [f["frame"] for f in task["inputs"]["frameImages"]]
            print(json.dumps({**{k: v for k, v in task.items() if k != "inputs"}, "frames": frames}, indent=1))
        log(f"total ~${total:.2f}")
        return
    guard(d, spec, total, a.allow_over)
    pending = {}
    for s, m, task, est, req in jobs:
        try:
            rw([task], timeout=120)
        except RuntimeError as e:
            ledger(d, provider="runware", model=m["air"], kind="vid", target=s["id"], usd=0, status="failed", error=str(e)[:300])
            log(f"FAILED to submit {s['id']}: {e}")
            continue
        ledger(d, provider="runware", model=m["air"], kind="vid", target=s["id"], task=task["taskUUID"], usd=est,
               status="submitted", seconds=task["duration"], req=req)
        log(f"submitted {s['id']} ({m['air']}, {task['duration']}s) task {task['taskUUID']}")
        pending[task["taskUUID"]] = (s, m, est, req)
    poll(d, spec, pending)


def poll(d: Path, spec: dict, pending: dict) -> None:
    started = time.time()
    while pending and time.time() - started < 30 * 60:
        time.sleep(10)
        for tid in list(pending):
            s, m, est, req = pending[tid]
            try:
                res = [r for r in rw([{"taskType": "getResponse", "taskUUID": tid}], timeout=60) if r.get("taskUUID") == tid]
            except httpx.HTTPError as e:
                log(f"  poll {s['id']}: network hiccup ({type(e).__name__}), retrying")
                continue
            except RuntimeError as e:
                ledger(d, provider="runware", model=m["air"], kind="vid", target=s["id"], task=tid, usd=0,
                       status="failed", error=str(e)[:300])
                log(f"FAILED {s['id']}: {e}\n  (moderation? rewrite the prompt, or set lane: still and move on)")
                pending.pop(tid)
                continue
            if not res or res[0].get("status") != "success":
                continue
            r = res[0]
            out = d / "clips" / f"{s['id']}-{tid[:8]}.mp4"
            download(r["videoURL"], out)
            ledger(d, provider="runware", model=m["air"], kind="vid", target=s["id"], task=tid,
                   usd=r.get("cost", est), file=str(out.relative_to(d)), status="done")
            _, shot = find_shot(spec, s["id"])
            shot.setdefault("motion", {}).update(file=str(out.relative_to(d)), req=req)
            save_spec(d, spec)
            log(f"done {s['id']} -> {out} (${r.get('cost', est):.3f})")
            pending.pop(tid)
    for tid, (s, *_) in pending.items():
        log(f"still running after 30 min: {s['id']} task {tid}; run `gen.py recover` later")


def cmd_recover(a) -> None:
    d = project_dir(a.project)
    spec = load_spec(d)
    rows = [json.loads(line) for line in (d / "spend.jsonl").read_text().splitlines() if line.strip()]
    closed = {r.get("task") for r in rows if r.get("status") in ("done", "failed")}
    open_ = {r["task"]: r for r in rows if r.get("status") == "submitted" and r.get("task") not in closed}
    if not open_:
        log("no open tasks")
        return
    pending = {}
    for tid, r in open_.items():
        _, s = find_shot(spec, r["target"])
        m = next(v for v in MODELS.values() if v["air"] == r["model"])
        pending[tid] = (s, m, r["usd"], r.get("req"))
    poll(d, spec, pending)


def cmd_models(_a) -> None:
    for alias, m in MODELS.items():
        unit = "/image" if m["kind"] == "image" else "/s"
        ds = m.get("durations", [])
        span = f"{ds[0]}-{ds[-1]}" if len(ds) > 4 and ds == list(range(ds[0], ds[-1] + 1)) else ds
        extra = f" durations {span}s" if m["kind"] == "video" else ""
        print(f"{alias:<14} {m['air']:<34} ${m['usd']}{unit:<7} {m.get('use', '')}{extra}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ref")
    s.add_argument("project")
    s.add_argument("name")
    s.add_argument("--from", dest="src")
    s.add_argument("--model", default="sheet")
    s.add_argument("--n", type=int, default=1)
    s.add_argument("--redo", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("key")
    s.add_argument("project")
    s.add_argument("shots", nargs="*")
    s.add_argument("--model")
    s.add_argument("--n", type=int, default=1)
    s.add_argument("--redo", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("vid")
    s.add_argument("project")
    s.add_argument("shots", nargs="*")
    s.add_argument("--model")
    s.add_argument("--seconds", type=float)
    s.add_argument("--redo", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--allow-over", action="store_true")
    s = sub.add_parser("recover")
    s.add_argument("project")
    sub.add_parser("models")
    a = p.parse_args()
    {"ref": cmd_ref, "key": cmd_key, "vid": cmd_vid, "recover": cmd_recover, "models": cmd_models}[a.cmd](a)


if __name__ == "__main__":
    main()
