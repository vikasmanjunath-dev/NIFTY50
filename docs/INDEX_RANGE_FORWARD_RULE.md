# Nifty 50 index range: forward record rule (F-308)

Written 2026-12-27 and committed before `scripts/record_index_range.py` existed or any row was logged. Not changed afterwards.
Follows [INDEX_RANGE_RULE.md](INDEX_RANGE_RULE.md); background in [reports/index_range_display.md](reports/index_range_display.md).

**Logged each session, before the next open.** The 80% band (10% and 90% quantiles of next-session log(high/low)) from the linear model and
from the EWMA baseline, built as in the study: refitted on rows whose outcome ended before 1 January of the forecast year.

**Store.** `data/processed/index_range_ledger.jsonl`, its own append-only hash chain. One row per data date. A row made at or after
09:15 India time on the first weekday after its data date is marked `late` and never counts.
