#!/usr/bin/env python3
"""Fetch the collection listing, item metadata, page text and covers from archive.org.

Writes raw/ (not committed), data/items.json, docs/img/covers/ and docs/img/thumbs/. Standard library only. Run:  python3 build/harvest.py
"""
import concurrent.futures as cf
import json
import pathlib
import time
import urllib.parse
import urllib.request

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


def jpeg_height(data):
    """The height recorded in a JPEG's start-of-frame segment."""
    at = 2
    while at + 9 < len(data) and data[at] == 0xFF:
        marker = data[at + 1]
        if 0xC0 <= marker <= 0xC3:
            return int.from_bytes(data[at + 5:at + 7], "big")
        at += 2 + int.from_bytes(data[at + 2:at + 4], "big")
    raise ValueError("not a JPEG we understand")


def item(doc):
    ident = doc["identifier"]
    meta = json.loads(get(f"https://archive.org/metadata/{ident}"))
    name = next(f["name"] for f in meta["files"] if f["name"].endswith("_djvu.xml"))
    path = RAW / f"{ident}.xml"
    if not path.exists():
        path.write_bytes(get(f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"))
    cover = ROOT / "docs/img/covers" / f"{ident}.jpg"
    if not cover.exists():
        cover.write_bytes(get(f"https://archive.org/download/{ident}/page/cover_w300.jpg"))
    thumb = ROOT / "docs/img/thumbs" / f"{ident}.jpg"  # small, for the front page's issue index
    if not thumb.exists():
        thumb.write_bytes(get(f"https://archive.org/download/{ident}/page/cover_w72.jpg"))
    height = jpeg_height(cover.read_bytes())
    return {"id": ident, "title": doc["title"], "date": doc.get("date", "")[:10],
            "volume": doc.get("volume", ""), "issue": doc.get("issue", ""), "cover_h": height}


def main():
    RAW.mkdir(exist_ok=True)
    (ROOT / "docs/img/covers").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/img/thumbs").mkdir(parents=True, exist_ok=True)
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
