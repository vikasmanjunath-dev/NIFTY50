# Intraday studies: rule written before any study (T-167, R-20, KR8.4, D-013)

Written 2026-12-20, committed before the first intraday study script exists. It binds every study under M15 and M16
(volume clock T-172, range clock T-173, day type T-174, opening range T-175, VWAP T-176, volume spikes T-177, pattern grid T-184/T-185,
direction T-187). Results are descriptive context. A pass records evidence; it never creates a signal, an order or buy/sell wording (R-18, D-013).
Failures are logged with successes in `docs/AUC_PLAN.md`.

## 1. Data windows (fixed now, by calendar)
| Store | Names | Span | Use |
|---|---|---|---|
| Research set (public minute data) | 59 | 2022-01-03 to 2026-11-13 | the only store long enough for fit, confirm and holdout |
| Yahoo 5m / 15m (daily refresh) | ~500 | from 2026-09-21, 60 sessions rolling | live panels and early look; **no holdout is possible** |

Research set: **fit** 2022-01-03 to 2024-12-31 · **confirm** 2025-01-02 to 2025-11-13 · **holdout** 2025-11-14 to 2026-11-13 (last 12 months,
untouched; opened once per study family, at its end; months after 2026-11-13 are appended to the holdout, never to fit).
A 5-session purge sits before each boundary and bars never cross a boundary. Walk-forward splits come from `eval/intraday_stats.purged_walk_forward`.
The Yahoo store has under 12 months, so **no result on it can pass E3** (section 4): it may support E0 to E2 and live context, nothing stronger.

## 2. Grid (pattern and rule studies)
Cell = pattern or rule × timeframe (3m, 5m, 15m) × time bucket (09:15-10:00, 10:00-11:30, 11:30-13:30, 13:30-15:00, 15:00-15:30)
× segment (Nifty 50, Midcap 150, other Nifty 500). Patterns and rules are listed in `docs/PATTERNS.md` before the run; none is added after seeing results.
Primary outcome: net return from the close of the signal bar to the close of the 3rd bar after it, long and short measured separately (shorting is
a measurement, not an assumption that it can be done). Secondary (descriptive only, outside the test): +1 and +6 bars, hit rate with Wilson interval,
maximum favourable and adverse excursion.
A cell needs **n ≥ 100 signals on ≥ 30 stocks**; fewer is E0 and is published but kept out of the test family.

## 3. Costs and baseline
Net = gross minus round-trip cost from `features/intraday_costs.py` (T-168: dated statutory charges, brokerage input, spread proxy, impact for the
stated size). No cost table, no study. Baseline for every cell: a permutation null matched on time bucket and volatility tercile
(`day_permutation_pvalue`, 2,000 shuffles of signal labels across days within a stock, seed 0). Intervals: day-block bootstrap, 2,000 resamples, seed 0, 95%.

## 4. Evidence classes (printed with n and interval on every stock-level number)
- **E0** n < 100 or < 30 stocks. Shown greyed with its n.
- **E1** no measurable effect: net mean interval contains zero in fit.
- **E2** significant before costs (BH-FDR 5% across the family), net of cost not above zero or not confirmed.
- **E3** all of: (a) BH-FDR 5% across every eligible cell of the family on fit; (b) on confirm, net mean > 0 with the interval above zero, Holm-corrected over the cells that passed (a);
  (c) on the holdout, opened once, net mean > 0 with the interval above zero. Only E3 may say "worked", and even E3 is not advice.
Cells selected on confirm are never re-tuned afterwards.

## 5. Clock and range studies (KR8.2, KR8.3)
Walk-forward on fit and confirm; holdout opened once. Adopted into live panels only if, on confirm AND holdout:
- Volume (T-172): 80% interval covers 75% to 85% in every segment, and absolute error is ≥ 10% below ADV × static profile, interval above zero by date-block bootstrap.
- Range (T-173): pinball loss of the remaining-day 10/50/90 quantiles is ≥ 3% below the better of time-profile × ATR and EWMA at 10:30 and 13:00, interval above zero.
Otherwise the baseline is shown and the failure is recorded. Day type (T-174) and spike (T-177) studies use the same two windows and a ≥ 3% / interval-above-zero test against their stated baseline.

## 6. Direction (T-187)
Gated, null expected (earlier intraday direction AUC 0.51). Reported only if E3 holds AND the holdout AUC lower bound exceeds 0.50 net of cost. Otherwise recorded as "no evidence" and nothing renders.

## 7. Look-ahead and survivorship
Completed bars only (`aggregate(..., now=...)`). Every feature must equal its value recomputed on data truncated at that bar (T-178) before it enters a study.
Bars flagged by T-164 (frozen runs, bad OHLC) and limit-day entries are excluded and counted. Known bias, stated: the research set is 59 names that exist
today; names delisted before 2026 are absent, so results describe survivors.

## 8. Reporting
Every cell, null included, goes to `reports/pattern_evidence.json` with n, stocks, share of stock-days, interval and class. Counting rule: cells tested = cells published.
