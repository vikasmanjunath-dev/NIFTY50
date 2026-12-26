# Backlog 4 (2026-12-26): long queue, no owner decision needed

Work happens on branch `agent/build4` in `.claude/worktrees/build4`. Nothing is pushed, merged or published.
Status: open unless marked. Found bugs go to `BUGS.md`.

## A. Time-critical (year change)
1. 2027 dates and exchange holidays in refresh, ledgers, ages and "next session"
2. Every hard-coded year or date in code: will it go wrong on 2027-01-01?
3. Scheduled jobs: behaviour on a holiday and on the first 2027 session
4. Calendar and meetings pages across the year boundary

## B. From backlog 3
5. Review the parts of the 2026-12-25/26 diff the first review only skimmed
6. Time the slowest tests and speed them up (full run: 8 min 51 s on 2026-12-26)
7. Time each page and API route; fix any over 2 s
8. Run the app without `--quant` and check every page
9. Fresh clone: follow the README from nothing
10. Cover `ops/disk.py` and other modules under 80%
11. Every CLI prints help and exits without doing work
12. Damaged or missing data files on every route
13. Re-verify the hash chains and the backup restore
14. Remove code nothing calls
15. Public export: check again for personal data

## C. Correctness sweeps
16. Every POST route: oversized, empty, wrong type, non-UTF-8 input
17. Every query parameter: huge, negative, NaN, repeated
18. Concurrent writes to every file the server writes
19. Non-atomic writes anywhere data is persisted
20. Broad `except` blocks that hide failures from the run log
21. Time zone: every `today()`/`now()` call uses IST where a session date is meant
22. Division by zero and NaN reaching JSON responses
23. CSV exports: formula guard and encoding on every export
24. HTML injection: every place file or user text reaches the DOM
25. Server binds locally only; host header and cross-site POST protection

## D. Screens
26. All pages at 375 px: overflow
27. Keyboard only: every control reachable, focus visible
28. Contrast, light and dark
29. Empty states: no holdings, no journal, no ledger
30. Server stopped mid-use: messages and recovery
31. Print layout of the monthly report

## E. Tests
32. Tests that cannot fail (assert nothing, or only that code ran)
33. Tests that touch the real home folder, iCloud, network or clock
34. Tests that depend on local data files (would fail on CI)
35. CI workflow matches how tests are run here
36. Deprecation warnings (370 in one run)
37. NumPy divide warnings in the robustness tests: a real edge case?

## F. Documentation
38. README commands all run as written
39. API table matches the routes
40. Operations page matches the launchd plists
41. Broken relative links in every Markdown file
42. TRACKER, PLAN and STATE counts agree

## G. Upkeep
43. `requirements.txt` matches imports
44. Disk use of `data/` and what may be rotated
45. Long functions and duplicated logic in routes and page modules
46. Lint pass for unused imports and variables

## Waits for the owner (not in this queue)
Public copy take-down (R-03: due 2027-01-01 without written permission), labelling, restore on a second machine, question diary, repeating wake, branch choice.
