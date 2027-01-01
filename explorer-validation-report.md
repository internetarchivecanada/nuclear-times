# Explorer validation report: Nuclear Times Explorer

- Live: https://internetarchivecanada.github.io/nuclear-times/
- Date: 2026-12-25. First checked at commit `b79388c3be`, before first publication; re-run after the statement was added (commit in the checks report). Details: `security-accessibility-checks.md`.
- Pages checked: 14 (front page, two issues, topics, one topic, categories, one category, writers, one writer, search, people, about, issues, missing issues). Re-run after the Missing issues page was added on 2026-12-25; passed.

| Category | Must fix |
|---|---:|
| Accessibility | 0 |
| Security | 0 |
| Code validity | 0 |
| Best practices: missing element | not checked (the design checker was not run) |

**Found and fixed during the run:** heading levels skipped on list pages; two search landmarks with the same name;
sideways scrolling on the search page at 320 px; a single-key "/" shortcut (WCAG 2.1.4); an image library with a
known vulnerability (removed; the build now uses the Python standard library only).

**Looked at, not failing:** two "no integrity hash" notes are for the site's own files on 404.html.

**Not done:** testing with people who use assistive technology; the controls inside archive.org's page viewer.
The dated accessibility statement was added to the site on 2026-12-25, after a keyboard and 200% zoom pass; the checks were re-run with it in place and passed.

**Redesign, 2026-12-26.** The front page was rebuilt to be much shorter (about 1,400 px tall at desktop width, from
about 5,500) and the whole site restyled after the magazine's own covers. All 14 pages were checked again and passed:
accessibility 0, security 0, code validity 0. Also run by hand for the redesign: axe-core in dark mode and at phone
width on 10 pages (0 findings), sideways-scroll check at 320, 375, 768 and 1280 px, target sizes measured, and a
keyboard pass through the new issue index. Found and fixed on the way: the thick-and-thin rules were first drawn as
background gradients, which stopped axe measuring text contrast on 16 headings (now borders); three links were under
24 px tall. The accessibility statement on the site was re-dated to December 26, 2026. Still not done: testing with
people who use assistive technology; the controls inside archive.org's page viewer.

**Collection check and the anthology's page, 2027-01-01.** The archive.org collection was listed again and compared
with the site: 54 items, all already present (50 issues, second scans of three of them, and the 1992 anthology
*Between Fear & Hope*). What was thin was the anthology: it was in the page search and linked from two pages, with
no page of its own and none of its contents indexed. It now has `book.html`; its 52 pieces are each tied to the
article they reprint, and the 9 that come from issues not in the collection are article records. Re-run at commit
`daabad2`: all three checks pass on 16 pages (the 14 checked before, the book page and a topic page that lists
pieces from the book), with axe in light and dark mode, plus a phone-width pass in both modes on 8 pages (0
findings). Found and fixed on the way: bandit read a helper named `extra` as a database call (renamed); page-number
links in search results were a fraction under 24 px tall (minimum height set). The accessibility statement on the
site was re-dated to January 1, 2027. Still not done: testing with people who use assistive technology; the
controls inside archive.org's page viewer; Safari and Firefox.
