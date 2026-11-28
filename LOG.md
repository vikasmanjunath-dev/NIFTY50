# Log (append only)
Assumptions: keep the single main branch the owner asked for earlier (the loop prompt says "work on a branch"); commit locally, push only when asked.

- 2026-11-28 committed pending live-record work; 389 tests; 9e3e253
- 2026-11-28 B-01 fixed; 393 tests; 0f24c6a
- 2026-11-28 B-02 fixed; 394 tests; 665cf73
- 2026-11-28 B-03 B-04 fixed, seen at phone width; 395 tests; bb69660
- 2026-11-28 B-05 fixed; fuzzed /v3 posts; bf3df97
- 2026-11-28 B-06 fixed; 398 tests; cf71b75; forecast status OK, 50 stocks, 61 routes checked, 0 failed
- STATUS done: 6 bugs; in progress: none; blocked: backup destination, launchd install, human labels (owner); open bugs: 0 known; next: H-06
- 2026-11-28 H-06 H-07 done (B-07..B-09); 400 tests; d2ef846
- 2026-11-28 H-08 done (B-10); 401 tests, 61 routes ok; c4d04fa
- STATUS done: 10 bugs; in progress: none; blocked: X-01..X-03 (owner); open bugs: 0 known; next: H-09, H-10
- 2026-11-28 reprioritised H-11 and H-13 above H-09 (more user value)
- 2026-11-28 H-11 routes timed: /api/record 161 ms every call -> 1 ms cached; first /api/system 1.2 s after start (cold price load, left); 402 tests; 09e3c9a
- 2026-11-28 H-13 dark theme: every text colour >= 4.5:1; no change needed
- 2026-11-28 H-14 done: first /api/system 1.2 s -> 0.23 s (measured on a running server); console 404s were from the earlier bad-address test; 403 tests; d047af3
- 2026-11-28 pushed 4 commits (owner asked)
- 2026-11-28 H-15 B-11 fixed; 8abc68b
- 2026-11-28 H-16 lint (own ast check; no linter installed) and security grep: no security findings; unused imports removed; 405 tests, 61 routes ok; 8e318f1
- 2026-11-28 T-004 publish guard; red then green (tests/test_publish_guard.py); not committed
- 2026-11-28 T-003 T-005 T-008 T-010 T-016 done; 415 tests, 61 routes; not committed
- 2026-11-28 T-017 B-12 fixed; b285e3d
- 2026-11-28 T-012 ledger anchor; export built locally and checked; 417 tests; faa5c87
- 2026-11-28 assumption: T-014 (split app.js) parked; effort and breakage risk outweigh value now
- STATUS done: T-003 T-004 T-005 T-008 T-010 T-012 T-016 T-017; in progress: T-009 (calendar); blocked: T-001 T-006 T-007 T-013 T-015 (owner); open bugs: 0 known; next: owner items
- 2026-11-28 T-001 iCloud backup verified; T-013 licence; T-015 fresh install 418 pass (798 MB env, deleted); B-13 B-14; CI added
- 2026-11-28 T-014 split; browser pass caught a dropped import the tests missed, test added; 14 local pages and 6 exported pages checked; 420 tests; a01808b
- 2026-11-28 B-15 fixed before T-007 is installed; 421 tests; 64b6d2a
- 2026-11-28 pushed; T-006 GitHub run 46146821439 success
