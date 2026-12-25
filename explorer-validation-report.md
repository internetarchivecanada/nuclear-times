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
