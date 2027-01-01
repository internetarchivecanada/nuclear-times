# Security and accessibility checks

**Status: passing.** All three checks passed on 2027-01-01 at commit `daabad2ac7`. Nothing is open. Advisory items below are optional.

| | |
|---|---|
| Explorer | https://github.com/internetarchivecanada/nuclear-times |
| Commit | `daabad2ac7` on `main` |
| Date | 2027-01-01 |
| Pages checked | `docs/index.html`, `docs/book.html`, `docs/issues.html`, `docs/issues/1982-10-v1n1.html`, `docs/issues/1988-10-v7n1.html`, `docs/topics.html`, `docs/topics/nuclear-freeze.html`, `docs/topics/middle-east-africa.html`, `docs/categories.html`, `docs/categories/features.html`, `docs/writers.html`, `docs/writers/david-corn.html`, `docs/people.html`, `docs/about.html`, `docs/missing.html`, `docs/search.html?q=zogby` |
| Served from | repository root, served locally |
| Standard | WCAG 2.2 Level AA |
| Security references | OWASP Top 10:2025 and ASVS 5.0.0 |
| Tools | axe-core 4.14.1, html5lib, ruff, bandit, pip-audit, headless Chromium |
| Reviewed by | Claude (claude-fable-5-2) via the explorer-checks skill |
| Skill version | 2026.11.30.1 |

## Summary

| Check | Result | Must fix | Needs review | Advisory |
|---|---|---:|---:|---:|
| Code validity | Pass | 0 | 0 | 0 |
| Code security | Pass | 0 | 0 | 2 |
| Accessibility (WCAG 2.2 AA) | Pass | 0 | 0 | 0 |

## Standards met

Checked January 1, 2027 at commit `daabad2ac7`, on the pages listed above:

- **WCAG 2.2 Level AA**: every Level A and AA success criterion, by automated tests and a manual review of each criterion (checklists under each check below).
- **WCAG 2.1 Level AA** and **WCAG 2.0 Level AA**, which WCAG 2.2 includes. 4.1.1 Parsing, dropped from 2.2 but still in 2.0 and 2.1, is covered by the code validity check (no HTML parse errors, no duplicate ids).
- These are the web content requirements of **Section 508** (US federal; WCAG 2.0 AA) and **EN 301 549** clause 9 (WCAG 2.1 AA).
- Security was checked against the OWASP Top 10:2025 risks and ASVS 5.0.0 chapters that apply to an explorer; each finding and checklist item names its category. That is not an ASVS verification at any level.

## What a pass means

Each check combines automated tools with a review of the code and pages against a written checklist. A pass means neither found anything open on the date and commit above. The standards are met as far as those checks can establish: it is a self-assessment, not third-party certification. Automated testing finds a minority of accessibility barriers. Testing with people who use assistive technology is still worth doing, and a change to the explorer needs a re-run.

## Code validity

No open items.

## Code security

No open items.

<details><summary>Manual checklist (9 pass, 0 fail, 1 n/a)</summary>

| Item | Result | Note |
|---|---|---|
| No secrets | pass | None in code. |
| Untrusted data is escaped | pass | build.py escapes every string taken from data/ with E(), including data/book.json on the new book page, and coerces its page numbers with int(). Scripts set text with textContent; there is no innerHTML. |
| URLs from data are safe | pass | Fixed https prefixes. |
| Harvested data is validated | pass | load() checks identifiers, dates, volume, issue. Each reprint named in data/book.json must match an article record by item, page and title, or the build stops. |
| Third-party code is pinned | n/a | No third-party code. |
| No mixed content | pass | https only. |
| Dependencies are pinned and maintained | pass | Standard library only. |
| Dependencies have no known vulnerabilities | pass | No dependencies. |
| Third parties a visitor's browser contacts | pass | Only archive.org, when the page viewer opens. |
| What Pages publishes | pass | docs/ holds the site and indexes; no page text. The book page lists titles, bylines and one-sentence index summaries, not the book's text. |

</details>

## Accessibility (WCAG 2.2 AA)

No open items.

<details><summary>Manual checklist (36 pass, 0 fail, 15 n/a)</summary>

| Item | Result | Note |
|---|---|---|
| 1.1.1 Non-text content | pass | Covers have alt text or are decorative beside a text label (the book's cover too); year charts are lists with numbers as text. |
| 1.3.1 Info and relationships | pass | Real headings, lists and fieldset. The book page runs h1 title, h2 chapters, h3 pieces. |
| 1.3.2 Meaningful sequence | pass | Source order is reading order. |
| 1.4.1 Use of color | pass | Charts carry numbers; current page is underlined. |
| 1.4.11 Non-text contrast | pass | Ink borders on fields and panels; the focus ring (#c2410c light, #ffb454 dark) was viewed on paper, the pastel panels and the black bar. |
| 1.4.4 Resize text / 1.4.12 Text spacing | pass | No fixed text heights; 320 px reflow passes. |
| 1.4.10 Reflow | pass | Automated check at 320 px on 16 pages; the book page viewed at 375 px and 1280 px. Nothing scrolls sideways. |
| 1.4.3 Contrast (minimum) | pass | axe found none in light or dark mode on 16 pages at desktop width, nor on 8 pages (the book page and those changed with it) at phone width in both modes. |
| 2.4.4 Link purpose | pass | Page numbers sit beside the issue name and have aria-label. The repeated links “See it in the issue” and “Reprinted in the 1992 anthology” each sit inside the list entry of the piece they belong to, under its heading. |
| 2.4.6 Headings and labels | pass | Descriptive. |
| 3.1.1 Language of page | pass | lang=en. |
| 2.1.1 Keyboard | pass | Native controls only. The cover preview is a pointer-only duplicate (aria-hidden, tabindex -1) of issue links that are all reachable by keyboard; focus on a link updates it. |
| 2.1.2 No keyboard trap | pass | Tabbed by keyboard: Escape closes the viewer and focus returns. Controls inside the archive.org viewer were not tested. |
| 2.4.1 Bypass blocks | pass | Skip link and landmarks. |
| 2.4.3 Focus order | pass | Show more moves focus to first new result. |
| 2.4.7 Focus visible | pass | Visible outline. |
| 2.4.11 Focus not obscured | pass | No sticky bars. |
| 2.5.8 Target size | pass | Measured on 8 pages at two widths: every link and button outside running sentences is at least 24 px in both directions. The page-number links in search results were a fraction under 24 px tall and now have a minimum height. |
| 1.4.13 Content on hover or focus | pass | The front page's cover preview changes in place on hover or focus; it stays visible, covers nothing and is a duplicate of the issue links. |
| 2.2.2 Pause, stop, hide | n/a | Nothing moves. |
| 3.2.2 On input | pass | Filters only filter. |
| 3.3.2 Labels or instructions | pass | Every field labelled. |
| 4.1.2 Name, role, value | pass | Native controls. |
| 4.1.3 Status messages | pass | role=status. |
| 1.2.2 Captions | n/a | No audio or video. |
| 1.2.3 / 1.2.5 Audio description | n/a | No video. |
| 1.4.2 Audio control | n/a | No sound. |
| 1.3.3 Sensory characteristics | pass | None sensory-only. |
| 1.3.4 Orientation | pass | Fluid layout. |
| 1.3.5 Identify input purpose | n/a | No personal fields. |
| 1.4.5 Images of text | pass | The nameplate is live text styled with CSS; only the logo and the cover scans are images. |
| 2.1.4 Character key shortcuts | pass | None. |
| 2.2.1 Timing adjustable | n/a | No time limits. |
| 2.3.1 Three flashes or below threshold | pass | No flashing. |
| 2.4.2 Page titled | pass | Each page titled. |
| 2.4.5 Multiple ways | pass | Navigation, search, indexes. |
| 2.5.1 Pointer gestures | n/a | No gestures. |
| 2.5.2 Pointer cancellation | pass | Click events. |
| 2.5.3 Label in name | pass | Names contain visible text. |
| 2.5.4 Motion actuation | n/a | None. |
| 2.5.7 Dragging movements | n/a | None. |
| 3.1.2 Language of parts | n/a | English. |
| 3.2.1 On focus | pass | Focus on an issue link swaps the preview picture; no change of context. |
| 3.2.3 Consistent navigation | pass | Same order. |
| 3.2.4 Consistent identification | pass | Same names. |
| 3.2.6 Consistent help | pass | Feedback link in every footer. |
| 3.3.1 Error identification | n/a | No input errors. |
| 3.3.3 Error suggestion | n/a | No input errors. |
| 3.3.4 Error prevention (legal, financial, data) | n/a | Read only. |
| 3.3.7 Redundant entry | n/a | No multi-step process. |
| 3.3.8 Accessible authentication (minimum) | n/a | No sign-in. |

</details>

## Advisory (2)

Optional. These items never block a pass.

| Id | Check | Item | Where | Reference | Suggestion |
|---|---|---|---|---|---|
| `S-84226f` | security | Third-party link without integrity hash: internetarchivecanada.github.io/nuclear-times/assets/style.css | `docs/404.html:11` | A08:2025 · ASVS V3 | Pin an exact version and add integrity="sha384-..." crossorigin="anonymous", or vendor the file into the repository. |
| `S-41a6d3` | security | Third-party script without integrity hash: internetarchivecanada.github.io/nuclear-times/assets/app.js | `docs/404.html:12` | A08:2025 · ASVS V3 | Pin an exact version and add integrity="sha384-..." crossorigin="anonymous", or vendor the file into the repository. |

<!-- explorer-checks:state {"passing": true, "date": "2027-01-01", "commit": "daabad2ac741e8af4f1d02954ca95af66e52eb24", "open": [], "titles": {}} -->
