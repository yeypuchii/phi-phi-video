"""Download Wikimedia Commons files (video, audio, pictures) into a piece's footage/ and record their licences.

Run:  python3 -I tools/fetch_commons.py channels/<channel>/<piece> "File:Name.webm" [...]
Files already in footage/ are skipped. Each file's title, page, licence and author go to footage/credits.json;
copy the credit line into NOTES.md and the post caption. For one licensed still, `openedit stills save` also works.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "phi-phi-video/0.1 (https://github.com/yeypuchii/phi-phi-video)"}


def api(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    for attempt in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA)))
        except Exception:
            time.sleep(3 * (attempt + 1))
    raise SystemExit("Commons API did not answer")


def strip(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def main(piece, titles):
    src = os.path.join(piece, "footage")
    credits_path = os.path.join(src, "credits.json")
    os.makedirs(src, exist_ok=True)
    credits = json.load(open(credits_path)) if os.path.exists(credits_path) else {}
    for title in titles:
        page = next(iter(api({"action": "query", "titles": title, "prop": "imageinfo",
                              "iiprop": "url|extmetadata"})["query"]["pages"].values()))
        if "imageinfo" not in page:
            print("not found", title)
            continue
        info = page["imageinfo"][0]
        meta = info.get("extmetadata", {})
        name = title.split(":", 1)[1].replace(" ", "_")
        dest = os.path.join(src, name)
        if not os.path.exists(dest):
            for attempt in range(5):
                try:
                    with urllib.request.urlopen(urllib.request.Request(info["url"], headers=UA)) as r, \
                            open(dest + ".part", "wb") as f:
                        f.write(r.read())
                    os.rename(dest + ".part", dest)
                    break
                except Exception as e:
                    print("  retry", name, e)
                    time.sleep(5 * (attempt + 1))
        credits[name] = {"title": title, "page": info.get("descriptionurl"),
                         "licence": meta.get("LicenseShortName", {}).get("value"),
                         "author": strip(meta.get("Artist", {}).get("value"))}
        print("ok", name, credits[name]["licence"], credits[name]["author"])
        time.sleep(1)
    json.dump(credits, open(credits_path, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) < 3 or not os.path.isdir(sys.argv[1]):
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
