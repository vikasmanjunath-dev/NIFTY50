# Backlog 5 (2026-12-26 night): find what breaks, then polish

Work on `agent/build4`; each batch is tested, committed, merged into `main` and pushed. Bugs go to `BUGS.md`.
Nothing here touches the frozen forecast model (D-009), publishes the snapshot site or changes a study rule.

## What the brainstorm started from
- The evidence is the product: a forecast date lost on Monday cannot be recovered (KR2.1, KR10.2). Anything that can stop the evening run ranks first.
- The evening run takes about 19 minutes awake (2026-12-25 log); the hours-long runs were sleep. Speed is not the gap.
- Screens were checked while everything worked. They have not been checked while things fail.
- A figure shown on two pages must be the same figure.

## A. Monday's run (highest)
1. Full `daily_refresh.py` in the worktree with tonight's code (no backup folder there, notifications stubbed)
2. `preopen` job and intraday shakedown the same way
3. A second run straight after adds nothing to any ledger
4. Kill the run half way; the next one recovers (locks, partial files)
5. Run with the network blocked: fails loudly, keeps every file

## B. Screens under failure
6. Each API failing (500, unreachable, not JSON) on each page: plain message, no raw parser text, a way to retry
7. Damaged browser storage on every page
8. Fast page switching never leaves the wrong page
9. Server stopped and restarted while a page is open
10. Offline with the service worker: shell loads and says why there are no numbers

## C. One number, one value
11. Today list, stock page, compare, sector, portfolio, report, summary and CSV agree for all 50
12. Portfolio figures recomputed independently from the price files
13. Nifty 500 page figures against the bar store

## D. Interaction
14. Press every button, select, tab and disclosure on every page; no page errors
15. Every form with empty, negative, huge and pasted junk input
16. Keyboard only: reach everything, focus visible, dialogs close with Escape
17. Widths 320, 768 and 1920; text zoom 200%
18. Contrast measured in light and dark

## E. Year change
19. App and jobs with the clock set to 2027-01-01, 01-02 and 01-04
20. Wording that reads wrongly across the year boundary

## F. Upkeep
21. Slowest tests (full run 8 min to 38 min under load)
22. Modules under 80% coverage
23. `STATE.md`, `OPERATIONS.md` and README match what was changed
24. CI warnings

## Left to the owner
Public snapshot take-down (R-03, due 2027-01-01 without written permission), catch-up job and wake time, labelling, second-machine restore, question diary.
