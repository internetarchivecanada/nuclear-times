#!/usr/bin/env python3
"""Fetch the collection listing, item metadata, page text and covers from archive.org.

Writes raw/ (not committed), data/items.json and docs/img/covers/. Standard library only,
except that covers are resized with Pillow. Run:  python3 build/harvest.py
"""
import concurrent.futures as cf
import io
import json
import pathlib
import time
import urllib.parse
import urllib.request

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
UA = {"User-Agent": "nuclear-times-explorer-build"}


def get(url, tries=5):
    if not url.startswith("https://"):
        raise ValueError("refusing non-https URL")
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:  # nosec B310
                return r.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def item(doc):
    ident = doc["identifier"]
    meta = json.loads(get(f"https://archive.org/metadata/{ident}"))
    name = next(f["name"] for f in meta["files"] if f["name"].endswith("_djvu.xml"))
    path = RAW / f"{ident}.xml"
    if not path.exists():
        path.write_bytes(get(f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"))
    cover = ROOT / "docs/img/covers" / f"{ident}.jpg"
    if not cover.exists():
        img = Image.open(io.BytesIO(get(f"https://archive.org/download/{ident}/page/cover_w400.jpg")))
        img.convert("RGB").resize((300, round(300 * img.height / img.width))).save(cover, quality=78, optimize=True)
    with Image.open(cover) as img:
        height = img.height
    return {"id": ident, "title": doc["title"], "date": doc.get("date", "")[:10],
            "volume": doc.get("volume", ""), "issue": doc.get("issue", ""), "cover_h": height}


def main():
    RAW.mkdir(exist_ok=True)
    (ROOT / "docs/img/covers").mkdir(parents=True, exist_ok=True)
    query = urllib.parse.urlencode([("q", "collection:nuclear-times"), ("fl[]", "identifier"), ("fl[]", "title"),
                                    ("fl[]", "date"), ("fl[]", "volume"), ("fl[]", "issue"),
                                    ("sort[]", "date asc"), ("rows", "500"), ("output", "json")])
    docs = json.loads(get(f"https://archive.org/advancedsearch.php?{query}"))["response"]["docs"]
    with cf.ThreadPoolExecutor(4) as pool:
        items = list(pool.map(item, docs))
    (ROOT / "data/items.json").write_text(json.dumps(items, indent=1) + "\n")
    print(f"{len(items)} items")


if __name__ == "__main__":
    main()
