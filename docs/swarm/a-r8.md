# Swarm 8, tester a

Real app on a data copy (server with --quant on port 8710), Chrome at 375 and 1024 px: every page, all desk cards, forms, uploads, downloads, dark theme and larger text. Covers the screens earlier rounds marked not viewed: F-403 with a due journal entry, F-604 whole mix, multi-file trade book, starred Nifty 500 names, F-605 links, F-033 note.

| ID | Task | Evidence |
|---|---|---|
| SW8-A1 | 375 px: sheet button over its back link; report values cut off; label below its value on the stock page; squeezed group names and jump buttons; watchlist requested a stock page each Nifty 500 star does not have | tests/test_narrow_layout.py |
| SW8-A2 | Trade-book losses read "₹-7,775"; limit rows cut off; larger text pushed figures off rows; refresh steps repeated; activity dates read day/month; "both start" above four charts; "these 1" | tests/test_narrow_layout.py |
| SW8-A3 | Today's journal and limit notices overlapped; the same limit could be saved twice; My summary cut off the latest filing at 1024; card headings touched the edge | tests/test_narrow_layout.py |

Seen, not changed:
- Holdings cannot be added for a Nifty 500 stock on screen (file, paste, picker and trade book all refuse); the whole-mix figures for them need a restored saved list. New feature, not a fix.
- The Ask page's off check and bad uploads show one 404 or 422 line in the browser console. Expected replies.
