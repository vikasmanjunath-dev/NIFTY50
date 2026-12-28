# Nifty 50 index range: forward record rule (F-308)

Written 2026-12-27 and committed before `scripts/record_index_range.py` existed or any row was logged. Not changed afterwards.
Follows [INDEX_RANGE_RULE.md](INDEX_RANGE_RULE.md); background in [reports/index_range_display.md](reports/index_range_display.md).

**Logged each session, before the next open.** The 80% band (10% and 90% quantiles of next-session log(high/low)) from the linear model and
from the EWMA baseline, built as in the study: refitted on rows whose outcome ended before 1 January of the forecast year.

**Store.** `data/processed/index_range_ledger.jsonl`, its own append-only hash chain. One row per data date. A row made at or after
09:15 India time on the first weekday after its data date is marked `late` and never counts.

**Decision.** Once, at 250 rows that are not late and whose outcome is known (no earlier look decides anything). Pass needs both:
(a) the 95% date-block interval (blocks of 20, 2,000 draws, seed 0) of mean pinball loss, linear minus EWMA, is entirely below zero;
(b) the linear band holds 75% to 85% of outcomes. Anything else is null and nothing is shown. A pass allows a local-only, labelled
80% range estimate with its measured coverage and no direction.
