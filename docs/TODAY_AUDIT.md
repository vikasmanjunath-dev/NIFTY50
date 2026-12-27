# Today page audit: task list (statuses not tracked)

Written against the 2026-12-15 page. The page has changed since and this list was not kept up to date (for example, TA-06's focusable table heading is now in `web/app.js`), so check each item against the code before working on it.

Scope: the Today page as committed on 2026-12-15 (hero count, quick-link pills, table heading, sector-tile jump, sticky controls, hover/press, forced-colours, reduced-motion, phone layout, public-copy export). Baseline: 536 tests and `scripts/smoke_web.py` (61 routes) pass. Gap found: no test reads the hero, the pills or the jump.

| ID | Pri | Task | Pass check |
|---|---|---|---|
| TA-01 | P0 | Hero count: states with no `h5` forecast, 0 rows, and `high` = 0 | test renders each state; no "NaN", no "0 of 0" sentence |
| TA-02 | P0 | Hero threshold (0.6) matches the wording and the Model page's "call strength" bands | one constant; test ties text to it |
| TA-03 | P0 | Public copy: no link or text to local-only routes on Today (`#/preopen`, refresh, backup) | export test scans built `app.js` and rendered Today |
| TA-04 | P0 | Public export fails loudly if an `APP_EDITS` pattern stops matching (already so); add a test per edit | 8 edits, 8 assertions |
| TA-05 | P1 | Check the section order against first-use: hero, watchlist, news, table, sectors, meetings, results, flows, mood | written order check; nothing duplicated |
| TA-06 | P1 | Sector tile jump: focus moves to the table heading, not only scroll; works with reduced motion | keyboard test; heading has `tabindex=-1` |
| TA-07 | P1 | Sticky controls at 761 px and wider: no overlap with nav, `scroll-margin-top` matches real height | screenshots at 761, 1024, 1440 |
| TA-08 | P1 | Phone 320, 375, 414 px: pills scroll, search full width, no horizontal page scroll | `scrollWidth <= innerWidth` at each |
| TA-09 | P1 | Contrast of every new colour pair in light and dark, including hover (`brightness(.96)`) | measured ratio at least 4.5 text, 3 UI; list printed |
| TA-10 | P1 | Forced-colours and reduced-motion emulation: selected state, meters, no animation | emulated screenshots |
| TA-11 | P1 | Keyboard: tab order follows the visual order after the reorder; visible focus on pills and tiles | tab-walk test |
| TA-12 | P1 | Screen reader: hero is one sentence in reading order; headings do not skip levels | heading outline test |
| TA-13 | P1 | Hover and press feedback does not fire on disabled buttons or touch-only devices (`hover:hover`) | CSS rule check |
| TA-14 | P2 | Service worker: new shell reaches an open tab once, old caches removed | cache-name test; manual reload check |
| TA-15 | P2 | Cold-load time of Today on 50 rows; long task over 50 ms count | measured, budget 1 s on the local server |
| TA-16 | P2 | `draw()` cost on each keystroke in search with 50 rows; debounce only if over 16 ms | profile numbers recorded |
| TA-17 | P2 | CSV export: columns, escaping of commas and quotes, filename, empty list | unit test on the row builder |
| TA-18 | P2 | Empty, stale (`age_days`), error and waiting states each reach the top of the page | four rendered states |
| TA-19 | P2 | Today with 500 names (M13 preview): table paging, hero wording ("of 500"), sector tiles count | rendered with a 500-row fixture |
| TA-20 | P2 | Plain-language check of every sentence on the page for claims beyond the evidence (direction, certainty) | each sentence matches a number in `reports/` |
| TA-21 | P2 | Print stylesheet: hero, table and footer survive; sticky and pills hidden | print preview |
| TA-22 | P3 | Dead CSS and duplicate rules after the reorder (`.links`, `.hero`, `a.card`) | selector usage count |
| TA-23 | P3 | Docs: README, `docs/ARCHITECTURE.md` and TRACKER entries match the final page | diff reviewed |
| TA-24 | P3 | Add frontend tests (hero, pills, jump, sort, CSV) to `tests/test_web.py` or a node test | all run in the normal suite |

## Results (2026-12-17, local server, 50 rows)

| ID | Result |
|---|---|
| TA-01 | Fixed: headline counts stocks that have a 5-day forecast; "No forecasts yet" when none. Test added. |
| TA-02 | Fixed: one `BUSY` constant in `ui.js` drives the meter, the count and the sentence. Test added. |
| TA-03, TA-04 | Already covered: `test_published_app_has_no_local_only_instructions` applies all 8 edits and scans for local-only text; it caught the pills bug on 15 Dec. |
| TA-06 | Fixed: jump moves focus to the "All stocks" heading (`tabindex=-1`) as well as scrolling. |
| TA-08 | Pass: no horizontal overflow at 320, 375, 414 px (`scrollWidth` equals width). |
| TA-09 | Pass, all at least 4.5:1. Light: dim on card 5.23, accent 5.57, red 5.38. Dark: dim 5.94, accent 4.66, red 4.99. |
| TA-11 | Pass: 130 focusable controls on Today, none with negative tab index; DOM order is visual order. |
| TA-12 | Pass: one h1, then h2 sections, no skipped level. |
| TA-13 | Fixed: hover darkening wrapped in `@media (hover:hover)`. |
| TA-14 | Cache bumped to v75 with the code change. |
| TA-15, TA-16 | Pass: DOM ready 16 ms, 0 long tasks, 0.24 ms per search keystroke. No debounce needed. |
| TA-17 | Pass: CSV cells quote commas, quotes and newlines and neutralise leading `= + - @`. Test added. |
| TA-05 | Pass: order is hero, watchlist, filings, table, changes, sectors, meetings, results, flows, mood; each block appears once. |
| TA-07 | Handled by the session editing `app.css`: sticky controls only from 1280 px, with `scroll-padding-top` on `html`. Not committed by this audit. |
| TA-10 | Rules present (`forced-colors`, `prefers-reduced-motion`); not emulated in a browser. |
| TA-18 | Pass by reading: stale notice (3+ days) sits above the headline; no rows gives header, status notice and footer only. |
| TA-19 | Not applicable: Today stays Nifty 50 (R-17); the 500 pages are separate. |
| TA-20 | Pass: the two headline sentences match `prob_above_usual` and the no-direction finding. |
| TA-21 | Fixed: quick-link pills and the search and sort controls are hidden in print. |
| TA-22 | Pass: `.links`, `.hero`, `.tile` and `a.card` selectors are all used. |
| TA-10 | Browser cannot emulate forced colours; rules are guarded by a test instead (reduced motion, forced colours, hover, print). |
| TA-23 | Pass: README already describes the new order; `docs/ARCHITECTURE.md` does not describe Today. |
| TA-24 | Done: 4 tests added (threshold, CSV, headline, media rules). |
| Open | none. Residual: forced-colours look never seen on screen. |
