# Nifty 50 index next-day range: rule written before any run (T-324)

Written 2026-12-25 and committed before `scripts/study/run_index_range.py` was first run. Not changed afterwards.

**Target.** Next session's log(high/low) of the Nifty 50 index. Forecast: its 10% and 90% quantiles (an 80% band).

**Data.** `data/raw/global/nifty.parquet` (Yahoo ^NSEI, from 2008) and India VIX (`data/raw/history/india_vix.parquet`, then
`data/raw/macro_india_vix.parquet`). Sessions with high <= low are dropped. Every input of a row is known at that session's close.

**Baseline.** EWMA (lambda 0.94) of the daily range, turned into a band by the 10% and 90% quantiles of (next range / EWMA) over past rows.

**Candidates (these two only).** Both model log(next range / EWMA) from: log(range/EWMA), log(5-day mean range/EWMA), log(22-day mean range/EWMA),
log(VIX daily volatility/EWMA), absolute close-to-close return over EWMA, absolute opening gap over EWMA.
1. Linear quantile regression.
2. LightGBM quantile regression (200 trees, 7 leaves, learning rate 0.02, minimum 100 rows per leaf).

**Walk-forward.** Refitted at the start of each calendar year on all earlier rows only (expanding window); both the baseline quantiles and the
candidates use the same rows. A row enters training only when its outcome date is before the year being forecast.

| Window | Outcome dates | Use |
|---|---|---|
| Development | 2012-01-01 to 2020-12-31 | pick the one candidate with the lower mean pinball loss |
| Confirm | 2021-01-01 to 2025-12-15 | accept or reject that one candidate |
| Holdout | from 2025-12-16 | opened once, only if the confirm test passes |

**Pass (confirm).** All of: (a) the 95% date-block interval (blocks of 20 sessions, 2,000 draws, seed 0) of the mean pinball loss difference,
candidate minus baseline, is entirely below zero; (b) the candidate's 80% band holds 75% to 85% of outcomes.
**Pass (holdout).** Candidate loss not above the baseline's and coverage 75% to 85%.
Anything else is **null**: no index range figure is shown. The percentage gain is reported; no minimum size is required.

**Already seen.** A different study (`docs/AUC_PLAN.md`, T-020) found a gain for stock ranges on 2021 onwards, so the confirm window is not
untouched as an idea. A forward record would still decide.
