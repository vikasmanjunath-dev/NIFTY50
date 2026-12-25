# Gated study: ranking mid and small caps after costs and limits (T-150, R-16): rule written before the run

Written 2026-12-17, committed before `scripts/study/run_rank_study.py` is first run. Nothing here is shown in the app as a signal, whatever the result.

**Question.** Does a simple cross-sectional ranking of mid and small stocks earn more than the equal-weight group after realistic costs?
Descriptive research only: a pass records evidence, it does not create a forecast or a recommendation.

**Groups (point in time, not today's lists).** From the liquidity universe of `docs/blueprint.md` (funds excluded): by trailing 126-day median traded value
known the day before, ranks 101 to 250 are "mid" and ranks 251 to 750 are "small".

**Two signals only.** S1 = 20-day reversal (minus the last 20-day return). S2 = 126-day momentum skipping the last 21 days.
**Trade.** Every 5th session, rank each group on the close; buy the top tenth, equal weight, at the next session's open; hold 5 sessions; sell at that open.
Compare with the equal-weight whole group over the same days. A name is skipped if it is flagged `suspect` or `limit_day` on the signal day or the entry day
(a price-limit day cannot be traded at the open). Long only: shorting is not assumed.
**Costs.** Charged on turnover each rebalance, per side: mid 0.30%, small 0.60% (brokerage, taxes and market impact, stated assumption).

**Windows.** Dev 2020-07-01 to 2024-06-28; confirm 2024-07-01 to 2025-12-15. From 2025-12-16 on: unopened.
**Measure.** Mean net weekly excess return over the group (top tenth minus group), 95% interval by date-block bootstrap (4-week blocks, 500 reps, seed 0).
**Evidence (four tests: 2 signals x 2 groups).** Net excess above zero with the interval above zero in dev AND confirm, Holm-corrected over the four on confirm.
Otherwise the result is "no evidence" and nothing is built. Reported also: gross excess, turnover, share of weeks positive.
Known bias, stated: survivorship in the data is limited to stocks that stayed liquid; delisted names that fell out are not traded after they leave the universe.
