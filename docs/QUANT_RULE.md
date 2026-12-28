# Quant Lens study rule (T-220)

Committed before any loss, beta or co-movement study is run. Design: [blueprint.md](../blueprint.md) §17. Kill rules: [goals.md](../goals.md) K-9, K-11.

## Data windows
| Window | Dates | Use |
|---|---|---|
| Development | 2008-01-01 (loss) or 2021-01-01 (others) to 2024-12-31 | choose settings |
| Confirm | 2025-01-01 to 2025-12-15 | accept or reject |
| Holdout | from 2025-12-16 | opened once, for winners only (T-229) |

Already used before this rule: 2025-26 by `scripts/study/run_portfolio_backtest.py` (mix volatility multiplier) and `scripts/replay_recent.py` (price ranges). The 2026-12-25 probes read data to 2024-12-31 only. So history can reject a mix method but cannot prove it; the forward ledger decides.

## Measures and candidates
| Measure | Baseline | Candidates | Adopt only if |
|---|---|---|---|
| 1-day and 5-day 95% loss, expected shortfall | 250-day historical simulation | EWMA normal, Student-t, filtered historical simulation (stock and pooled residuals) | pinball score gain over the baseline with a 95% date-block interval above 0, and KR9.2 met |
| Mix volatility | forecast volatility with 250-day correlation | EWMA correlation, market and sector factor, each with a level multiplier fitted on the past only | standardised mix moves in 0.9-1.1 and QLIKE not worse (KR9.3) |
| Beta, next 63 days | OLS over 250 days | shrunk toward 1, EWMA | squared error lower with interval above 0 |

## Protocol
- Walk-forward; nothing fitted on data at or after the date it is judged on.
- Intervals by date-block bootstrap, block 20, 2,000 draws, seed 0.
- A stock verdict needs at least 250 observations; others are pooled only.
- KR9.2 as computed (fixed 2026-12-25, before any confirm number was read): on confirm, the 90% date-block interval of the pooled breach rate contains 5%; and of stocks with 250 or more days from 2022-01-01 to the confirm end, at least 90% breach between 2% and 8%. The confirm window alone is under 250 days, so it cannot carry the per-stock test.
- Mixes: 1,000 random equal-weight mixes of 5 to 15 names, seed 0.
- Every run is recorded in [EXPERIMENTS.md](EXPERIMENTS.md), null results included.
- No rule here changes after a confirm number has been read.

## Holdout pass rule (written after confirm was read and before the holdout was opened, 2026-12-25)
One candidate per model, chosen on development. Each is opened once, together, by `scripts/study/run_holdout.py`.
| Model | Candidate | Passes if, on 2025-12-16 to the last stored session |
|---|---|---|
| 1-day 95% loss | `ewma_student5` | 90% date-block interval of the breach rate contains 5%, and mean pinball loss is below the baseline's |
| 5-day 95% loss | baseline `historical_250` | the same breach interval contains 5% |
| Beta, 63 days | shrunk | squared error below OLS |
| Mix volatility | `ewma` with past-only level correction | standardised moves in 0.9-1.1 and QLIKE not above the baseline's |
A candidate that fails is not shown; the baseline stays, with the holdout number beside it. No second run.

## Mix 5-day loss figure (written 2026-12-25 before this study was run)
The figure is k times the level-corrected EWMA mix volatility. Candidates for k: 1.645 (normal), 1.561 (Student-t, 5), and the 5% quantile of
past standardised mix moves (dates whose outcome had ended). Baseline: 1.645 on the uncorrected sample-correlation volatility. Judged on confirm
2025 only: the holdout has been opened and is not reused. Adopt the candidate whose breach rate has a 90% date-block interval containing 5% and,
among those, the lowest pinball loss. An adopted figure is labelled as not yet tested on held-back data.

## Loss figures for the 500 names, by segment (T-302; written 2026-12-25 before this study was run)
**Data.** `bars500.parquet` price returns for today's large, mid and small-cap members. A quarantined day's return is blank. Membership is
today's, so names that fell out of the index are missing; this is likely to flatter the breach rates and is stated with any result.

| Window | Dates | Use |
|---|---|---|
| Development | 2021-01-01 to 2024-12-31 | pick one method per segment and horizon |
| Confirm | 2025-01-01 to 2025-12-15 | accept or reject that method |
| Holdout | 2025-12-16 to the last stored session | opened once, only for what passed confirm |

- Six cells: segment (large, mid, small) by horizon (1 and 5 days). The methods are the five tried on the Nifty 50.
- Picked: the lowest mean pinball loss on development. Nothing is picked again after confirm.
- Passes confirm: the 90% date-block interval of the pooled breach rate contains 5%, and at least 90% of the segment's stocks with 250 or more
  days from 2022-01-01 to the confirm end breach between 2% and 8%.
- Passes the holdout: the same interval condition on the holdout.
- A cell that fails either shows no loss figure (K-9). No second run, no other method tried.
- The interval condition fails a correct method about 1 time in 10, so with six cells one false failure would not be surprising. It is kept:
  withholding a figure is the safer error.

## Mix figures for holdings from the Nifty 500 (F-604; written 2026-12-28 before this study was run)
The Portfolio page's figures use the Nifty 50 model's volatility forecasts, which have no tested counterpart for the other 500-panel names, and
the T-302 loss figures are per stock: they say nothing about a mix. This tests one method for a mix that includes such names. No method is chosen.

- **Method.** Each name's 5-day volatility: EWMA of squared daily returns (weight 0.06, at least 60 days) up to and including the date, times
  the square root of 5. Co-movement: the EWMA correlation of the last 250 sessions (names with 200 or more). Level: the past-only multiplier of
  `eval/mix_risk.py`. Typical swing = that mix volatility; loss passed 1 time in 20 = 1.561 times it (the Nifty 50 mix figure's multiple).
- **Data.** `bars500.parquet` price returns, today's large, mid and small-cap members, quarantined days blank, as in T-302. Rows on or after
  2025-12-16 are dropped before anything is computed: the holdout is not read, and an adopted figure is labelled as not tested on held-back data.
  Today's membership is likely to flatter the result, and this is stated with it.
- **Mixes.** 1000 random equal-weight mixes of 5 to 15 names (seed 0), drawn from each of four groups: all, large, mid, small.
- **Windows.** The multiplier is built from forecast dates from 2021-01-01. Judged on confirm, 2025-01-01 to 2025-12-15, only.
- **Passes** only if, in all four groups, the 90% date-block interval (blocks of 20) of the breach rate contains 5% and the standard deviation of
  the realised move over the forecast volatility is between 0.9 and 1.1. One run. If it fails, no mix figure is shown for these names; the page
  names the holdings it leaves out.
- The live figure uses the group "all" multiplier as of the end of confirm, held fixed.
