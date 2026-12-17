# Unseen-stock test: rule written before any run (T-136, KR7.1, R-16)

Written 2026-12-16, committed before `scripts/run_vol_unseen.py` was first run. Not changed after the run.

**Question.** Does the frozen Nifty 50 5-day volatility model keep its skill on stocks it never trained on?

**Model.** The live 5-day classifier recipe (`blend` of HAR logistic and shallow LightGBM, same features), fitted on Nifty 50 rows only:
the 2008-2020 history plus 2021, with an embargo so no training outcome reaches 2022. Never refitted on a new stock.
Two variants, both fixed now: A = without announced results dates (primary, needs nothing new); B = with them (T-156), run only if
dates are found for at least 80% of the stocks scored.

**Scored rows.** Stocks that were never in the Nifty 50 and were in the point-in-time liquidity universe that day (funds excluded),
dates 2022-01-03 to 2025-12-15, quarantined days (`suspect`) removed. Segment = today's official list: large (Nifty 100 without the 50),
mid (Midcap 150), small (Smallcap 250). Stocks no longer on a list are reported as `other`, not judged.
**The last 12 months (from 2025-12-16) are held out and not touched by this run.**

**Measure.** Pooled AUC of `prob` against "next 5-day volatility above the stock's own trailing median", per segment, with a 95% interval from a
date-block bootstrap (blocks of 20 days, 500 repetitions, seed 0). Holm correction over the three segments for H0: AUC <= 0.55.

**Decision (K-5).** Per segment: AUC >= 0.65 and Holm-adjusted p < 0.05 -> KR7.1 met, forecast allowed.
0.55 <= AUC < 0.65 -> forecast allowed, labelled weaker. AUC < 0.55 (or interval lower end below 0.55) -> no forecast for that segment.
If variant B beats A, it is adopted only when the interval of the difference is above zero. No other variant is tried before the holdout is opened.

## Outcome (2026-12-17, T-154)

Run once under this rule (`reports/vol_unseen.json`): variant A pooled AUC large 0.674, mid 0.662, small 0.657, every Holm-adjusted p below 0.001,
every interval's lower end above 0.635: no segment is removed (K-5 not triggered). Variant B (announced dates for 97% of stocks) adds 0.009 to 0.014
with intervals above zero in each segment, so the 500 track uses it. Keep-or-drop verdict per segment: keep large, mid and small.
Weaker spots recorded, not hidden: ranking stocks within one day is 0.59 to 0.61, and 2023 and 2024 are the weakest years (0.61 to 0.63).
