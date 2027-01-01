#!/usr/bin/env python3
"""Generate the static site in docs/ from data/ (and raw/ for the page-text search).

    python3 build/build.py

data/items.json        one record per archive.org item (build/harvest.py)
data/articles/*.json   one record per indexed issue: articles, masthead
data/book.json         the 1992 anthology in the collection: its pieces, and where each was first printed
data/aliases.tsv       variant name <tab> name to use
"""
import csv
import datetime
import html
import json
import pathlib
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET  # nosec B405 - parses archive.org OCR files we downloaded
import zoneinfo
from collections import Counter, defaultdict
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://internetarchivecanada.github.io/nuclear-times/"
TITLE = "Nuclear Times Explorer"
DESC = ("Read and search Nuclear Times, the magazine of the movement to stop the nuclear arms race, "
        "1982 to 1990. Browse by topic, category and writer.")
# Set only after the accessibility checker passes, e.g. "Meets WCAG 2.2 Level AA ..., checked <date> ..."
A11Y_FILE = ROOT / "data/accessibility.txt"
# what is known about issues that are not in the collection
INVENTORY = json.loads((ROOT / "data/inventory.json").read_text())

BOOK = "betweenfearhoped0000unse"
# second scans of an issue already in the list: extra item -> item shown
DUPLICATES = {
    "nuclear-times-june-1984": "nucleartimes02unse_2",
    "nucleartimecitiz00unse": "nucleartimes05unse_0",
    "nuclear-times-july-august-1987": "nucleartimes05unse_3",
}
CATEGORIES = ["Features", "National News", "International News", "Movement & Organizing", "Interviews",
              "Opinion & Commentary", "Media", "Arts & Culture", "Books & Reviews",
              "Resources & Calendar", "Letters", "Editor's Notes"]
MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
STOP = set("""the and for that with this are was were from have has had not but they their them its his her
she him you your our out all one can will would could should what when who which there been being more
than then into over also some such only other about after before because between through during where
these those how any may might must very just like even most much many well here each""".split())

def E(s):
    return html.escape(str(s), quote=True)


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text.replace("'", "")).strip("-") or "x"


def plural(n, word, many=None):
    return f"{n:,} {word if n == 1 else many or word + 's'}"


def surname(name):
    parts = [p for p in re.sub(r",? (Jr\.?|Sr\.?|III|II|IV)$", "", name).split() if p]
    return (parts[-1] if parts else name).lower(), name.lower()


# ---------------------------------------------------------------- data
def load():
    items = {i["id"]: i for i in json.loads((ROOT / "data/items.json").read_text())}
    aliases = {}
    path = ROOT / "data/aliases.tsv"
    if path.exists():
        for line in path.read_text().splitlines():
            if line and not line.startswith("#"):
                old, new = line.split("\t")
                aliases[old] = new

    def name(n):
        return aliases.get(n.strip(), n.strip())

    # harvested values go into file names and addresses: stop on anything unexpected
    for ident, it in items.items():
        if not (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", ident) and re.fullmatch(r"\d{4}-\d\d-\d\d", it["date"])
                and re.fullmatch(r"\d*", it["volume"]) and re.fullmatch(r"\d*", it["issue"])
                and isinstance(it["cover_h"], int)):
            raise SystemExit(f"unexpected item record: {it}")

    issues, articles, staff = [], [], defaultdict(list)

    def record(a, issue):
        if a["category"] not in CATEGORIES:
            raise SystemExit(f"{issue['id']}: unknown category {a['category']!r}")
        art = {"title": a["title"].strip(), "authors": [name(x) for x in a.get("authors", []) if x.strip()],
               "department": a.get("department", "").strip(), "category": a["category"],
               "leaf": int(a["leaf"]), "topics": a.get("topics", []), "summary": a.get("summary", ""),
               "people": [name(x) for x in a.get("people", []) if x.strip()], "issue": issue,
               "mentions": [name(x) for x in a.get("mentions", []) if x.strip()]}
        art["authors"] = list(dict.fromkeys(art["authors"]))
        art["people"] = list(dict.fromkeys(art["people"]))
        art["mentions"] = [x for x in dict.fromkeys(art["mentions"]) if x not in art["people"] + art["authors"]]
        issue["articles"].append(art)
        articles.append(art)
        return art

    for ident, it in sorted(items.items(), key=lambda kv: (kv[1]["date"], kv[0])):
        if ident == BOOK or ident in DUPLICATES:
            continue
        rec = json.loads((ROOT / "data/articles" / f"{ident}.json").read_text())
        year, month = int(it["date"][:4]), int(it["date"][5:7])
        issue = dict(it, year=year, label=f"{MONTHS[month]} {year}", cover=rec.get("cover", ""),
                     about=rec.get("about", ""), slug=f"{it['date'][:7]}-v{it['volume']}n{it['issue']}",
                     scans=[d for d, k in DUPLICATES.items() if k == ident], articles=[], masthead=[])
        for a in rec["articles"]:
            record(a, issue)
        issue["articles"].sort(key=lambda a: a["leaf"])
        for m in rec.get("masthead", []):
            entry = (name(m["name"]), m.get("role", "").strip())
            issue["masthead"].append(entry)
            staff[entry[0]].append((issue, entry[1]))
        issues.append(issue)

    # The anthology. A piece reprinted from an issue in the collection is tied to that issue's record, not
    # indexed twice. A piece from an issue that is not in the collection is indexed here, from the book.
    book = json.loads((ROOT / "data/book.json").read_text())
    by_id, lost, seen = {i["id"]: i for i in issues}, {}, set()
    if book["item"] != BOOK:
        raise SystemExit("data/book.json is not about the book in the collection")
    for chapter in book["chapters"]:
        for p in chapter["pieces"]:
            p["leaf"] = int(p["leaf"])
            if p["leaf"] in seen:
                raise SystemExit(f"data/book.json: two pieces start on leaf {p['leaf']}")
            seen.add(p["leaf"])
            if "from" in p:
                p["first"] = []
                for f in p["from"]:
                    issue, art = by_id[f["item"]], None
                    if "title" in f:
                        art = next((a for a in issue["articles"]
                                    if a["leaf"] == int(f["leaf"]) and a["title"] == f["title"]), None)
                        if art is None:
                            raise SystemExit(f"data/book.json: no article {f['title']!r} at {f['leaf']} in {f['item']}")
                        art["book"] = p["leaf"]
                    p["first"].append((issue, int(f["leaf"]), art))
                continue
            if not re.fullmatch(r"\d{4}-\d\d", p["sort"]):
                raise SystemExit(f"data/book.json: unexpected sort date {p['sort']!r}")
            issue = lost.setdefault(p["date"], {
                "id": BOOK, "lost": True, "when": p["date"], "date": p["sort"] + "-01", "year": int(p["sort"][:4]),
                "label": f"{p['date']} (in the 1992 anthology)", "slug": "", "articles": []})
            p["art"] = record(p, issue)
    book["lost"] = sorted(lost.values(), key=lambda i: i["date"])
    known = {m["date"] for m in INVENTORY["missing"]}
    if not set(lost) <= known:
        raise SystemExit(f"data/book.json: not in data/inventory.json: {sorted(set(lost) - known)}")
    articles.sort(key=lambda a: a["issue"]["date"])  # stable: keeps each issue's own order
    return items, issues, articles, staff, book


# ---------------------------------------------------------------- html
def built_at():
    now = datetime.datetime.now(zoneinfo.ZoneInfo("America/Los_Angeles"))
    return (f'<time datetime="{now.isoformat(timespec="minutes")}">{MONTHS[now.month]} {now.day}, {now.year}, '
            f'{now.strftime("%-I:%M %p %Z")}</time>')


STAMP = built_at()
NAV = [("issues.html", "Issues"), ("topics.html", "Topics"), ("categories.html", "Categories"),
       ("writers.html", "Writers"), ("people.html", "People covered"), ("missing.html", "Missing issues"), ("about.html", "About")]
written = []


PLATE = '<span class="band">Nuclear</span> <span class="times">Times</span> <span class="ex">Explorer</span>'


def page(path, title, body, *, here="", desc=DESC, search_box=True, script="", brand=True):
    rel = "../" * path.count("/")
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{rel}{h}"{current if h == here else ""}>{t}</a>' for h, t in NAV)
    find = (f'<form class="topfind" action="{rel}search.html" method="get" role="search" aria-label="All issues">'
            f'<label class="vh" for="topq">Search all issues</label>'
            f'<input id="topq" name="q" type="search" placeholder="Search all issues" autocomplete="off">'
            f'<button>Search</button></form>') if search_box else ""
    full = title if title == TITLE else f"{title} · {TITLE}"
    a11y = f"<p>{E(A11Y_FILE.read_text().strip())}</p>" if A11Y_FILE.exists() else ""
    home = f'<a class="brand" href="{rel}index.html">{PLATE}</a>' if brand else ""
    out = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-src https://archive.org; form-action 'self'; base-uri 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{E(full)}</title>
<meta name="description" content="{E(desc)}">
<link rel="icon" href="{rel}img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{rel}assets/style.css">
<script src="{rel}assets/app.js" defer></script>{f'<script src="{rel}{script}" defer></script>' if script else ""}
</head>
<body data-root="{rel}">
<a class="skip" href="#main">Skip to content</a>
<header class="top{" inner" if brand else ""}">
<div class="wrap">
<a class="ia" href="https://archive.org/"><img src="{rel}img/internet-archive.png" alt="Internet Archive" width="36" height="36"></a>
{home}
<nav aria-label="Site">{nav}</nav>
{find}
</div>
</header>
<main id="main" class="wrap">
{body}
</main>
<footer>
<div class="wrap">
<p>A Wayback Machine Labs experiment, Internet Archive. Not published by or affiliated with Nuclear Times, Inc.</p>
<p>Scans from the <a href="https://archive.org/details/nuclear-times">Nuclear Times collection</a> at the <a href="https://archive.org/">Internet Archive</a>. Made by Claude at the direction of Mark Graham; <a href="{rel}about.html">how it was made</a>.</p>
<p>Feedback? <a href="mailto:info@archive.org?subject={quote(TITLE)}">Email us</a></p>
{a11y}<p>Last updated {STAMP}</p>
</div>
</footer>
</body>
</html>
"""
    target = DOCS / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(out)
    written.append(path)


def scan(ident, leaf=None):
    return f"https://archive.org/details/{ident}" + (f"/page/n{leaf}/mode/2up" if leaf is not None else "")


def read_link(ident, leaf, text, label, cls="read"):
    return (f'<a class="{cls}" href="{scan(ident, leaf)}" data-item="{E(ident)}" data-leaf="{leaf}" '
            f'data-label="{E(label)}">{text}</a>')


def writer_links(names, rel):
    return ", ".join(f'<a href="{rel}writers/{slug(n)}.html">{E(n)}</a>' for n in names)


def article_li(a, rel, *, with_issue=True, h="h2"):
    i = a["issue"]
    by = f'<p class="by">By {writer_links(a["authors"], rel)}</p>' if a["authors"] else ""
    meta = [f'<a class="cat" href="{rel}categories/{slug(a["category"])}.html">{E(a["category"])}</a>']
    meta += [f'<a class="tag" href="{rel}topics/{slug(t)}.html">{E(t)}</a>' for t in a["topics"]]
    if "book" in a:
        meta.append(f'<a class="also" href="{rel}book.html#p{a["book"]}">Reprinted in the 1992 anthology</a>')
    if not with_issue:
        where = E(a["department"])
    elif i.get("lost"):  # the issue is not in the collection: the anthology is where to read it
        where = f'<a href="{rel}book.html#p{a["leaf"]}">{E(i["label"])}</a>'
    else:
        where = f'<a href="{rel}issues/{i["slug"]}.html">{E(i["label"])}</a>'
    label = f'{a["title"]}, {i["label"]}'
    return (f'<li class="art" data-year="{i["year"]}">'
            f'<{h}>{read_link(i["id"], a["leaf"], E(a["title"]), label)}</{h}>{by}'
            f'<p class="sum">{E(a["summary"])}</p>'
            f'<p class="meta">{f"<span>{where}</span>" if where else ""}{"".join(meta)}</p></li>')


def filtered_list(arts, rel, *, noun="article"):
    """A list of articles, newest year groups in reading order, with in-page filtering."""
    years = sorted({a["issue"]["year"] for a in arts})
    options = "".join(f'<option value="{y}">{y}</option>' for y in years)
    tools = (f'<form class="filter" data-filter role="search" aria-label="This list" hidden>'
             f'<label>Filter this list <input type="search" name="f" autocomplete="off"></label>'
             f'<label>Year <select name="y"><option value="">All years</option>{options}</select></label>'
             f'<label>Order <select name="o"><option value="old">Oldest first</option>'
             f'<option value="new">Newest first</option></select></label>'
             f'<p class="count" role="status">{plural(len(arts), noun)}</p></form>') if len(arts) > 6 else ""
    return tools + '<ul class="arts" data-list>' + "".join(article_li(a, rel) for a in arts) + "</ul>"


def histogram(arts, years, label):
    counts = Counter(a["issue"]["year"] for a in arts)
    top = max(counts.values(), default=1)
    bars = "".join(f'<li><span class="n">{counts[y]}</span><span class="bar h{round(20 * counts[y] / top)}"></span>'
                   f'<span class="y">{y}</span></li>' for y in years)
    return f'<ol class="hist" aria-label="{E(label)} by year">{bars}</ol>'


def cover_card(i, rel):
    return (f'<li><a href="{rel}issues/{i["slug"]}.html">'
            f'<img src="{rel}img/covers/{i["id"]}.jpg" alt="" width="300" height="{i["cover_h"]}" loading="lazy">'
            f'<strong>{E(i["label"])}</strong><span>{E(i["cover"])}</span></a></li>')


# ---------------------------------------------------------------- pages
def missing_page(issues, book):
    missing = INVENTORY["missing"]
    certain = [m for m in missing if m["certain"]]
    lost = {i["when"]: i["articles"] for i in book["lost"]}

    def entry(m):
        reprints = "".join(
            f'<li>{read_link(BOOK, a["leaf"], E(a["title"]), book["title"], "read")}'
            f'{" by " + E(" and ".join(a["authors"])) if a["authors"] else ""}</li>'
            for a in lost.get(m["date"], []))
        return (f'<li><h3>{E(m["date"])} <span class="vol">volume {m["volume"]}, number {E(m["issue"])}</span></h3>'
                f'<p>{E(m["evidence"])}</p>'
                + (f'<p>Read what <a href="book.html">the 1992 anthology</a> reprinted from it:</p><ul>{reprints}</ul>'
                   if reprints else "") + "</li>")

    volumes = ""
    for v in range(1, 11):
        held = [i for i in issues if i["volume"] == str(v)]
        run = [(int(i["issue"]), f'<li><a href="issues/{i["slug"]}.html">{E(i["issue"])}. {E(i["label"])}</a></li>')
               for i in held]
        run += [(int(m["issue"][0]), f'<li class="gap">{E(m["issue"])}. {E(m["date"])}: '
                 f'<strong>{"missing" if m["certain"] else "probably missing"}</strong></li>')
                for m in missing if m["volume"] == v]
        volumes += (f'<h3>Volume {v} <span class="vol">{len(held)} in the collection</span></h3>'
                    f'<ul class="run">{"".join(x for _, x in sorted(run, key=lambda r: r[0]))}</ul>')

    body = f"""<h1>Missing issues</h1>
<p class="lede">The collection has {plural(len(issues), "issue")} of <em>Nuclear Times</em>. At least {len(certain)} more were published and are not in it, and there are probably {len(missing) - len(certain)} others.</p>
<p>All the missing issues found date from late 1987 or later. If you have a copy of one, please <a href="mailto:info@archive.org?subject=Nuclear%20Times%20missing%20issue">email info@archive.org</a> about adding it to the collection.</p>
<h2>Published, and not in the collection</h2>
<ul class="gaps">{"".join(entry(m) for m in certain)}</ul>
<h2>Probably published, less certain</h2>
<ul class="gaps">{"".join(entry(m) for m in missing if not m["certain"])}</ul>
<h2>Every volume, issue by issue</h2>
<p>Numbers are volume and issue as printed in the magazine. For missing issues they are worked out from the issues on either side or from the citations above.</p>
{volumes}
<h2>Gaps that are not missing issues</h2>
<ul>
<li><strong>Skipped dates, 1982 to 1984.</strong> The magazine came out ten times a year, so some months share an issue or have none.</li>
<li><strong>March/April 1987.</strong> No issue is expected: January/February 1987 is volume 5, number 3, and May/June is number 4.</li>
<li><strong>Volume 4, number 1</strong> is September/October 1985, the first issue of that volume.</li>
<li><strong>Volume 7, numbers 1 and 2</strong> are September/October and November/December 1988.</li>
<li><strong>The rest of 1989.</strong> The magazine says publication was suspended in April 1989. No issue dated between March/April 1989 and Spring 1990 has been found.</li>
</ul>
<h2>Publication history</h2>
<ul>
<li><strong>October 1982.</strong> First issue, from New York. Greg Mitchell was the first editor (<a href="https://en.wikipedia.org/wiki/Nuclear_Times">Wikipedia</a>). Published ten times a year.</li>
<li><strong>July/August 1985.</strong> By this issue it was published six times a year.</li>
<li><strong>April 1989.</strong> Publication suspended “to redesign the magazine and find a new institutional home,” as the {read_link("nucleartimes08unse", 5, "Spring 1990 issue", "Spring 1990", "read")} puts it. Wikipedia dates the suspension to August 1989.</li>
<li><strong>Spring 1990.</strong> Back as a quarterly based in Boston, with the Winston Foundation for World Peace, edited by John Tirman, with a wider scope.</li>
<li><strong>1992.</strong> <a href="book.html"><em>Between Fear &amp; Hope</em></a>, an anthology of the magazine’s articles edited by managing editor Sonia Shah, was published.</li>
<li><strong>August 1992.</strong> A letter from Shah, {read_link(BOOK, 307, "bound into the scanned copy of the anthology", book["title"], "read")}, says the magazine is “closing shop” after ten years.</li>
</ul>
<h2>Related publications not counted here</h2>
<p><em>Alternative Security</em>, a monthly bulletin that an advertisement in the September/October 1988 issue says Nuclear Times published, is not in the collection. <em>Deadline</em>, a bulletin from the Center for War, Peace, and the News Media, appears as an insert inside some issues. A website at <a href="https://www.nucleartimes.com/about/">nucleartimes.com</a> has announced a relaunch under the same name; it is not part of this inventory.</p>
<h2>How this was worked out</h2>
<p>From the contents pages, staff boxes, letters and notices in the scans; from the 1992 anthology; and from web sources: <a href="https://en.wikipedia.org/wiki/Nuclear_Times">Wikipedia</a>, an <a href="https://scarc.library.oregonstate.edu/coll/energy/catalogue/energy5.html">Oregon State University Libraries catalogue</a> that lists a file from volume 1, number 1 to volume 7, number 2, and a <a href="https://journals.sagepub.com/doi/10.1177/089124196025001007">1996 journal article</a>. No publisher’s index or complete library checklist was found, so there may be other gaps. Researched by Claude, an AI model, and checked {E(INVENTORY["checked"])}.</p>"""
    page("missing.html", "Missing issues", body, here="missing.html",
         desc="Which issues of Nuclear Times are not yet in the Internet Archive collection, and what is known about them.")


def book_page(book, items):
    title, cover_h = book["title"], items[BOOK]["cover_h"]
    pieces = [p for c in book["chapters"] for p in c["pieces"]]
    only = [p for p in pieces if "from" not in p]

    def piece(p):
        if "from" in p:
            arts = [a for _, _, a in p["first"] if a]
            authors = list(dict.fromkeys(w for a in arts for w in a["authors"]))
            summary = p.get("summary") or (arts[0]["summary"] if arts else "")
            first = " and ".join(f'<a href="issues/{i["slug"]}.html">{E(i["label"])}</a>' for i, _, _ in p["first"])
            see = "".join(read_link(i["id"], leaf, "See it in the issue" if len(p["first"]) == 1 else f"See it in {E(i['label'])}",
                                    f'{a["title"] if a else p["title"]}, {i["label"]}', "also") for i, leaf, a in p["first"])
            meta = f"<span>First printed in {first}</span>{see}"
        else:
            a = p["art"]
            authors, summary = a["authors"], a["summary"]
            meta = (f'<span>From the {E(p["date"])} issue, which is <a href="missing.html">not in the collection</a></span>'
                    f'<a class="cat" href="categories/{slug(a["category"])}.html">{E(a["category"])}</a>'
                    + "".join(f'<a class="tag" href="topics/{slug(t)}.html">{E(t)}</a>' for t in a["topics"]))
        by = f'<p class="by">By {writer_links(authors, "")}</p>' if authors else ""
        return (f'<li class="art" id="p{p["leaf"]}"><h3>{read_link(BOOK, p["leaf"], E(p["title"]), p["title"] + ", " + title)}</h3>'
                f'{by}<p class="sum">{E(summary)}</p><p class="meta">{meta}</p></li>')

    def bookend(x):  # a page of the book that is not one of its pieces
        who = f' by {E(x["by"])}' if x.get("by") else ""
        note = f' <span>{E(x["note"])}</span>' if x.get("note") else ""
        return f'<li>{read_link(BOOK, int(x["leaf"]), E(x["title"]), x["title"] + ", " + title)}{who}{note}</li>'

    chapters = "".join(
        f'<h2 id="c{c["number"]}">{c["number"]}. {E(c["title"])}</h2><ul class="arts">'
        + "".join(piece(p) for p in c["pieces"]) + "</ul>" for c in book["chapters"])
    jump = ('<p class="jump">Chapters: '
            + " ".join(f'<a href="#c{c["number"]}" aria-label="Chapter {c["number"]}: {E(c["title"])}">{c["number"]}</a>'
                       for c in book["chapters"]) + "</p>")
    body = f"""<p class="crumb"><a href="issues.html">Issues</a></p>
<div class="issuehead">
<img src="img/covers/{BOOK}.jpg" alt="Cover of {E(title)}" width="300" height="{cover_h}">
<div><h1>{E(title)}</h1>
<p class="vol">{E(book["subtitle"])} · a book, 1992</p>
<p class="credit">{E(book["credit"])}</p>
<p>{E(book["about"])}</p>
<p>{len(pieces) - len(only)} of the pieces first appeared in issues you can read here, and each is linked to its original. The other {len(only)} come from {plural(len(book["lost"]), "issue")} that are <a href="missing.html">not in the collection</a>, so this book is the only place here to read them. Those {len(only)} are in the article index.</p>
<p>{read_link(BOOK, 0, "Read the whole book", title, "button")}</p>
<p><a href="{scan(BOOK)}">View on archive.org</a> · <a href="https://archive.org/download/{BOOK}">Download</a></p>
</div></div>
{jump}
{chapters}
<h2>At the front of the book</h2>
<ul class="bookends">{"".join(bookend(x) for x in book["front"])}</ul>
<h2>Bound in at the back of this copy</h2>
<ul class="bookends">{"".join(bookend(x) for x in book["bound_in"])}</ul>"""
    page("book.html", title, body, here="issues.html",
         desc=f"{title}: {book['subtitle']}. A 1992 anthology of Nuclear Times, with every piece linked to the issue it came from.")


def build_site(items, issues, articles, staff, book):
    issue_years = sorted({i["year"] for i in issues})
    years = sorted({a["issue"]["year"] for a in articles})  # the anthology adds articles from later, missing issues
    topics, cats, writers, covered = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    for a in articles:
        for t in a["topics"]:
            topics[t].append(a)
        cats[a["category"]].append(a)
        for w in a["authors"]:
            writers[w].append(a)
        for p in a["people"]:
            covered[p].append(a)
    for names in (writers, staff):
        clash = defaultdict(set)
        for n in names:
            clash[slug(n)].add(n)
        bad = [sorted(v) for v in clash.values() if len(v) > 1]
        if bad:
            raise SystemExit(f"add to data/aliases.tsv, same page address: {bad}")
    everyone = sorted(set(writers) | set(staff), key=surname)
    topic_order = sorted(topics, key=lambda t: (-len(topics[t]), t))
    shelf = "".join(f'<h3 id="y{y}">{y}</h3><ul class="covers">'
                    + "".join(cover_card(i, "") for i in issues if i["year"] == y) + "</ul>" for y in issue_years)
    jump = ('<p class="jump">Jump to: ' + " ".join(f'<a href="#y{y}">{y}</a>' for y in issue_years)
            + ' <a href="#also">Book</a></p>')

    # front page, laid out like a 1984 cover: nameplate and lead story, a rail of teasers, then the issue index
    def teaser(cls, heading, rows, href, more):
        return (f'<section class="teaser {cls}"><h2>{heading}</h2><ol>{rows}</ol>'
                f'<p class="more"><a href="{href}">{more}</a></p></section>')

    def counted(href, text, n):
        return f'<li><a href="{href}">{E(text)}</a> <span>{n}<span class="vh"> articles</span></span></li>'

    top_writers = sorted(writers, key=lambda w: (-len(writers[w]), surname(w)))[:7]
    rail = (teaser("pink", "Topics",
                   "".join(counted(f"topics/{slug(t)}.html", t, len(topics[t])) for t in topic_order[:8]),
                   "topics.html", f"All {len(topics)} topics")
            + teaser("blue", "Frequent writers",
                     "".join(counted(f"writers/{slug(w)}.html", w, len(writers[w])) for w in top_writers),
                     "writers.html", f"All {len(writers):,} writers"))
    def slashes(cls, ident, heading, links):
        """A run of links set off by slashes, as on the 1987-89 covers."""
        return (f'<div class="slashes {cls}"><strong id="{ident}">{heading}</strong><ul aria-labelledby="{ident}">'
                + "".join(f'<li><a href="{h}">{E(t)}</a></li>' for h, t in links) + "</ul></div>")

    tries = slashes("try", "l-try", "Try", [(f"search.html?q={quote(q)}", q) for q in
                                            ("freeze", "Helen Caldicott", "Comiso", "Nevada Test Site", "Star Wars")])
    kinds = slashes("kinds", "l-kinds", "Browse by category",
                    [(f"categories/{slug(c)}.html", c) for c in CATEGORIES if c in cats])

    def chip(i):
        small = f'img/thumbs/{i["id"]}.jpg'
        if not (DOCS / small).exists():  # harvest.py fetches these; the full cover does until then
            small = f'img/covers/{i["id"]}.jpg'
        return (f'<li><a{" class=on" if i is issues[0] else ""} href="issues/{i["slug"]}.html" data-cover="img/covers/{i["id"]}.jpg" data-h="{i["cover_h"]}" '
                f'data-label="{E(i["label"])}" data-line="{E(i["cover"])}">'
                f'<img src="{small}" alt="" width="24" height="32" loading="lazy">'
                f'{MONTHS[int(i["date"][5:7])][:3]}<span class="vh"> {i["year"]}: {E(i["cover"])}</span></a></li>')

    rows = "".join(f'<div class="yr"><h3 id="y{y}">{y}</h3><ul>'
                   + "".join(chip(i) for i in issues if i["year"] == y) + "</ul></div>" for y in issue_years)
    book_line = "An anthology of the magazine, with pieces from issues that are missing"
    rows += (f'<div class="yr"><h3 id="y1992">1992</h3><ul><li><a href="book.html" data-cover="img/covers/{BOOK}.jpg" '
             f'data-h="{items[BOOK]["cover_h"]}" data-label="{E(book["title"])}" data-line="{book_line}">'
             f'<img src="img/thumbs/{BOOK}.jpg" alt="" width="24" height="32" loading="lazy">'
             f'Book<span class="vh">: {E(book["title"])}. {book_line}</span></a></li></ul></div>')
    first = issues[0]
    body = f"""<div class="front">
<div class="lead">
<h1 class="plate">{PLATE}</h1>
<p class="dateline">{E(first["label"])} to {E(issues[-1]["label"])} <span>{len(issues)} issues</span> <span>1 book</span> <span>{len(articles):,} articles</span></p>
<div class="story">
<p class="kicker">The magazine of the movement to stop the nuclear arms race</p>
<form class="find" action="search.html" method="get" role="search">
<label for="q">Search every article and every page</label>
<div><input id="q" name="q" type="search" autocomplete="off"><button>Search</button></div>
</form>
{tries}
{kinds}
<p class="extra"><button type="button" class="surprise" data-random hidden>Surprise me with an article</button> <span>Scans from the <a href="https://archive.org/details/nuclear-times">Internet Archive</a></span></p>
</div>
</div>
<div class="rail">{rail}</div>
</div>
<section class="index" aria-labelledby="h-issues">
<div class="indexhead"><h2 id="h-issues">Issues</h2><p><a href="issues.html">See all {len(issues)} covers</a> <a href="missing.html">Missing issues</a></p></div>
<div class="indexbody">
<div class="years">{rows}</div>
<a class="preview" href="issues/{first["slug"]}.html" aria-hidden="true" tabindex="-1"><img src="img/covers/{first["id"]}.jpg" alt="" width="300" height="{first["cover_h"]}"><strong>{E(first["label"])}</strong><span>{E(first["cover"])}</span></a>
</div>
</section>"""
    page("index.html", TITLE, body, search_box=False, brand=False)

    twice = ", ".join(f'<a href="issues/{i["slug"]}.html">{E(i["label"])}</a> (<a href="{scan(d)}">second scan</a>)'
                      for i in issues for d in i["scans"])
    body = f"""<h1>Issues</h1>
<p class="lede">{plural(len(issues), "issue")}, {issues[0]["label"]} to {issues[-1]["label"]}. Choose a cover to see what is inside. <a href="missing.html">Some issues are missing</a>.</p>
{jump}{shelf.replace("<h3 ", "<h2 ").replace("</h3>", "</h2>")}
<h2 id="also">Also in the collection</h2>
<ul class="covers"><li><a href="book.html"><img src="img/covers/{BOOK}.jpg" alt="" width="300" height="{items[BOOK]["cover_h"]}" loading="lazy"><strong>{E(book["title"])}</strong><span>A 1992 anthology of the magazine, edited by Sonia Shah</span></a></li></ul>
<p>Scanned twice: {twice}. Each is listed once above.</p>"""
    page("issues.html", "Issues", body, here="issues.html")

    for n, i in enumerate(issues):
        prev = f'<a href="{issues[n - 1]["slug"]}.html" rel="prev">← {E(issues[n - 1]["label"])}</a>' if n else "<span></span>"
        nxt = (f'<a href="{issues[n + 1]["slug"]}.html" rel="next">{E(issues[n + 1]["label"])} →</a>'
               if n + 1 < len(issues) else "<span></span>")
        masthead = "".join(
            f'<li><a href="../writers/{slug(p)}.html">{E(p)}</a> <span>{E(r)}</span></li>' for p, r in i["masthead"])
        scans = "".join(f' · <a href="{scan(d)}">Another scan of this issue</a>' for d in i["scans"])
        start = read_link(i["id"], 0, "Read the whole issue", i["label"], "button")
        body = f"""<nav class="pager" aria-label="Neighboring issues">{prev}{nxt}</nav>
<div class="issuehead">
<img src="../img/covers/{i["id"]}.jpg" alt="Cover of Nuclear Times, {E(i["label"])}" width="300" height="{i["cover_h"]}">
<div><h1>{E(i["label"])}</h1>
<p class="vol">Volume {E(i["volume"])}, number {E(i["issue"])}</p>
<p class="covertitle">{E(i["cover"])}</p>
<p>{E(i["about"])}</p>
<p>{start}</p>
<p><a href="{scan(i["id"])}">View on archive.org</a> · <a href="https://archive.org/download/{i["id"]}">Download</a>{scans}</p>
</div></div>
<h2>In this issue</h2>
<ul class="arts">{"".join(article_li(a, "../", with_issue=False, h="h3") for a in i["articles"])}</ul>
{f'<details class="masthead"><summary>Who made this issue ({len(i["masthead"])})</summary><ul>{masthead}</ul></details>' if masthead else ""}"""
        page(f"issues/{i['slug']}.html", i["label"], body, here="issues.html",
             desc=f"Nuclear Times, {i['label']}: {i['about']}")

    cards = "".join(
        f'<li><h2><a href="topics/{slug(t)}.html">{E(t)}</a></h2><p>{plural(len(topics[t]), "article")}</p>'
        f'{histogram(topics[t], years, t)}</li>' for t in sorted(topics))
    page("topics.html", "Topics", f"""<h1>Topics</h1>
<p class="lede">What the magazine wrote about. Each chart shows how often the subject came up, year by year.</p>
<ul class="cards">{cards}</ul>""", here="topics.html")
    for t, arts in topics.items():
        who = Counter(w for a in arts for w in a["authors"]).most_common(10)
        near = Counter(x for a in arts for x in a["topics"] if x != t).most_common(6)
        body = f"""<p class="crumb"><a href="../topics.html">Topics</a></p><h1>{E(t)}</h1>
<p class="lede">{plural(len(arts), "article")} in {plural(len({(a["issue"]["id"], a["issue"]["label"]) for a in arts}), "issue")}.</p>
{histogram(arts, years, t)}
{f'<p class="near">Written most often by: {", ".join(f"""<a href="../writers/{slug(w)}.html">{E(w)}</a> ({c})""" for w, c in who)}</p>' if who else ""}
{f'<p class="near">Often discussed with: {", ".join(f"""<a href="{slug(x)}.html">{E(x)}</a>""" for x, _ in near)}</p>' if near else ""}
{filtered_list(arts, "../")}"""
        page(f"topics/{slug(t)}.html", t, body, here="topics.html", desc=f"Nuclear Times articles about {t}.")

    cards = ""
    for c in [c for c in CATEGORIES if c in cats]:
        deps = Counter(a["department"] for a in cats[c] if a["department"]).most_common(5)
        cards += (f'<li><h2><a href="categories/{slug(c)}.html">{E(c)}</a></h2><p>{plural(len(cats[c]), "article")}</p>'
                  f'{histogram(cats[c], years, c)}'
                  + (f'<p class="deps">Columns: {E(", ".join(d for d, _ in deps))}</p>' if deps else "") + "</li>")
    page("categories.html", "Categories", f"""<h1>Categories</h1>
<p class="lede">The kinds of writing in the magazine, from features to letters.</p>
<ul class="cards">{cards}</ul>""", here="categories.html")
    for c, arts in cats.items():
        body = f"""<p class="crumb"><a href="../categories.html">Categories</a></p><h1>{E(c)}</h1>
<p class="lede">{plural(len(arts), "article")}.</p>{histogram(arts, years, c)}{filtered_list(arts, "../")}"""
        page(f"categories/{slug(c)}.html", c, body, here="categories.html", desc=f"Nuclear Times: {c}.")

    # writers and staff
    letters = defaultdict(list)
    for p in everyone:
        first = unicodedata.normalize("NFKD", surname(p)[0]).encode("ascii", "ignore").decode()[:1].upper()
        letters[first if first.isalpha() else "#"].append(p)

    def person_li(p):
        n = len(writers.get(p, []))
        roles = sorted({r for _, r in staff.get(p, []) if r})
        note = plural(n, "article") if n else ", ".join(roles[:2]) or "Staff"
        return (f'<li data-count="{n}" data-kind="{"writer" if n else "staff"}">'
                f'<a href="writers/{slug(p)}.html">{E(p)}</a> <span>{E(note)}</span></li>')

    az = "".join(f'<section class="letter"><h2 id="l{k.replace("#", "num")}">{k}</h2><ul class="names">'
                 + "".join(person_li(p) for p in v) + "</ul></section>" for k, v in sorted(letters.items()))
    body = f"""<h1>Writers</h1>
<p class="lede">{plural(len(writers), "writer")} with bylines, and the editors, artists and staff named in the magazine.</p>
<form class="filter" data-names role="search" aria-label="Names on this page" hidden>
<label>Find a name <input type="search" name="f" autocomplete="off"></label>
<label>Show <select name="k"><option value="">Everyone</option><option value="writer">Writers only</option><option value="staff">Staff without bylines</option></select></label>
<label>Order <select name="o"><option value="az">A to Z</option><option value="count">Most articles</option></select></label>
<p class="count" role="status">{plural(len(everyone), "name")}</p></form>
<p class="jump">{" ".join(f'<a href="#l{k.replace("#", "num")}">{k}</a>' for k in sorted(letters))}</p>
<ul class="names ranked" hidden></ul>
{az}"""
    page("writers.html", "Writers", body, here="writers.html")
    for p in everyone:
        arts = writers.get(p, [])
        roles = defaultdict(list)
        for i, r in staff.get(p, []):
            roles[r or "Staff"].append(i)
        role_html = "".join(
            f'<li><strong>{E(r)}</strong>: {plural(len(v), "issue")}, <a href="../issues/{v[0]["slug"]}.html">{E(v[0]["label"])}</a>'
            + (f' to <a href="../issues/{v[-1]["slug"]}.html">{E(v[-1]["label"])}</a>' if len(v) > 1 else "") + "</li>"
            for r, v in roles.items())
        about_top = Counter(t for a in arts for t in a["topics"]).most_common(6)
        with_ = Counter(w for a in arts for w in a["authors"] if w != p).most_common(8)
        body = f"""<p class="crumb"><a href="../writers.html">Writers</a></p><h1>{E(p)}</h1>
<p class="lede">{plural(len(arts), "article") if arts else "Named in the magazine’s staff box"}.</p>
{f'<ul class="roles">{role_html}</ul>' if roles else ""}
{f'<p class="near">Wrote about: {", ".join(f"""<a href="../topics/{slug(t)}.html">{E(t)}</a> ({c})""" for t, c in about_top)}</p>' if about_top else ""}
{f'<p class="near">Shared bylines with: {writer_links([w for w, _ in with_], "../")}</p>' if with_ else ""}
<p class="near">Look further: <a href="../search.html?q={quote(chr(34) + p + chr(34))}">mentions in the magazine</a> · <a href="https://archive.org/search?query={quote(chr(34) + p + chr(34))}">search all of the Internet Archive</a></p>
{filtered_list(arts, "../") if arts else ""}"""
        page(f"writers/{slug(p)}.html", p, body, here="writers.html", desc=f"{p} in Nuclear Times magazine.")

    order = sorted(covered, key=lambda p: (-len(covered[p]), surname(p)))
    rows = "".join(
        f'<li><details><summary>{E(p)} <span>{plural(len(covered[p]), "article")}</span></summary><ul>'
        + "".join(f'<li>{read_link(a["issue"]["id"], a["leaf"], E(a["title"]), a["title"])} '
                  f'<span>{E(a["issue"]["label"])}</span></li>' for a in covered[p])
        + (f'</ul><p><a href="writers/{slug(p)}.html">Articles by {E(p)}</a></p></details></li>'
           if p in writers else "</ul></details></li>") for p in order)
    page("people.html", "People covered", f"""<h1>People covered</h1>
<p class="lede">People the articles are about or who are interviewed in them. Most mentioned first.</p>
<form class="filter" data-names role="search" aria-label="Names on this page" hidden><label>Find a name <input type="search" name="f" autocomplete="off"></label>
<p class="count" role="status">{plural(len(order), "name")}</p></form>
<ul class="people">{rows}</ul>""", here="people.html")

    topic_opts = "".join(f'<option>{E(t)}</option>' for t in sorted(topics))
    cat_opts = "".join(f'<option>{E(c)}</option>' for c in CATEGORIES if c in cats)
    year_opts = "".join(f'<option>{y}</option>' for y in years)
    page("search.html", "Search", f"""<h1>Search</h1>
<form class="find" id="searchform" role="search" action="search.html" method="get">
<label for="sq">Words or a name. Put a phrase in "quotes" to match article records exactly.</label>
<div><input id="sq" name="q" type="search" autocomplete="off"><button>Search</button></div>
<fieldset><legend>Narrow the results</legend>
<label>Topic <select name="topic"><option value="">All topics</option>{topic_opts}</select></label>
<label>Category <select name="category"><option value="">All categories</option>{cat_opts}</select></label>
<label>Year <select name="year"><option value="">All years</option>{year_opts}</select></label>
</fieldset>
</form>
<noscript><p>Search needs JavaScript. You can still browse <a href="issues.html">issues</a>, <a href="topics.html">topics</a>, <a href="categories.html">categories</a> and <a href="writers.html">writers</a>.</p></noscript>
<p id="status" role="status"></p>
<section id="hits" aria-labelledby="h-art" hidden><h2 id="h-art">Articles</h2><ul class="arts"></ul>
<button type="button" id="more" hidden>Show more articles</button></section>
<section id="pages" aria-labelledby="h-pag" hidden><h2 id="h-pag">Words on the page</h2>
<p>Pages whose scanned text has all of your words. Choose a page number to read it.</p><ul class="pagehits"></ul></section>""",
         here="search.html", search_box=False, script="assets/search.js")

    from_book = [a for i in book["lost"] for a in i["articles"]]
    body = f"""<h1>About</h1>
<p class="lede">{TITLE} is a way into <em>Nuclear Times</em>, a magazine about nuclear disarmament and the people working for it.</p>
<h2>The project</h2>
<p>Built so that students, researchers, activists and anyone curious can find what the magazine said, who said it, and read it on the page.</p>
<h2>Source of materials</h2>
<p>Scans in the <a href="https://archive.org/details/nuclear-times">Nuclear Times collection</a> at the <a href="https://archive.org/">Internet Archive</a>. Every article links to its page in the scan.</p>
<h2>Dates covered</h2>
<p>{issues[0]["label"]} to {issues[-1]["label"]}: {plural(len(issues), "issue")} and {plural(len(articles) - len(from_book), "article")}. <a href="book.html">A 1992 anthology of the magazine</a> adds {len(from_book)} articles from {plural(len(book["lost"]), "issue")} that are not in the collection, {E(book["lost"][0]["when"])} to {E(book["lost"][-1]["when"])}.</p>
<h2>Topics covered</h2>
<p>The nuclear freeze campaign, arms control, weapons programs, the movement in the United States and abroad, religion, the press, the arts and more. See <a href="topics.html">all topics</a>.</p>
<h2>When the numbers were taken</h2>
<p>From the collection as it was on the date in the footer. Counts change if issues are added.</p>
<h2>What is left out</h2>
<p>This covers only what has been scanned into the collection, so <a href="missing.html">some issues are missing</a>. Advertisements and classified listings are not indexed. Where an issue was scanned twice it is listed once, with a link to the second scan. In <a href="book.html">the anthology</a>, pieces reprinted from issues in the collection are linked to their originals and not indexed a second time; its introduction and the papers bound in at the back are in the page search only.</p>
<h2>How it was built</h2>
<p>A program written in Python builds plain HTML, CSS and JavaScript pages from the collection’s item records and the text read from the scans by optical character recognition (OCR). Article titles, bylines, categories, topics and the short summaries were compiled by Claude, an AI model, reading that text. They can contain mistakes. The scanned page is the authority, and we welcome corrections.</p>
<p>This site was made by Claude, an AI model made by Anthropic, working in Claude Code at the direction of Mark Graham (Internet Archive). Mark Graham decided what it should be and what it should cover; Claude did the research and wrote the code.</p>
<h2>Design</h2>
<p>The look borrows from the magazine itself: the boxed nameplate of 1982 to 1986, the pastel column of teasers on the 1984 and 1985 covers, and the cover lines separated by slashes of 1987 to 1989. It is drawn with fonts already on your device. Apart from the cover scans, no artwork from the magazine is used, and this site is not the magazine.</p>
<h2>Data</h2>
<p><a href="data/articles.csv">Download the article index</a> (CSV).</p>
<h2>Keyboard</h2>
<p>Every control works with the keyboard. <kbd>Esc</kbd> or the Close button closes the page viewer.</p>
<h2>Accessibility</h2>
<p>{E(A11Y_FILE.read_text().strip()) if A11Y_FILE.exists() else "Tested with automated tools and by hand; not yet tested with people who use assistive technology."} If something does not work for you, please email info@archive.org.</p>
<h2>Web archives</h2>
<p>Web archives are welcome to capture this site. If your crawler has trouble capturing it, contact info@archive.org.</p>"""
    page("about.html", "About", body, here="about.html")
    missing_page(issues, book)
    book_page(book, items)

    page("404.html", "Page not found", "<h1>Page not found</h1><p>Try the <a href='index.html'>front page</a>.</p>",
         search_box=False)
    # 404 is served at any depth, so its links must be absolute
    p404 = DOCS / "404.html"
    p404.write_text(re.sub(r'(href|src)="(?!https:|mailto:|#|/)', rf'\1="{BASE}', p404.read_text()))
    return years


def build_data(issues, articles, book):
    data = DOCS / "data"
    shutil.rmtree(data, ignore_errors=True)
    (data / "words").mkdir(parents=True)
    ids = [i["id"] for i in issues] + [BOOK]
    listed = [[i["id"], i["label"], i["slug"], i["year"]] for i in issues]
    listed.append([BOOK, book["title"], "", 1992])
    # issues known only from the anthology: their articles open in the book, which is entry len(issues) for page text
    listed += [[BOOK, i["label"], "", i["year"]] for i in book["lost"]]
    rows = [[listed_n, a["leaf"], a["title"], a["authors"], a["category"], a["topics"], a["summary"], a["people"],
             a["department"], a["mentions"]]
            for listed_n, i in [*enumerate(issues), *enumerate(book["lost"], len(issues) + 1)] for a in i["articles"]]
    (data / "articles.json").write_text(json.dumps({"issues": listed, "articles": rows}, ensure_ascii=False,
                                                   separators=(",", ":")))
    with open(data / "articles.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["issue", "date", "title", "authors", "department", "category", "topics", "summary", "url"])

        def safe(s):  # no spreadsheet formulas
            return "'" + s if s[:1] in "=+-@" else s
        for a in articles:
            i = a["issue"]
            out.writerow([safe(x) for x in [i["label"], i["date"], a["title"], "; ".join(a["authors"]),
                                            a["department"], a["category"], "; ".join(a["topics"]), a["summary"],
                                            scan(i["id"], a["leaf"])]])

    # word -> pages. Only which words are on which page: the text itself is not copied.
    index, printed = defaultdict(set), {}
    for n, ident in enumerate(ids):
        path = ROOT / "raw" / f"{ident}.xml"
        for leaf, obj in enumerate(ET.parse(path).getroot().iter("OBJECT")):  # nosec B314
            words = [w.text or "" for w in obj.iter("WORD")]
            text = re.sub(r"(\w)[-¬] (\w)", r"\1\2", " ".join(words))
            text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().replace("'", "")
            for word in set(re.findall(r"[a-z0-9]{3,24}", text)):
                if word not in STOP:
                    index[word].add(n * 1000 + leaf)
        printed[n] = True
    shards = defaultdict(dict)
    for word, pages in index.items():
        ordered = sorted(pages)
        shards[word[:2]][word] = [b - a for a, b in zip([0] + ordered, ordered)]
    for key, words in shards.items():
        (data / "words" / f"{key}.json").write_text(json.dumps(words, separators=(",", ":"), sort_keys=True))
    (data / "shards.json").write_text(json.dumps(sorted(shards)))
    print(f"{len(index):,} words in {len(shards)} shards")


def main():
    items, issues, articles, staff, book = load()
    for sub in ("issues", "topics", "categories", "writers"):
        shutil.rmtree(DOCS / sub, ignore_errors=True)
    build_site(items, issues, articles, staff, book)
    build_data(issues, articles, book)
    urls = "".join(f"<url><loc>{BASE}{'' if p == 'index.html' else p}</loc></url>\n"
                   for p in written if p != "404.html")
    (DOCS / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{urls}</urlset>\n")
    (DOCS / ".nojekyll").write_text("")
    print(f"{len(issues)} issues, {len(articles)} articles, {len(written)} pages")


if __name__ == "__main__":
    main()
