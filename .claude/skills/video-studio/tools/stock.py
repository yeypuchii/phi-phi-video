# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Real footage from reusable sources, with the license checked and recorded.

    uv run stock.py search "<query>" [--source youtube|archive] [--n 8] [--max-min 30]
    uv run stock.py get <project> <url> --in 12.5 --out 18 --as <name> [--license "..." --note "..."]
    uv run stock.py credits <project>

search   YouTube with its Creative Commons filter (every YouTube CC upload is
         CC BY 3.0: commercial use allowed, attribution required), or the
         Internet Archive restricted to CC / public-domain items (the Prelinger
         archive is public domain). Prints id, length, max height, license, title.
get      Re-reads the license from the source, refuses anything that is not CC BY,
         CC BY-SA, CC0 or public domain (NC and ND are refused: every video may
         become an ad), downloads only the [in, out] section at <=1080p, and appends
         the attribution to <project>/stock/LICENSES.md. --license/--note override
         the check for a source yt-dlp cannot read a license from (a Wikimedia
         Commons file, say), and the note says where you verified it.
credits  The attribution block for the video's description.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import die, log, project_dir, run  # noqa: E402

YTDLP = shutil.which("yt-dlp") or die("yt-dlp missing: brew install yt-dlp")
YT_CC_FILTER = "EgIwAQ%3D%3D"  # YouTube search "Creative Commons" filter
OK = re.compile(r"creativecommons\.org/(licenses/(by|by-sa)/|publicdomain/)|creative commons attribution|public domain|cc0", re.I)
REFUSE = re.compile(r"(^|[/ -])(nc|nd)([/ -]|$)|noncommercial|non-commercial|noderiv", re.I)


def ytdlp_json(url: str, flat: bool = False) -> dict:
    args = [YTDLP, "-J", "--no-warnings"]
    if flat:
        args.append("--flat-playlist")
    return json.loads(run(args + [url]).stdout)


def search_youtube(q: str, n: int, max_min: float) -> list[dict]:
    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(q)}&sp={YT_CC_FILTER}"
    entries = (ytdlp_json(url, flat=True).get("entries") or [])[: n * 2]
    out = []
    for e in entries:
        if e.get("duration") and e["duration"] > max_min * 60:
            continue
        info = ytdlp_json(f"https://www.youtube.com/watch?v={e['id']}")
        out.append({
            "url": info["webpage_url"], "dur": info.get("duration"), "title": info.get("title", ""),
            "by": info.get("channel") or info.get("uploader"), "license": info.get("license") or "?",
            "h": max((f.get("height") or 0) for f in info.get("formats", [])),
        })
        if len(out) >= n:
            break
    return out


def search_archive(q: str, n: int) -> list[dict]:
    query = f"({q}) AND mediatype:movies AND (licenseurl:*creativecommons* OR licenseurl:*publicdomain* OR collection:prelinger)"
    r = httpx.get("https://archive.org/advancedsearch.php", timeout=30, params={
        "q": query, "fl[]": ["identifier", "title", "licenseurl", "year", "creator"], "rows": n, "output": "json"})
    r.raise_for_status()
    out = []
    for d in r.json()["response"]["docs"]:
        out.append({"url": f"https://archive.org/details/{d['identifier']}", "dur": None,
                    "title": f"{d.get('title', '')} ({d.get('year', '?')})", "by": d.get("creator") or "Internet Archive",
                    "license": d.get("licenseurl") or ("public domain (Prelinger)"), "h": None})
    return out


def license_of(url: str, info: dict) -> str:
    if "archive.org/details/" in url:
        ident = url.rstrip("/").split("/details/")[1].split("/")[0]
        meta = httpx.get(f"https://archive.org/metadata/{ident}", timeout=30).json().get("metadata", {})
        cols = meta.get("collection") or []
        cols = cols if isinstance(cols, list) else [cols]
        return meta.get("licenseurl") or ("public domain (Prelinger archive)" if "prelinger" in cols else "")
    return info.get("license") or ""


def cmd_search(a) -> None:
    rows = search_archive(a.query, a.n) if a.source == "archive" else search_youtube(a.query, a.n, a.max_min)
    for r in rows:
        dur = f"{int(r['dur'] // 60)}:{int(r['dur'] % 60):02d}" if r["dur"] else "  ?  "
        print(f"{dur:>6}  {str(r['h'] or '?'):>4}p  {r['license'][:48]:<48}  {r['title'][:70]}\n        {r['url']}  by {r['by']}")


def cmd_get(a) -> None:
    d = project_dir(a.project)
    (d / "stock").mkdir(parents=True, exist_ok=True)
    info = ytdlp_json(a.url)
    lic = a.license or license_of(a.url, info)
    if a.license and not a.note:
        die("--license needs --note saying where you verified it")
    if not lic or not OK.search(lic) or REFUSE.search(lic):
        die(f"license {lic!r} is not CC BY / BY-SA / CC0 / public domain; not downloading. "
            "Pick another clip, or verify by hand and pass --license + --note.")
    out = d / "stock" / f"{a.name}.mp4"
    if out.exists():
        die(f"{out} exists; pick another --as name")
    run([YTDLP, "--no-warnings", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
         "--merge-output-format", "mp4", "--download-sections", f"*{a.t_in}-{a.t_out}",
         "--force-keyframes-at-cuts", "-o", str(out), a.url], quiet=False)
    title = info.get("title", a.url)
    by = info.get("channel") or info.get("uploader") or info.get("creator") or "unknown"
    line = (f"- `{out.name}`: \"{title}\" by {by}, {a.url} (from {a.t_in}s to {a.t_out}s). "
            f"License: {lic}.{' Verified: ' + a.note if a.note else ''}\n")
    lf = d / "stock" / "LICENSES.md"
    if not lf.exists():
        lf.write_text("# Stock footage licenses\n\nOne row per clip; `stock.py credits` turns this into the description block.\n\n")
    with open(lf, "a") as f:
        f.write(line)
    log(f"saved {out} and recorded its license")


def cmd_credits(a) -> None:
    lf = project_dir(a.project) / "stock" / "LICENSES.md"
    if not lf.exists():
        print("(no stock footage)")
        return
    print("Footage used under license:")
    for m in re.finditer(r'^- `[^`]+`: "(.*)" by (.*?), (\S+) \(from .*?\)\. License: (.*?)\.(?: Verified|$)', lf.read_text(), re.M):
        print(f"\"{m[1]}\" by {m[2]} ({m[3]}), {m[4]}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--source", choices=["youtube", "archive"], default="youtube")
    s.add_argument("--n", type=int, default=8)
    s.add_argument("--max-min", type=float, default=30)
    g = sub.add_parser("get")
    g.add_argument("project")
    g.add_argument("url")
    g.add_argument("--in", dest="t_in", type=float, required=True)
    g.add_argument("--out", dest="t_out", type=float, required=True)
    g.add_argument("--as", dest="name", required=True)
    g.add_argument("--license")
    g.add_argument("--note")
    c = sub.add_parser("credits")
    c.add_argument("project")
    a = p.parse_args()
    {"search": cmd_search, "get": cmd_get, "credits": cmd_credits}[a.cmd](a)


if __name__ == "__main__":
    main()
