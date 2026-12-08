#!/usr/bin/env python3
"""The content bank tool. Run it with:  sh tools/bank.sh <command>   (tools/bank.sh lists the commands)

The bank is content-bank/ (content-bank/README.md gives the full description):
  raw/               the user puts new videos and photos here
  videos/  photos/   the processed files, named <id>-<slug>.<ext>
  previews/<id>.jpg  one contact sheet for each item
  catalog.jsonl      the source data: one line of JSON for each item
  removed.jsonl      one line for each item that `remove` deleted (its number is not used again)
  CATALOG.md         the catalogue for people to read (this tool makes it from catalog.jsonl)
  .work/             the batch in progress: one folder for each raw file (facts.json, sheet.jpg, describe.json)
  .index/            the vectors (vectors.db), the locks and the logs; `index` can make them again

Three kinds of work:
  light, any time    scan, file, edit, use, remove, status, show, catalog: ffmpeg seeks and small files, no AI model
  short AI load      find: loads the text part of the model (about 8 s, under 2 GB); --words does not load it
  heavy, night only  index: runs the picture model on each new item (about 3 GB; guards: power, memory,
                     other heavy jobs). Measured on an M1 Pro: about 2.5 s for each 4 s of video.

The bank ignores the sound of a clip: a clip is B-roll, and the edit of a piece makes the sound.

The agent writes the text (describe.json). This tool writes all the other data, so each agent gets the same result.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = Path(os.environ.get("BANK_DIR") or ROOT / "content-bank").resolve()
RAW, WORK, INDEX = BANK / "raw", BANK / ".work", BANK / ".index"
CATALOG, CATALOG_MD, VECTORS = BANK / "catalog.jsonl", BANK / "CATALOG.md", INDEX / "vectors.db"
REMOVED = BANK / "removed.jsonl"

MODEL = "google/embeddinggemma-2"      # text + picture + video in one vector space; runs on this computer
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".3gp"}
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff", ".gif", ".bmp", ".dng"}
NOT_FOR_BROWSER = {".heic", ".heif", ".tif", ".tiff", ".dng", ".bmp"}   # `use` gives a JPEG for these
FACT_KEYS = ["taken", "device", "width", "height", "shape", "orientation", "duration", "fps", "slowmo", "hdr",
             "audio", "audio_db", "sheet_times", "live_photo_of", "user_note"]
AGENT_FIELDS = ["slug", "what", "moments", "people", "place", "look", "mood", "good_for", "text_space", "avoid",
                "quality", "tags", "source"]
OLD_FIELDS = ["sound", "speech", "speech_lang"]   # from the time when the bank kept the sound: `catalog` removes them
STOP = set("a an the of in on at to for with and or is are was it its this that from by as into his her their he she "
           "they them him who what when then than some someone something one two very goes go going gets get".split())
WEIGHT = {"meaning": 1.5, "look": 1.0, "like": 1.0, "words": 0.5}   # how much each list counts in `find`
MIN_FREE_GB = 20       # status and scan give a warning below this
MIN_MEMORY_PCT = 20    # index does not start below this
WINDOW = 4             # frames (seconds) in one moment window of a video


# ---------------------------------------------------------------- small helpers

def out(cmd, check=True):
    if not shutil.which(str(cmd[0])):
        if check:
            raise RuntimeError(f"{cmd[0]} is not installed or not available on this system.")
        return ""
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr.strip()[-300:]}")
    return r.stdout


def rel(p):
    p = Path(p)
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def fmt_t(s, fine=False):
    s = max(0.0, float(s))
    if fine:
        return f"{int(s // 60)}:{s % 60:04.1f}"
    return f"{int(s // 60)}:{int(s % 60):02d}"


def parse_t(text):
    parts = [float(x) for x in str(text).strip().split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))


def parse_span(text):
    a, b = re.split(r"\s*[-–—]\s*", str(text).strip(), maxsplit=1)
    return parse_t(a), parse_t(b)


def today():
    return dt.date.today().isoformat()


def quick_hash(p):
    """The size plus the first and the last MiB: fast for large videos, and enough to find the same file again."""
    size = p.stat().st_size
    h = hashlib.sha1(str(size).encode())
    with open(p, "rb") as f:
        h.update(f.read(1 << 20))
        if size > 2 << 20:
            f.seek(size - (1 << 20))
            h.update(f.read(1 << 20))
    return h.hexdigest()[:16]


def ensure_dirs():
    for d in (RAW, BANK / "videos", BANK / "photos", BANK / "previews", WORK, INDEX):
        d.mkdir(parents=True, exist_ok=True)


@contextlib.contextmanager
def locked(name="catalog", wait=True):
    """One writer at a time: Claude and agy can work in this folder at the same time."""
    INDEX.mkdir(parents=True, exist_ok=True)
    f = open(INDEX / f"{name}.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BlockingIOError:
        f.close()
        raise SystemExit(f"Stopped: another `{name}` run is in progress.")
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def cat_load():
    if not CATALOG.exists():
        return []
    items = [json.loads(line) for line in CATALOG.read_text().splitlines() if line.strip()]
    for it in items:
        for k in OLD_FIELDS:
            it.pop(k, None)
    return items


def cat_save(items):
    tmp = CATALOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in sorted(items, key=lambda i: i["id"])))
    os.replace(tmp, CATALOG)


def cat_get(items, item_id):
    item_id = str(item_id).lstrip("#").zfill(4)
    for it in items:
        if it["id"] == item_id:
            return it
    raise SystemExit(f"No item {item_id} in the content bank.")


def free_gb():
    return shutil.disk_usage(BANK).free / 1e9


# ---------------------------------------------------------------- facts (the script fills these)

def shape_of(w, h):
    r = w / h
    names = {"9:20": 9 / 20, "20:9": 20 / 9, "9:16": 9 / 16, "2:3": 2 / 3, "3:4": 3 / 4, "4:5": 4 / 5, "1:1": 1, "5:4": 5 / 4, "4:3": 4 / 3,
             "3:2": 3 / 2, "16:9": 16 / 9, "2:1": 2, "21:9": 21 / 9}
    name, val = min(names.items(), key=lambda kv: abs(kv[1] - r))
    shape = name if abs(val - r) / val < 0.035 else f"{r:.2f}:1"
    return shape, "square" if 0.95 <= r <= 1.05 else "vertical" if r < 1 else "horizontal"


def res_of(w, h):
    s = min(w, h)
    return "4K" if s >= 2000 else "1080p" if s >= 1080 else "720p" if s >= 720 else f"{w}×{h}"


def date_from(text):
    m = re.search(r"(?<!\d)((?:19|20)\d{2})[-_:.]?(\d{2})[-_:.]?(\d{2})(?!\d)", text or "")
    if m and 1 <= int(m[2]) <= 12 and 1 <= int(m[3]) <= 31 and 1990 <= int(m[1]) <= dt.date.today().year:
        return f"{m[1]}-{m[2]}-{m[3]}"
    return None


def probe_video(p):
    j = json.loads(out(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", p]))
    v = next((s for s in j["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        raise ValueError("no video stream")
    w, h = int(v["width"]), int(v["height"])
    rot = next((float(sd["rotation"]) for sd in v.get("side_data_list", []) if "rotation" in sd), 0)
    rot = rot or float(v.get("tags", {}).get("rotate", 0) or 0)
    if abs(int(rot)) % 180 == 90:      # the phone stores the picture on its side
        w, h = h, w
    dur = float(j["format"].get("duration") or v.get("duration") or 0)
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    tags = {k.lower(): val for k, val in j["format"].get("tags", {}).items()}
    shape, orient = shape_of(w, h)
    facts = {"width": w, "height": h, "shape": shape, "orientation": orient, "duration": round(dur, 2),
             "fps": round(fps, 2), "slowmo": fps >= 100,
             "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084"),
             "taken": date_from(tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time")),
             "device": " ".join(x for x in (tags.get("com.apple.quicktime.make"),
                                            tags.get("com.apple.quicktime.model")) if x) or None}
    facts["audio"], facts["audio_db"] = "none", None
    if any(s["codec_type"] == "audio" for s in j["streams"]):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-t", "90", "-i", str(p), "-vn", "-af",
                            "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        mean = re.search(r"mean_volume:\s*(-?[\d.]+|-inf)", r.stderr)
        peak = re.search(r"max_volume:\s*(-?[\d.]+|-inf)", r.stderr)
        mean = float(mean[1]) if mean and mean[1] != "-inf" else -91.0
        peak = float(peak[1]) if peak and peak[1] != "-inf" else -91.0
        facts["audio"] = "silent" if peak < -50 else "quiet" if mean < -45 else "sound"
        facts["audio_db"] = [round(mean, 1), round(peak, 1)]
    return facts


def open_photo(p):
    """Open a picture, using pillow-heif on Linux and sips on macOS."""
    from PIL import Image, ImageOps

    if sys.platform.startswith("linux"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            pass

    try:
        im = Image.open(p)
        im.load()
    except Exception:
        if sys.platform == "darwin":
            with tempfile.TemporaryDirectory() as td:
                out(["sips", "-s", "format", "jpeg", p, "--out", f"{td}/c.jpg"])
                im = Image.open(f"{td}/c.jpg")
                im.load()
        else:
            raise

    exif = im.getexif()
    return ImageOps.exif_transpose(im).convert("RGB"), exif


def probe_photo(p, preview):
    im, exif = open_photo(p)
    w, h = im.size
    shape, orient = shape_of(w, h)
    try:
        taken = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
    except Exception:
        taken = None
    if not taken:
        if sys.platform == "darwin":
            m = re.search(r"creation: (\S+)", out(["sips", "-g", "creation", p], check=False))
            taken = m[1] if m and "nil" not in m[1] else None
        else:
            taken = dt.datetime.fromtimestamp(Path(p).stat().st_mtime).strftime("%Y:%m:%d %H:%M:%S")
    device = " ".join(str(x).strip() for x in (exif.get(0x010F), exif.get(0x0110)) if x) or None
    im.thumbnail((1280, 1280))
    im.save(preview, quality=85)
    return {"width": w, "height": h, "shape": shape, "orientation": orient, "taken": date_from(str(taken or "")),
            "device": device}


def ffmpeg_hw(args, made):
    """Run ffmpeg with the hardware decoder. If it makes no file (AV1 on an M1), run it with the software decoder."""
    for hw in (["-hwaccel", "videotoolbox"], []):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *hw, *args], capture_output=True)
        if made():
            return


def make_sheet(p, facts, sheet):
    """One picture with frames from the full length of the clip. Each frame shows its time."""
    from PIL import Image, ImageDraw, ImageFont
    dur = facts["duration"]
    n = 1 if dur < 1 else 4 if dur < 4 else 9 if dur <= 30 else 16 if dur <= 120 else 25
    cols = int(n ** 0.5)
    cw = {"vertical": 1080, "square": 1200}.get(facts["orientation"], 1440) // cols
    cells = []
    with tempfile.TemporaryDirectory() as td:
        for k in range(n):
            t = dur * (k + 0.5) / n
            f = f"{td}/{k:02d}.jpg"
            ffmpeg_hw(["-ss", f"{t:.3f}", "-i", str(p), "-an", "-frames:v", "1",
                       "-vf", f"scale={cw}:-2", "-q:v", "3", f], lambda: os.path.exists(f))
            if os.path.exists(f):
                cells.append((t, Image.open(f).convert("RGB")))
    if not cells:
        raise ValueError("ffmpeg could not read a frame")
    ch = cells[0][1].height
    img = Image.new("RGB", (cols * cw, -(-len(cells) // cols) * ch), "black")
    draw, font = ImageDraw.Draw(img), ImageFont.load_default(size=max(18, cw // 13))
    for i, (t, im) in enumerate(cells):
        x, y = (i % cols) * cw, (i // cols) * ch
        img.paste(im if im.size == (cw, ch) else im.resize((cw, ch)), (x, y))
        label = fmt_t(t, fine=dur < 20)
        box = draw.textbbox((x + 8, y + 6), label, font=font)
        draw.rectangle((box[0] - 5, box[1] - 4, box[2] + 5, box[3] + 4), fill=(0, 0, 0))
        draw.text((x + 8, y + 6), label, fill=(255, 255, 255), font=font)
    img.save(sheet, quality=85)
    return [round(t, 1) for t, _ in cells]


def facts_line(f):
    bits = [f["kind"], f"{f['orientation']} {f['shape']}",
            res_of(f["width"], f["height"]) if f["kind"] == "video" else f"{f['width']}×{f['height']}"]
    if f["kind"] == "video":
        bits += [f"{f['duration']:.1f} s", f"{f['fps']:.0f} fps"]
        bits += ["slow motion"] if f.get("slowmo") else []
        bits += ["HDR"] if f.get("hdr") else []
        bits += [{"none": "no sound track", "silent": "silent", "quiet": "quiet sound"}.get(f.get("audio"), "sound")]
    bits += [f"taken {f['taken']}"] if f.get("taken") else []
    bits += [f["device"]] if f.get("device") else []
    return " · ".join(bits)


# ---------------------------------------------------------------- scan: raw/ -> .work/

def user_note(p):
    """Text from note*.txt / notes*.md in the folder of the file and in the folders above it (inside raw/)."""
    texts, d = [], p.parent
    while True:
        for n in sorted(d.iterdir()):
            if n.is_file() and re.match(r"notes?\b.*\.(txt|md)$", n.name, re.I):
                texts.insert(0, n.read_text(errors="replace").strip())
        if d == RAW or RAW not in d.parents:
            break
        d = d.parent
    return "\n".join(t for t in texts if t)[:1500]


def raw_files():
    files = [p for p in sorted(RAW.rglob("*")) if p.is_file()
             and not any(part.startswith(("_", ".")) for part in p.relative_to(RAW).parts)]
    media = [p for p in files if p.suffix.lower() in VIDEO_EXT | PHOTO_EXT]
    other = [p for p in files if p not in media and not re.match(r"notes?\b.*\.(txt|md)$", p.name, re.I)]
    return media, other


def work_items():
    res = []
    for d in sorted(WORK.iterdir()) if WORK.exists() else []:
        if d.is_dir() and (d / "facts.json").exists():
            facts = json.loads((d / "facts.json").read_text())
            desc = None
            if (d / "describe.json").exists():
                try:
                    desc = json.loads((d / "describe.json").read_text())
                    if not isinstance(desc, dict):
                        raise ValueError("the file must hold one JSON object")
                except ValueError as e:               # an agent wrote text that is not JSON: report it, do not stop
                    desc = {"_bad_json": str(e)}
            res.append((d, facts, desc))
    return res


def template(facts, d):
    video = facts["kind"] == "video"
    t = {"_help": "Fill the fields without '_'. Do not change the '_' fields. The content-bank skill gives the rules.",
         "_file": rel(RAW / facts["src"]), "_facts": facts_line(facts), "_sheet": rel(d / "sheet.jpg")}
    if facts.get("user_note"):
        t["_user_note"] = facts["user_note"]
    if facts.get("removed_before"):
        t["_removed_before"] = (f"The user removed this file from the bank on {facts['removed_before']['removed']} "
                                f"(item {facts['removed_before']['id']}). Give it a reject reason, unless the user "
                                "tells you to add it again.")
    if facts.get("live_photo_of"):
        t["_live_photo"] = f"This short video is the motion part of the Live Photo {facts['live_photo_of']}."
    t.update({"slug": "", "what": ""})
    if video:
        t["moments"] = [{"at": "0:00-0:00", "what": ""}]
    t.update({"people": "", "place": "", "look": "", "mood": "", "good_for": [], "text_space": "", "avoid": "",
              "quality": 0, "tags": [], "source": "own", "reject": ""})
    return t


def cmd_scan(a):
    ensure_dirs()
    media, other = raw_files()
    known = {it["hash"]: it["id"] for it in cat_load()}
    before = {r["hash"]: r for r in removed()}
    have = {f["src"]: (d, f) for d, f, _ in work_items()}
    for src, (d, f) in list(have.items()):        # the user took the file out of raw/ again
        if not (RAW / src).exists():
            shutil.rmtree(d)
            del have[src]
    seen = {f["hash"]: src for src, (d, f) in have.items()}
    new, problems = 0, []
    for p in media:
        src, st = str(p.relative_to(RAW)), p.stat()
        if src in have and have[src][1]["size"] == st.st_size and have[src][1]["mtime"] == int(st.st_mtime):
            continue
        if time.time() - st.st_mtime < 5:
            problems.append(f"{src}: the copy is not complete; run scan again")
            continue
        if src in have:
            shutil.rmtree(have[src][0])
        h = quick_hash(p)
        kind = "video" if p.suffix.lower() in VIDEO_EXT else "photo"
        d = WORK / f"{re.sub(r'[^A-Za-z0-9]+', '-', p.stem).strip('-')[:40] or 'file'}-{h[:6]}"
        d.mkdir(parents=True, exist_ok=True)
        facts = {"src": src, "original": p.name, "size": st.st_size, "mtime": int(st.st_mtime), "hash": h,
                 "kind": kind}
        dup = known.get(h) or (f"raw/{seen[h]}" if h in seen and seen[h] != src else None)
        if dup:
            facts["duplicate_of"] = dup
            (d / "facts.json").write_text(json.dumps(facts, indent=1))
            continue
        seen[h] = src
        try:
            if kind == "video":
                facts.update(probe_video(p))
                facts["sheet_times"] = make_sheet(p, facts, d / "sheet.jpg")
                twin = next((q.name for q in p.parent.iterdir() if q.stem.lower() == p.stem.lower()
                             and q.suffix.lower() in PHOTO_EXT), None)
                if twin and facts["duration"] <= 4.5:
                    facts["live_photo_of"] = twin
            else:
                facts.update(probe_photo(p, d / "sheet.jpg"))
        except Exception as e:
            shutil.rmtree(d)
            problems.append(f"{src}: cannot read it ({e})")
            continue
        facts["taken"] = facts.get("taken") or date_from(p.name)
        facts["user_note"] = user_note(p)
        if h in before:
            facts["removed_before"] = {"id": before[h]["id"], "removed": before[h]["removed"]}
        (d / "facts.json").write_text(json.dumps(facts, indent=1))
        (d / "describe.json").write_text(json.dumps(template(facts, d), indent=1, ensure_ascii=False) + "\n")
        new += 1
    items = work_items()
    todo = [(d, f) for d, f, desc in items if desc is not None and not filled(desc)]
    ready = [d for d, f, desc in items if desc is not None and filled(desc)]
    dups = [(d, f) for d, f, desc in items if f.get("duplicate_of")]
    print(f"Scanned {rel(RAW)}: {new} new, {len(todo)} to describe, {len(ready)} described and not filed, "
          f"{len(dups)} duplicate, {len(other)} not a video or a photo.")
    for d, f in todo:
        print(f"  {rel(d / 'describe.json')}\n      {facts_line(f)}   [{f['src']}]")
        if f.get("removed_before"):
            print(f"      NOTE: the user removed this file from the bank on {f['removed_before']['removed']} "
                  f"(item {f['removed_before']['id']}). Give it a reject reason, unless the user tells you "
                  "to add it again.")
    for d, f in dups:
        print(f"  duplicate: {f['src']} is the same file as {f['duplicate_of']} (`file` moves it to raw/_duplicates/)")
    for p in other:
        print(f"  ignored: {p.relative_to(RAW)}")
    for line in problems:
        print(f"  PROBLEM: {line}")
    if todo:
        print("Next: for each item, look at sheet.jpg, fill describe.json, then run: sh tools/bank.sh file")
    elif ready or dups:
        print("Next: sh tools/bank.sh file")
    if free_gb() < MIN_FREE_GB:
        print(f"WARNING: the disk has only {free_gb():.0f} GB free.")


# ---------------------------------------------------------------- file: .work/ -> the bank

def filled(desc):
    return bool(str(desc.get("slug", "")).strip() or str(desc.get("reject", "")).strip())


def check(desc, facts):
    """The rules for a description. Returns the list of errors."""
    e, video = [], facts["kind"] == "video"
    slug = str(desc.get("slug", ""))
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){1,6}", slug) or len(slug) > 50:
        e.append("slug: 2 to 7 lowercase words with hyphens, 50 characters maximum")
    what = str(desc.get("what", "")).strip()
    if not what or len(what.split()) > 30:
        e.append("what: one sentence, 30 words maximum")
    for k in ("people", "place", "look", "mood"):
        if not str(desc.get(k, "")).strip():
            e.append(f"{k}: must not be empty (write 'none' or 'unknown' when that is the fact)")
    for k, n in (("good_for", 2), ("tags", 3)):
        v = desc.get(k)
        if not isinstance(v, list) or len(v) < n or not all(isinstance(x, str) and x.strip() for x in v):
            e.append(f"{k}: a list with a minimum of {n} entries")
    if desc.get("quality") not in (1, 2, 3, 4, 5):
        e.append("quality: a number from 1 to 5")
    if video:
        moments = [m for m in desc.get("moments") or [] if str(m.get("what", "")).strip()]
        for m in moments:
            try:
                t0, t1 = parse_span(m.get("at", ""))
                if not (0 <= t0 < t1 <= facts["duration"] + 1):
                    raise ValueError
            except Exception:
                e.append(f"moments: '{m.get('at')}' is not a time range in this clip (0:00-{fmt_t(facts['duration'])})")
        if facts["duration"] >= 8 and not moments:
            e.append("moments: give 1 to 5 moments for a clip of 8 s or more")
    return e


def clean(desc, facts):
    it = {k: desc[k] for k in AGENT_FIELDS if k in desc}
    for k in ("slug", "what", "people", "place", "look", "mood", "text_space", "avoid", "source"):
        if k in it:
            it[k] = str(it[k]).strip()
    it["source"] = it.get("source") or "own"
    if facts["kind"] == "video":
        it["moments"] = [{"at": "{}-{}".format(*map(fmt_t, parse_span(m["at"]))), "what": m["what"].strip()}
                         for m in desc.get("moments") or [] if str(m.get("what", "")).strip()]
    else:
        it.pop("moments", None)
    return it


def name_to_id(filed, items):
    """A description can refer to a different file of raw/ ("second take of IMG_4567.MOV"). Give the ID of that item."""
    count, ids = {}, {}
    for it in [i for i in items if i.get("added") == today()]:
        n = Path(it["original"]).stem
        count[n] = count.get(n, 0) + 1
        ids[n] = it["id"]
    pats = [(re.compile(r"(?<![\w.-])" + re.escape(n) + r"(\.[A-Za-z0-9]{2,5})?(?![\w-])"), ids[n])
            for n in sorted(ids, key=len, reverse=True)
            if count[n] == 1 and len(n) >= 8 and re.search(r"[-_\d]", n)]
    for it in filed:
        texts = [(it, k) for k in ("what", "avoid", "people", "place", "look", "text_space") if it.get(k)]
        texts += [(m, "what") for m in it.get("moments") or []]
        for obj, k in texts:
            for pat, iid in pats:
                if iid != it["id"]:
                    obj[k] = pat.sub(f"item {iid}", obj[k])


def cmd_file(a):
    ensure_dirs()
    filed, waiting, bad = [], 0, []
    with locked():
        items = cat_load()
        nxt = max([int(i["id"]) for i in items] + [int(r["id"]) for r in removed()] + [0]) + 1
        for d, facts, desc in work_items():
            src = RAW / facts["src"]
            if not src.exists():
                shutil.rmtree(d)
                continue
            if facts.get("duplicate_of") or (desc and str(desc.get("reject", "")).strip()):
                side = RAW / ("_duplicates" if facts.get("duplicate_of") else "_rejected")
                side.mkdir(exist_ok=True)
                shutil.move(src, side / src.name)
                why = facts.get("duplicate_of") or desc["reject"]
                print(f"  moved {facts['src']} to raw/{side.name}/ ({why})")
                shutil.rmtree(d)
                continue
            if desc and desc.get("_bad_json"):
                bad.append((d, [f"the file is not correct JSON ({desc['_bad_json']}). Correct the file."]))
                continue
            if not filled(desc):
                waiting += 1
                continue
            errors = check(desc, facts)
            if errors:
                bad.append((d, errors))
                continue
            item_id = f"{nxt:04d}"
            nxt += 1
            sub = "videos" if facts["kind"] == "video" else "photos"
            name = f"{item_id}-{desc['slug'].strip()}{src.suffix.lower()}"
            shutil.move(src, BANK / sub / name)
            shutil.move(d / "sheet.jpg", BANK / "previews" / f"{item_id}.jpg")
            it = {"id": item_id, "kind": facts["kind"], "file": f"{sub}/{name}", "preview": f"previews/{item_id}.jpg",
                  "original": facts["src"], "hash": facts["hash"], "added": today()}
            it.update({k: facts[k] for k in FACT_KEYS if facts.get(k) not in (None, "", [])})
            it.update(clean(desc, facts))
            it["used_in"] = []
            items.append(it)
            filed.append(it)
            shutil.rmtree(d)
        name_to_id(filed, items)
        for f in sorted(WORK.glob("edit-*.json")):      # changed descriptions from `edit`
            desc = json.loads(f.read_text())
            it = cat_get(items, desc["_id"])
            errors = check(desc, it)
            if errors:
                bad.append((f, errors))
                continue
            new = clean(desc, it)
            if new["slug"] != it["slug"]:
                old = BANK / it["file"]
                it["file"] = f"{Path(it['file']).parent}/{it['id']}-{new['slug']}{old.suffix}"
                old.rename(BANK / it["file"])
            it.update(new)
            f.unlink()
            print(f"  changed {it['id']} {it['slug']}")
        cat_save(items)
        write_catalog_md(items)
        for d in [p for p in RAW.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))]:
            rest = [p for p in d.rglob("*") if p.is_file() and p.name != ".DS_Store"]
            if any(p.suffix.lower() in VIDEO_EXT | PHOTO_EXT for p in rest):
                continue
            if rest:                                    # only notes are left: the catalogue has their text
                (RAW / "_done").mkdir(exist_ok=True)
                shutil.move(d, RAW / "_done" / f"{d.name}-{today()}")
            else:
                shutil.rmtree(d)
    for it in filed:
        print(f"  {it['id']}  {it['file']}")
    print(f"Filed {len(filed)}. {waiting} wait for a description. {len(bad)} have errors.")
    for d, errors in bad:
        print(f"  ERRORS in {rel(d if d.is_file() else d / 'describe.json')}:")
        for line in errors:
            print(f"    - {line}")
    if filed:
        print("The new items have no vectors yet. `find` uses their words until the next night run of: "
              "sh tools/bank.sh index --until 07:00")
    if bad:
        raise SystemExit(1)


def cmd_edit(a):
    ensure_dirs()
    it = cat_get(cat_load(), a.id)
    d = {"_help": "Change the fields without '_', then run: sh tools/bank.sh file", "_id": it["id"],
         "_file": rel(BANK / it["file"]), "_facts": facts_line(it), "_sheet": rel(BANK / it["preview"])}
    d.update({k: it[k] for k in AGENT_FIELDS if k in it})
    f = WORK / f"edit-{it['id']}.json"
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    print(rel(f))


def cmd_show(a):
    it = cat_get(cat_load(), a.id)
    print(json.dumps(it, indent=1, ensure_ascii=False))
    print(f"file: {rel(BANK / it['file'])}\npreview: {rel(BANK / it['preview'])}")


# ---------------------------------------------------------------- the catalogue for people

def write_catalog_md(items):
    nv = sum(i["kind"] == "video" for i in items)
    L = ["# Content bank: catalogue", "",
         f"{len(items)} items: {nv} videos and {len(items) - nv} photos. `tools/bank.py` makes this file from "
         "`catalog.jsonl`. Do not change it by hand. To change a description: `sh tools/bank.sh edit <id>`.", ""]
    for it in sorted(items, key=lambda i: i["id"]):
        L += [f"## {it['id']} · {it['slug']}", "", f'<img src="{it["preview"]}" width="240" align="right">', "",
              f"**{it['what']}**", "", f"`{it['file']}` · {facts_line(it)}", ""]
        for m in it.get("moments") or []:
            L.append(f"- `{m['at']}` {m['what']}")
        for label, k in (("People", "people"), ("Place", "place"), ("Look", "look"), ("Mood", "mood"),
                         ("Text space", "text_space"), ("Avoid", "avoid")):
            if it.get(k):
                L.append(f"- {label}: {it[k]}")
        L.append(f"- Good for: {', '.join(it['good_for'])}")
        L.append(f"- Tags: {', '.join(it['tags'])} · Quality: {it['quality']}/5"
                 + (f" · Source: {it['source']}" if it.get("source", "own") != "own" else ""))
        if it.get("used_in"):
            L.append("- Used in: " + ", ".join(u["piece"] + (f" ({u['at']})" if u.get("at") else "")
                                                for u in it["used_in"]))
        L += ["", '<br clear="right">', ""]
    CATALOG_MD.write_text("\n".join(L))


def cmd_catalog(a):
    ensure_dirs()
    with locked():
        items = cat_load()
        if items:
            cat_save(items)                 # the data file gets the same clean-up as the items in memory
        write_catalog_md(items)
    print(f"{rel(CATALOG_MD)}: {len(items)} items")


# ---------------------------------------------------------------- status

def vec_db():
    INDEX.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(VECTORS, timeout=60)
    con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS vec(item TEXT, part TEXT, t0 REAL, t1 REAL, v BLOB);
        CREATE INDEX IF NOT EXISTS vec_item ON vec(item, part);
        CREATE TABLE IF NOT EXISTS done(item TEXT, part TEXT, sig TEXT, PRIMARY KEY(item, part));
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);""")
    return con


def desc_text(it):
    """The text of an item: for the word search and for the vector of the description."""
    parts = [it["what"]]
    parts += [f"{m['what']}." for m in it.get("moments") or []]
    for label, k in (("People", "people"), ("Place", "place"), ("Look", "look"), ("Mood", "mood")):
        if it.get(k) and it[k].lower() not in ("none", "unknown"):
            parts.append(f"{label}: {it[k]}.")
    parts.append("Good for: " + ", ".join(it.get("good_for", [])) + ".")
    parts.append("Tags: " + ", ".join(it.get("tags", [])) + ".")
    return " ".join(parts)


def sig(text):
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def index_todo(items, con):
    done = {(i, p): s for i, p, s in con.execute("SELECT item, part, sig FROM done")}
    visual = [it for it in items if done.get((it["id"], "visual")) != it["hash"]]
    desc = [it for it in items if done.get((it["id"], "desc")) != sig(desc_text(it))]
    return visual, desc


def cmd_status(a):
    ensure_dirs()
    items = cat_load()
    media, other = raw_files()
    work = work_items()
    todo = sum(1 for d, f, desc in work if desc is not None and not filled(desc))
    ready = sum(1 for d, f, desc in work if desc is not None and filled(desc))
    nv = sum(i["kind"] == "video" for i in items)
    size = sum(p.stat().st_size for sub in ("videos", "photos", "raw") for p in (BANK / sub).rglob("*") if p.is_file())
    con = vec_db()
    visual, desc = index_todo(items, con)
    print(f"Content bank: {rel(BANK)}")
    print(f"  raw/        {len(media)} files wait ({len(media) - len(work)} not scanned, {todo} to describe, "
          f"{ready} described and not filed)")
    print(f"  the bank    {len(items)} items: {nv} videos, {len(items) - nv} photos; "
          f"{sum(1 for i in items if i.get('used_in'))} used in a piece")
    print(f"  the index   {len(visual)} items without picture vectors, {len(desc)} descriptions without a vector")
    print(f"  the disk    the bank uses {size / 1e9:.1f} GB; {free_gb():.0f} GB are free")
    if free_gb() < MIN_FREE_GB:
        print(f"WARNING: fewer than {MIN_FREE_GB} GB are free. Move old files off this computer before you add more.")
    if visual or desc:
        print("To make the index (at night, with the charger): sh tools/bank.sh index --until 07:00")


# ---------------------------------------------------------------- the model

def load_model(vision):
    """EmbeddingGemma 2 without the audio part (its sound search failed our test of 2026-11-25)."""
    import logging
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    for name in ("torch.distributed.elastic.multiprocessing.redirects", "sentence_transformers", "transformers",
                 "huggingface_hub"):
        logging.getLogger(name).setLevel(logging.ERROR)
    import torch
    import transformers
    from sentence_transformers import SentenceTransformer
    transformers.logging.set_verbosity_error()
    transformers.logging.disable_progress_bar()
    mps = torch.backends.mps.is_available()
    cfg = {"audio_config": None} if vision else {"audio_config": None, "vision_config": None}
    try:
        return SentenceTransformer(MODEL, device="mps" if mps else "cpu", config_kwargs=cfg,
                                   model_kwargs={"torch_dtype": torch.bfloat16 if mps else torch.float32})
    except OSError as e:
        raise SystemExit(f"The model {MODEL} is not on this computer. Run: sh tools/bank.sh setup\n({e})")


def free_memory():
    """Call this after the last reference to a model is gone (model = None): the memory goes back to the system."""
    import gc
    import torch
    gc.collect()
    if torch.backends.mps.is_available():
        torch.mps.empty_cache()


def load_vectors(con):
    import numpy as np
    rows = con.execute("SELECT item, part, t0, t1, v FROM vec").fetchall()
    res = {}
    for part in ("visual", "desc"):
        sel = [r for r in rows if r[1] == part]
        mat = np.vstack([np.frombuffer(r[4], dtype=np.float32) for r in sel]) if sel else None
        res[part] = ([(r[0], r[2], r[3]) for r in sel], mat)
    return res


# ---------------------------------------------------------------- find

def word_rank(pool, query):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE VIRTUAL TABLE t USING fts5(id UNINDEXED, body, tokenize='porter unicode61')")
    con.executemany("INSERT INTO t VALUES (?, ?)",
                    [(it["id"], f"{it['slug'].replace('-', ' ')} {desc_text(it)} {it['original']}") for it in pool])
    terms = [w for w in (re.sub(r"[^\wऀ-ॿ]+", "", x) for x in query.lower().split()) if w and w not in STOP]
    if not terms:
        return []
    match = " OR ".join(f'"{w}"' for w in terms)
    return [r[0] for r in con.execute("SELECT id FROM t WHERE t MATCH ? ORDER BY bm25(t)", (match,))]


def best_by_item(keys, sims, allowed):
    best = {}
    for (item, t0, t1), s in zip(keys, sims):
        if item in allowed and (item not in best or s > best[item][0]):
            best[item] = (float(s), t0, t1)
    return best


def cmd_find(a):
    items = cat_load()
    if not a.query and not a.like:
        raise SystemExit('Give a query: sh tools/bank.sh find "an old man alone at home"')
    pool = [it for it in items
            if (not a.kind or it["kind"] == a.kind)
            and (not a.shape or it["orientation"] == a.shape)
            and (a.min is None or it.get("duration", 1e9) >= a.min)
            and (a.max is None or it.get("duration", 0) <= a.max)
            and it["quality"] >= a.quality
            and (not a.unused or not it.get("used_in"))]
    by_id = {it["id"]: it for it in pool}
    vec, q_emb, like = None, None, None
    if not a.words and VECTORS.exists():
        import numpy as np
        vec = load_vectors(vec_db())
        if vec["visual"][1] is None and vec["desc"][1] is None:
            vec = None
    if vec:
        like_file = a.like and not re.fullmatch(r"#?\d{1,5}", a.like)
        if a.like and not like_file:        # an item of the bank as the query: its vectors are in the index
            lid = cat_get(items, a.like)["id"]
            keys, mat = vec["visual"]
            like = np.vstack([mat[i] for i, k in enumerate(keys) if k[0] == lid] or [np.zeros(mat.shape[1])])
            by_id.pop(lid, None)
        if a.query or like_file:
            model = load_model(vision=bool(like_file))
            if a.query:
                q_emb = model.encode(a.query, prompt_name="SearchQuery", normalize_embeddings=True,
                                     show_progress_bar=False)
            if like_file:
                like = model.encode([open_photo(Path(a.like))[0]], normalize_embeddings=True, show_progress_bar=False)
    elif a.like:
        raise SystemExit("--like needs the index. Run at night: sh tools/bank.sh index")
    results = []
    for qi, query in enumerate(a.query or [None]):
        lists = {}
        if query:
            lists["words"] = {i: (0.0, None, None) for i in word_rank(pool, query)}
        if vec:
            keys, mat = vec["visual"]
            if mat is not None and query:
                lists["look"] = best_by_item(keys, mat @ q_emb[qi], by_id)
            if mat is not None and like is not None:
                lists["like"] = best_by_item(keys, (mat @ like.T).max(axis=1), by_id)
            keys, mat = vec["desc"]
            if mat is not None and query:
                lists["meaning"] = best_by_item(keys, mat @ q_emb[qi], by_id)
        score, ranks = {}, {}
        for name, hits in lists.items():      # reciprocal rank fusion: no score of one list is compared with another
            order = list(hits) if name == "words" else sorted(hits, key=lambda i: -hits[i][0])
            for r, item in enumerate(order, 1):
                score[item] = score.get(item, 0) + WEIGHT[name] / (20 + r)
                ranks.setdefault(item, {})[name] = r
        top = sorted(score, key=lambda i: -score[i])[:a.top]
        rows = []
        for item in top:
            it = by_id[item]
            look = (lists.get("look") or lists.get("like") or {}).get(item)
            moment = f"{fmt_t(look[1])}-{fmt_t(look[2])}" if look and it["kind"] == "video" else None
            rows.append({"id": item, "kind": it["kind"], "file": rel(BANK / it["file"]),
                         "preview": rel(BANK / it["preview"]), "shape": f"{it['orientation']} {it['shape']}",
                         "duration": it.get("duration"), "quality": it["quality"], "what": it["what"],
                         "best_moment": moment, "look_score": round(look[0], 3) if look else None,
                         "ranks": ranks[item], "moments": it.get("moments"), "text_space": it.get("text_space"),
                         "avoid": it.get("avoid"), "used": len(it.get("used_in") or [])})
        results.append({"query": query or f"like {a.like}", "results": rows})
    if a.json:
        print(json.dumps(results, indent=1, ensure_ascii=False))
        return
    how = "words + meaning + look" if vec else "words only (no index, or --words)"
    for res in results:
        print(f'\n"{res["query"]}"  [{how}; {len(pool)} of {len(items)} items pass the filters]')
        if not res["results"]:
            print("  no result")
        for n, r in enumerate(res["results"], 1):
            length = f" · {r['duration']:.0f} s" if r["duration"] else ""
            via = ", ".join(f"{k} #{v}" for k, v in r["ranks"].items())
            print(f" {n:>2}. {r['id']}  {r['kind']} · {r['shape']}{length} · quality {r['quality']}"
                  f"{' · used ' + str(r['used']) + '×' if r['used'] else ''}"
                  f"   ({via})")
            print(f"     {r['what']}")
            if r["best_moment"]:
                print(f"     best moment by look: {r['best_moment']}")
            for m in r["moments"] or []:
                print(f"     moment {m['at']}: {m['what']}")
            if r["avoid"]:
                print(f"     avoid: {r['avoid']}")
            print(f"     preview: {r['preview']}")
    print("\nLook at the previews before you pick. Then: sh tools/bank.sh use <id> channels/<channel>/<piece> [--at 0:02-0:09]")


# ---------------------------------------------------------------- use: an item goes into a piece

def cmd_use(a):
    piece = (ROOT / a.piece).resolve() if not os.path.isabs(a.piece) else Path(a.piece)
    if not piece.is_dir():
        raise SystemExit(f"No folder {a.piece}")
    if a.at:
        a.at = "{}-{}".format(*map(fmt_t, parse_span(a.at)))
    with locked():
        items = cat_load()
        it = cat_get(items, a.id)
        src = BANK / it["file"]
        dest = piece / a.dir
        dest.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in NOT_FOR_BROWSER:
            dst = dest / (src.stem + ".jpg")
            from PIL import Image
            with Image.open(src) as im:
                im.convert("RGB").save(dst, "JPEG", quality=92)
        else:
            dst = dest / src.name
            if not dst.exists():                          # an APFS clone: no more disk space, and a separate file
                if subprocess.run(["cp", "-c", str(src), str(dst)], capture_output=True).returncode:
                    shutil.copy2(src, dst)
        use = {"piece": rel(piece), "date": today()}
        if a.at:
            use["at"] = a.at
        it["used_in"] = [u for u in it.get("used_in", []) if (u["piece"], u.get("at")) != (use["piece"], a.at)] + [use]
        cat_save(items)
        write_catalog_md(items)
    text = f"Content bank {it['id']}: {it['what']}" + (f" Moment {a.at}." if a.at else "")
    if it.get("source", "own") != "own":
        text += f" Source: {it['source']}."
    noted = note_use(piece, dst, text)
    print(f"{rel(dst)}")
    print(f"  {text}")
    print("  " + ("Recorded in NOTES.md." if noted else "No NOTES.md in this folder: record the line above yourself."))
    if it.get("source", "own") != "own":
        print(f"  This item is not our own footage. Write its credit in the notes: {it['source']}")
    if len(it["used_in"]) > 1:
        print("  Also used in: " + ", ".join(u["piece"] for u in it["used_in"][:-1]))


def note_use(piece, dst, text):
    """A row in the Footage table of NOTES.md, or a 'Content bank' section if there is no table."""
    notes = piece / "NOTES.md"
    if not notes.exists():
        return False
    try:
        name = str(dst.relative_to(piece / "footage"))
    except ValueError:
        name = str(dst.relative_to(piece))
    lines = notes.read_text().split("\n")
    if any(f"`{name}`" in line for line in lines):
        return True
    start = next((i for i, line in enumerate(lines) if line.strip().lower().startswith("## footage")), None)
    table = []
    if start is not None:
        for i in range(start + 1, len(lines)):
            if lines[i].startswith("## "):
                break
            if lines[i].strip().startswith("|"):
                table.append(i)
    if len(table) >= 2:
        cols = lines[table[0]].count("|") - 1
        row = "| " + " | ".join([f"`{name}`", text] + [""] * max(0, cols - 2)) + " |"
        empty = next((i for i in table[2:] if not lines[i].replace("|", "").strip()), None)
        if empty is not None:
            lines[empty] = row
        else:
            lines.insert(table[-1] + 1, row)
    else:
        if not any(line.strip() == "## Content bank" for line in lines):
            lines += ["", "## Content bank", ""]
        lines.append(f"- `{name}`: {text}")
    notes.write_text("\n".join(lines))
    return True


# ---------------------------------------------------------------- remove: an item goes out of the bank

def removed():
    """The items that `remove` deleted. `file` does not give their numbers to new items."""
    if not REMOVED.exists():
        return []
    return [json.loads(line) for line in REMOVED.read_text().splitlines() if line.strip()]


def cmd_remove(a):
    """Delete items: the media file, the preview, the vectors and the catalogue line. Only the user decides this."""
    ensure_dirs()
    with locked("index", wait=False), locked():      # not during an index run: the run makes vectors for the items
        items = cat_load()
        gone = []
        for i in a.id:                               # an id that is not in the bank stops the command before a change
            it = cat_get(items, i)
            if it not in gone:
                gone.append(it)
        size = sum((BANK / it["file"]).stat().st_size for it in gone if (BANK / it["file"]).exists())
        print(f"{len(gone)} items, {size / 1e6:.0f} MB:")
        for it in gone:
            print(f"  {it['id']}  {it['file']}" + ("" if it.get("source", "own") == "own" else f"   [{it['source']}]"))
            for u in it.get("used_in") or []:
                print(f"        used in {u['piece']}: the copy in that piece stays")
        if not a.yes:
            print("Nothing is deleted. To delete these items: sh tools/bank.sh remove "
                  + " ".join(it["id"] for it in gone) + " --yes")
            return
        ids = {it["id"] for it in gone}
        with REMOVED.open("a") as f:                 # first the record: the numbers stay reserved
            for it in gone:
                rec = {k: it.get(k) for k in ("id", "slug", "kind", "original", "hash", "source", "what", "used_in")}
                f.write(json.dumps(rec | {"removed": today()}, ensure_ascii=False) + "\n")
        left = [it for it in items if it["id"] not in ids]
        cat_save(left)
        write_catalog_md(left)
        if VECTORS.exists():
            con = vec_db()
            for i in ids:
                con.execute("DELETE FROM vec WHERE item=?", (i,))
                con.execute("DELETE FROM done WHERE item=?", (i,))
            con.commit()
        for it in gone:
            for f in (BANK / it["file"], BANK / it["preview"], WORK / f"edit-{it['id']}.json"):
                f.unlink(missing_ok=True)
        near = INDEX / "near-duplicates.txt"
        if near.exists():
            keep = [line for line in near.read_text().splitlines()
                    if not ids & set(re.findall(r"(?:^|~\s+)(\d{4})\s", line))]
            near.write_text("\n".join(keep) + ("\n" if keep else ""))
    print(f"Removed {len(ids)} items. The bank has {len(left)} items. {rel(REMOVED)} keeps the list.")


# ---------------------------------------------------------------- index: the heavy step, for the night

def cmd_reindex(a):
    """Mark items for the next index. This command does no heavy work: the old vectors stay until the index runs."""
    ensure_dirs()
    with locked():
        ids = [cat_get(cat_load(), i)["id"] for i in a.id]
        con = vec_db()
        for i in ids:
            con.execute("DELETE FROM done WHERE item=? AND part='visual'", (i,))
        con.commit()
    print(f"Marked for the next index: {len(ids)} items for picture vectors.")
    print("To make the index (at night, with the charger): sh tools/bank.sh index --until 07:00")


def mem_free_pct():
    if sys.platform.startswith("linux"):
        try:
            meminfo = Path("/proc/meminfo").read_text()
            total = re.search(r"MemTotal:\s+(\d+)", meminfo)
            available = re.search(r"MemAvailable:\s+(\d+)", meminfo)
            if total and available and int(total[1]) > 0:
                return int(int(available[1]) * 100 / int(total[1]))
        except (OSError, ValueError):
            pass
        return None

    m = re.search(r"free percentage:\s*(\d+)%", out(["memory_pressure", "-Q"], check=False))
    return int(m[1]) if m else None


def busy_jobs():
    pat = re.compile(r"\bffmpeg\b|whisperx|openedit|hyperframes|chrome-headless-shell|--headless|next build|"
                     r"\btsc\b|render\.ts|prep\.py|build\.sh|manim|bank\.py index", re.I)
    shells = {"zsh", "bash", "sh", "fish", "login", "tmux", "screen"}
    comm = {}
    for line in out(["ps", "-Ao", "pid=,comm="], check=False).splitlines():
        pid, _, name = line.strip().partition(" ")
        comm[pid] = os.path.basename(name.strip()).lstrip("-")
    found = []
    for line in out(["ps", "-Ao", "pid=,args="], check=False).splitlines():
        pid, _, args = line.strip().partition(" ")
        # A shell is not a heavy job: its command line can contain these words (the job itself is its child).
        if pid == str(os.getpid()) or comm.get(pid) in shells or comm.get(pid) == "ps":
            continue
        if pat.search(args):
            found.append(re.sub(r"\s+", " ", args)[:70])
    return found


def cmd_index(a):
    ensure_dirs()
    start = time.time()
    deadline = start + a.max_minutes * 60
    if a.until:
        h, m = map(int, a.until.split(":"))
        until = dt.datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
        if until <= dt.datetime.now():
            until += dt.timedelta(days=1)
        deadline = min(deadline, until.timestamp())

    def log(msg):
        line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
        print(line, flush=True)
        with open(INDEX / "index.log", "a") as f:
            f.write(line + "\n")

    def stop_reason(n):
        if time.time() > deadline:
            return "the time limit"
        if n % 10 == 0:
            free = mem_free_pct()
            if free is not None and free < MIN_MEMORY_PCT / 2:
                return f"only {free}% of the memory is free"
        return None

    with locked("index", wait=False):
        con = vec_db()
        items = cat_load()
        old = con.execute("SELECT v FROM meta WHERE k='model'").fetchone()
        rebuild = a.rebuild or bool(old and old[0] != MODEL)   # vectors of two models do not go together
        visual, desc = index_todo(items, con)
        if rebuild:
            visual, desc = list(items), list(items)
        waits = len(raw_files()[0])
        if waits:                                   # the index reads only filed items, not raw/
            print(f"NOTE: {waits} files wait in {rel(RAW)}/. The index does not read them. "
                  "First tell the agent to process the content bank (scan, describe, file).")
        if not (visual or desc):
            print("The index is complete for the filed items. There is no work.")
            return
        problems = []
        if sys.platform == "darwin":
            if shutil.which("pmset") and "AC Power" not in out(["pmset", "-g", "batt"], check=False):
                problems.append("The Mac is on battery. Connect the charger.")
        elif sys.platform.startswith("linux"):
            power_supplies = Path("/sys/class/power_supply")
            if power_supplies.exists():
                supplies = list(power_supplies.iterdir())
                has_battery = any(
                    (p / "type").exists() and (p / "type").read_text().strip() == "Battery"
                    for p in supplies
                )
                external_power = any(
                    (p / "type").exists()
                    and (p / "type").read_text().strip() in ("Mains", "USB", "USB_C", "Wireless")
                    and (p / "online").exists()
                    and (p / "online").read_text().strip() == "1"
                    for p in supplies
                )
                if has_battery and not external_power:
                    problems.append("The system is on battery. Connect the charger.")
        free = mem_free_pct()
        if free is not None and free < MIN_MEMORY_PCT:
            problems.append(f"Only {free}% of the memory is free (minimum {MIN_MEMORY_PCT}%). Close some apps.")
        busy = busy_jobs()
        if busy:
            problems.append("Heavy jobs are in progress: " + " | ".join(busy[:4]))
        if problems and not a.force:
            print("The index did not start:")
            for p in problems:
                print(f"  - {p}")
            print("Run it again later, or add --force to start it nevertheless.")
            raise SystemExit(2)
        if rebuild:                                                   # only after the guards pass
            con.executescript("DELETE FROM vec; DELETE FROM done;")
            con.commit()
            print("The old vectors are deleted. This run makes all of them again.")
        os.nice(15)                                                   # other programs get the processor first
        if shutil.which("caffeinate"):                                # the Mac stays awake until this run ends
            subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        log(f"index start: {len(visual)} items for picture vectors, {len(desc)} descriptions; "
            f"stop at {dt.datetime.fromtimestamp(deadline):%H:%M}")
        con.execute("INSERT OR REPLACE INTO meta VALUES ('model', ?)", (MODEL,))
        con.commit()
        why = None

        # 1. picture vectors: one for each photo, one for each 4 s window of a video
        if visual and not why:
            import torch
            from PIL import Image
            torch.set_num_threads(a.threads)
            model = load_model(vision=True)
            for n, it in enumerate(visual, 1):
                why = stop_reason(n)
                if why:
                    break
                t = time.time()
                try:
                    if it["kind"] == "photo":
                        im = Image.open(BANK / it["preview"]).convert("RGB")
                        rows = [(0.0, 0.0, model.encode([im], normalize_embeddings=True, show_progress_bar=False)[0])]
                    else:
                        rows = video_windows(model, BANK / it["file"], it["duration"])
                except Exception as e:
                    log(f"  {it['id']} FAILED: {e}")
                    continue
                con.execute("DELETE FROM vec WHERE item=? AND part='visual'", (it["id"],))
                con.executemany("INSERT INTO vec VALUES (?, 'visual', ?, ?, ?)",
                                [(it["id"], t0, t1, v.astype("float32").tobytes()) for t0, t1, v in rows])
                con.execute("INSERT OR REPLACE INTO done VALUES (?, 'visual', ?)", (it["id"], it["hash"]))
                con.commit()
                log(f"  picture {n}/{len(visual)}  {it['id']} {it['slug']}: {len(rows)} vectors, {time.time() - t:.1f} s")
                if torch.backends.mps.is_available():
                    torch.mps.empty_cache()                       # give the picture memory back after each item
            model = None
            free_memory()

        # 2. the vector of each description (text part of the model only)
        if desc and not why:
            model = load_model(vision=False)
            for n in range(0, len(desc), 16):
                why = stop_reason(0)
                if why:
                    break
                group = desc[n:n + 16]
                texts = [desc_text(it) for it in group]
                vecs = model.encode([f"title: {it['slug'].replace('-', ' ')} | text: {t}" for it, t in zip(group, texts)],
                                    normalize_embeddings=True, show_progress_bar=False)
                for it, t, v in zip(group, texts, vecs):
                    con.execute("DELETE FROM vec WHERE item=? AND part='desc'", (it["id"],))
                    con.execute("INSERT INTO vec VALUES (?, 'desc', 0, 0, ?)", (it["id"], v.astype("float32").tobytes()))
                    con.execute("INSERT OR REPLACE INTO done VALUES (?, 'desc', ?)", (it["id"], sig(t)))
                con.commit()
            log(f"  descriptions: {len(desc)} vectors")
            model = None
            free_memory()

        ids = {it["id"] for it in items}                      # the vectors of items that left the catalogue go
        gone = [r[0] for r in con.execute("SELECT DISTINCT item FROM vec") if r[0] not in ids]
        for g in gone:
            con.execute("DELETE FROM vec WHERE item=?", (g,))
            con.execute("DELETE FROM done WHERE item=?", (g,))
        con.commit()
        near_duplicates(con, {it["id"]: it for it in items}, log)
        left = index_todo(items, con)
        log(f"index end after {(time.time() - start) / 60:.1f} min"
            + (f" (stopped: {why})" if why else "")
            + f"; left: {len(left[0])} picture, {len(left[1])} descriptions")


def video_windows(model, path, dur):
    """One vector for each window of WINDOW frames, at 1 frame for each second (fewer for a clip of more than 10 min)."""
    from PIL import Image
    fps = min(1.0, 600 / dur) if dur > 0 else 1.0
    with tempfile.TemporaryDirectory() as td:
        ffmpeg_hw(["-i", str(path), "-an", "-vf",
                   f"fps={fps:.5f},scale='if(gt(iw,ih),640,-2)':'if(gt(iw,ih),-2,640)'", "-q:v", "4",
                   f"{td}/%05d.jpg"], lambda: any(Path(td).glob("*.jpg")))
        files = sorted(Path(td).glob("*.jpg"))
        if not files:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-frames:v", "1", "-vf",
                            "scale='if(gt(iw,ih),640,-2)':'if(gt(iw,ih),-2,640)'", f"{td}/00001.jpg"],
                           capture_output=True)
            files = sorted(Path(td).glob("*.jpg"))
        frames = [Image.open(f).convert("RGB") for f in files]
    if not frames:
        raise ValueError("ffmpeg gave no frame")
    groups = [frames[i:i + WINDOW] for i in range(0, len(frames), WINDOW)]
    if len(groups) > 1 and len(groups[-1]) < 2:
        last = groups.pop()                      # one frame alone is not a window: add it to the window before it
        groups[-1] = groups[-1] + last
    spans, pos = [], 0
    for g in groups:
        spans.append((pos / fps, min(dur, (pos + len(g)) / fps) if dur else (pos + len(g)) / fps))
        pos += len(g)
    vecs = [None] * len(groups)
    for size in sorted({len(g) for g in groups}):            # windows of the same length go through together
        idx = [i for i, g in enumerate(groups) if len(g) == size]
        if size == 1:
            enc = model.encode([groups[i][0] for i in idx], normalize_embeddings=True, show_progress_bar=False,
                               batch_size=1)
        else:
            meta = {"fps": 1.0, "total_num_frames": size, "duration": float(size), "frames_indices": list(range(size))}
            enc = model.encode([{"array": groups[i], "video_metadata": dict(meta)} for i in idx],
                               normalize_embeddings=True, show_progress_bar=False, batch_size=1)
        for i, v in zip(idx, enc):
            vecs[i] = v
    return [(t0, t1, v) for (t0, t1), v in zip(spans, vecs)]


def near_duplicates(con, by_id, log):
    """Items that look almost the same (a burst, the same photo from two phones). A report only: no file moves."""
    import numpy as np
    rows = con.execute("SELECT item, v FROM vec WHERE part='visual'").fetchall()
    mean = {}
    for item, v in rows:
        mean.setdefault(item, []).append(np.frombuffer(v, dtype=np.float32))
    ids = sorted(i for i in mean if i in by_id)
    if len(ids) < 2:
        return
    mat = np.vstack([np.mean(mean[i], axis=0) for i in ids])
    mat /= np.linalg.norm(mat, axis=1, keepdims=True)
    sims = mat @ mat.T
    pairs = [(ids[i], ids[j], float(sims[i, j])) for i in range(len(ids)) for j in range(i + 1, len(ids))
             if sims[i, j] >= 0.93 and by_id[ids[i]]["kind"] == by_id[ids[j]]["kind"]]
    lines = [f"{a} {by_id[a]['slug']}  ~  {b} {by_id[b]['slug']}  ({s:.2f})" for a, b, s in sorted(pairs, key=lambda p: -p[2])]
    (INDEX / "near-duplicates.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
    if lines:
        log(f"  {len(lines)} pairs look almost the same: {rel(INDEX / 'near-duplicates.txt')}")


# ---------------------------------------------------------------- setup

def cmd_setup(a):
    ensure_dirs()
    from huggingface_hub import snapshot_download
    p = Path(snapshot_download(MODEL))
    size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    print(f"  {MODEL}: {size / 1e9:.2f} GB in {p}")
    for f, text in ((CATALOG, ""),):
        if not f.exists():
            f.write_text(text)
    if not CATALOG_MD.exists():
        write_catalog_md(cat_load())
    print(f"The content bank tool is ready: {rel(BANK)}")


def main():
    ap = argparse.ArgumentParser(prog="sh tools/bank.sh", description="The content bank: our library of B-roll.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("setup", "status", "scan", "file", "catalog"):
        sub.add_parser(name)
    for name in ("show", "edit"):
        sub.add_parser(name).add_argument("id")
    p = sub.add_parser("find")
    p.add_argument("query", nargs="*", help="one or more queries; each query gets its own list")
    p.add_argument("--like", help="an item id, or the path of a picture: find items that look like it")
    p.add_argument("--kind", choices=["video", "photo"])
    p.add_argument("--shape", choices=["vertical", "horizontal", "square"])
    p.add_argument("--min", type=float, help="shortest clip, in seconds")
    p.add_argument("--max", type=float, help="longest clip, in seconds")
    p.add_argument("--quality", type=int, default=1, help="lowest quality (1 to 5)")
    p.add_argument("--unused", action="store_true", help="only items that no piece used")
    p.add_argument("--top", type=int, default=8)
    p.add_argument("--words", action="store_true", help="word search only: does not load the AI model")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("use")
    p.add_argument("id")
    p.add_argument("piece", help="channels/<channel>/<piece>, or another folder")
    p.add_argument("--at", help="the moment you plan to use, such as 0:02-0:09")
    p.add_argument("--dir", default="footage/bank", help="the folder in the piece (default footage/bank)")
    p = sub.add_parser("remove")
    p.add_argument("id", nargs="+", help="one or more item ids")
    p.add_argument("--yes", action="store_true", help="delete the items; without it, the command only lists them")
    p = sub.add_parser("reindex")
    p.add_argument("id", nargs="+", help="one or more item ids")
    p = sub.add_parser("index")
    p.add_argument("--until", help="stop at this time, such as 07:00")
    p.add_argument("--max-minutes", type=float, default=480)
    p.add_argument("--threads", type=int, default=4, help="processor threads for the model")
    p.add_argument("--force", action="store_true", help="start on battery, with low memory, or with other heavy jobs")
    p.add_argument("--rebuild", action="store_true", help="delete all the vectors and make them again")
    a = ap.parse_args()
    if a.cmd != "setup":
        os.environ["HF_HUB_OFFLINE"] = "1"      # after setup, no command uses the internet
        os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
        os.environ["HF_HUB_VERBOSITY"] = "error"
        os.environ["TRANSFORMERS_VERBOSITY"] = "error"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
