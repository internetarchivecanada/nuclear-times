# Nuclear Times Explorer

Read and search *Nuclear Times*, the magazine of the movement to stop the nuclear arms race, 1982 to 1990,
from the scans in the [Nuclear Times collection](https://archive.org/details/nuclear-times) at the Internet
Archive. Browse by issue, topic, category, writer and person covered.

The collection holds 54 items: 50 issues, second scans of three of them (linked from their issue pages and
from the Issues page), and the 1992 anthology, which has its own page (`book.html`).

Live: <https://internetarchivecanada.github.io/nuclear-times/> (GitHub Pages; "serverless").
Tile: Wayback Machine Labs, <https://wayback-labs.sf.archive.org/>.

## How it was built

```sh
python3 build/harvest.py   # archive.org: item list, metadata, page text (djvu.xml) into raw/, covers, small covers
python3 build/build.py     # data/ + raw/ -> docs/ (the published site)
```

- `data/items.json`: one record per item in the collection.
- `data/articles/<item>.json`: for each issue, the articles (title, byline, department, category, topics,
  people, starting page, one-sentence summary) and the staff box. **Claude, an AI model, compiled these by
  reading the OCR text in December 2026.** They can contain mistakes; correct them here and rebuild.
- `data/aliases.tsv`: variant spelling of a name, tab, the name to use.
- `data/inventory.json`: issues not in the collection, the evidence for each. It drives the Missing issues page.
- `data/book.json`: the one book in the collection, *Between Fear & Hope* (1992), an anthology of the magazine.
  Each of its 52 pieces is tied to the article it reprints (item, page, title), so it is not indexed twice.
  Nine pieces come from issues that are not in the collection; those carry full article records here and are
  in the article index, opening in the book's scan.
- `docs/data/words/`: which words appear on which page, for the page search. The magazine's text is not
  copied into this repository (`raw/` is ignored).

**Design.** The look borrows from the magazine: the boxed nameplate with its letterspaced band (1982 to 1986),
the pastel teaser column of the 1984 and 1985 covers, the slash-separated cover lines of 1987 to 1989, and the
thick-and-thin rules of the inside pages. It is drawn in CSS (`docs/assets/style.css`) with fonts already on the
reader's device: no web fonts, and no artwork from the magazine other than the cover scans.

Python standard library only. The site is plain HTML, CSS and JavaScript with no server
and no third-party scripts. Pages are published from `main`, folder `/docs`.

Built by Claude (Anthropic), working in Claude Code at the direction of Mark Graham (Internet Archive).

## Run it on your Mac

```sh
python3 -m http.server -d docs 8765
```

Then open <http://localhost:8765/>.
