# 500-track forward grading: rule written before any forward outcome was scored (T-306)

Written 2026-12-25 and committed before `scripts/study/report_forward500.py` was first run. Not changed afterwards.

**Question.** On forecasts recorded in `data/processed/vol_ledger500.jsonl` before their outcome could start, does the 5-day model still rank well
enough per segment to keep showing it (K-5, KR7.1)?

**Rows.** Matured records only, graded by the one rule in `ops/vol_forecast.py`. Records written after the next session opened are excluded (D-015).
Segment = the stock's latest segment in the 500 price store (large, mid, small). Nifty 50 names are not in this ledger.

**Measure.** Pooled AUC of `prob` against "above usual" per segment, with a 95% interval from a date-block bootstrap (blocks of 20 data dates,
2,000 draws, seed 0).

**When it may be judged (per segment).**
| Matured in-time data dates | What the report shows |
|---|---|
| under 20 | counts only, "not yet" |
| 20 to 59 | counts, AUC without a verdict |
| 60 or more (three blocks) | AUC, interval and the K-5 verdict |

**K-5 verdict.** As in `docs/UNSEEN_RULE.md`: AUC below 0.55, or interval lower end below 0.55, means no forecast for that segment.
AUC of 0.55 to under 0.65 means keep, labelled weaker. AUC 0.65 or more means keep (KR7.1 met).
