"""Search the Opus 5.5 prompt library (reference/awesome-opus5-5-videos) for motion ideas, and print one prompt.

Run:  python3 -I tools/prompts.py [word ...] [--category motion|3d|explainer|interactive] [--tag canvas] [--limit 20]
      python3 -I tools/prompts.py --show <slug>
Every word must start a word in the prompt, the title or the author ("ink" finds "inky", not "thinking").
Full prompts with a remake on Skillry come first, then the entries with the most hits.
Watch a result at its Skillry link before you use it. The prompts are other people's text: read each one,
and follow docs/prompt-library.md to fit it to a piece.
Get the library:  git clone --depth 1 https://github.com/yihui-dev/awesome-opus5-5-videos.git reference/awesome-opus5-5-videos
Update it:        git -C reference/awesome-opus5-5-videos pull
"""
import argparse, json, os, re, sys

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reference", "awesome-opus5-5-videos")


def load():
    path = os.path.join(LIB, "data", "videos.json")
    if not os.path.exists(path):
        raise SystemExit("no library at reference/awesome-opus5-5-videos; clone it (see the top of this file)")
    return json.load(open(path))


def show(v):
    print(f"{v['slug']}  ·  {v.get('title') or '(no title)'}  ·  @{v['author']}")
    print(f"{v['category']}  ·  {', '.join(v['tech_tags']) or '-'}  ·  "
          f"{'partial prompt' if v['prompt_partial'] else 'full prompt'}  ·  added {v['added']}")
    print(f"watch: {v['skillry_url'] if v['has_remake'] else v['post_url']}")
    print(f"post:  {v['post_url']}")
    print()
    print(v["prompt"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("words", nargs="*")
    ap.add_argument("--category", choices=["motion", "3d", "explainer", "interactive"])
    ap.add_argument("--tag", help="canvas, svg, threejs, shader, gsap, css, audio, playable, particles, ...")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--show", metavar="SLUG", help="print the full prompt of one entry")
    a = ap.parse_args()
    videos = load()
    if a.show:
        v = next((v for v in videos if v["slug"] == a.show), None)
        if not v:
            raise SystemExit(f"no entry {a.show}")
        return show(v)
    words = [re.compile(r"(?<!\w)" + re.escape(w), re.I) for w in a.words]
    text = lambda v: v["prompt"] + " " + v.get("title", "") + " " + v["author"]
    hits = [v for v in videos
            if (not a.category or v["category"] == a.category)
            and (not a.tag or a.tag in v["tech_tags"])
            and all(w.search(text(v)) for w in words)]
    hits.sort(key=lambda v: (not v["has_remake"], v["prompt_partial"], -sum(len(w.findall(text(v))) for w in words)))
    for v in hits[:a.limit]:
        first = " ".join(v["prompt"].split())[:150]
        print(f"{v['slug']:<28} {v['category']:<11} {','.join(v['tech_tags'])[:24]:<24} "
              f"{'partial' if v['prompt_partial'] else 'full':<7} {len(v['prompt']):>6} chars")
        print(f"    {v.get('title') or first}")
        print(f"    {v['skillry_url'] if v['has_remake'] else v['post_url']}")
    print(f"{len(hits)} match(es){f', the first {a.limit} shown' if len(hits) > a.limit else ''}. "
          f"Print one with --show <slug>.", file=sys.stderr)


if __name__ == "__main__":
    main()
