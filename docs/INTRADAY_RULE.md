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

## 9. T-184 pattern grid and T-187 direction gate: specifics (added 2026-12-20, before the first run of either; sections 1 to 8 unchanged)
**Data actually available.** Only daily summaries of the 59-name minute set were saved (`scripts/oneoff/backfill_intraday.py` writes nothing else), so no fit, confirm or holdout split exists locally.
Both studies therefore run on the Yahoo 5m and 15m store (every session present at run time, ~500 names, daily bars for tags, ADV and volatility) as one window. By section 4 **no cell can pass E3**:
the best class is E2. Re-run unchanged on the 59-name minute data (needs a new download, owner's decision) or once the archive holds 12 months, with sections 1 and 4 applied.
**Grid (T-184).** 20 patterns of `docs/PATTERNS.md` × timeframe 5m and 15m (3m: 7 sessions of 1-minute data, left out and counted) × the five buckets of section 2 (by signal-bar start) × segment Nifty 50, Midcap 150, other
(`data/intraday_tags.py`). A signal needs a 20-bar yardstick. Bars failing `data/intraday_quality` (bad OHLC, duplicates, frozen runs) are dropped and counted; a bar starting 15:15 to 15:25 is never a signal or an exit (source-limited, T-205).
**Outcome.** Return from the signal bar's close to the close of the bar that starts three bars later (+15 minutes on 5m, +45 on 15m) in the same session; that bar must exist. Net = ±return − cost, long and short reported separately.
**Cost per round trip** = statutory charges for a ₹1,00,000 order (`features/intraday_costs.charges`, table as of 2026-12-20) + the stock's Corwin–Schultz spread (per-session mean over the store) + 2 × impact (coef 0.5, 20-session daily volatility and median traded value). One constant per stock.
**Test per eligible cell** (n ≥ 100 signals on ≥ 30 stocks; else E0, published). Excess = flagged return minus the mean of all bars in the same timeframe, bucket, segment and volatility tercile (yardstick ÷ close).
Stage 1: day-clustered t-test of the excess, two-sided, screen p < 0.01. Stage 2: for screened cells the section 3 permutation (2,000 shuffles, seed 0); final p = that p, else 1 (a screen can only make the family more conservative).
BH-FDR 5% over all eligible cells, one two-sided test per cell (long and short share the same gross excess). Class: E1 not significant · E2 significant. A 95% day-block bootstrap interval (1,000 resamples) of net return is published for both sides, with a flag when the favoured side's interval is above zero.
**Direction gate (T-187).** Bullish = hammer, dragonfly_doji, bull_marubozu, bull_engulfing, bull_harami, piercing, morning_star, three_soldiers; bearish = shooting_star, bear_marubozu, bear_engulfing, bear_harami, dark_cloud, evening_star, three_crows
(others carry no direction). Tests, on the same outcome: **D1** bars with exactly one direction among flagged patterns (5m and 15m); **D2** 5m bars with |alignment score| ≥ 0.75, direction = its sign; **D3** 5m bars where D1 and D2 agree.
Metrics per test: AUC of the direction against the sign of the return (gross), and against the net-decisive sign (long wins net if return > cost, short if < −cost, other bars dropped), day-block bootstrap interval (1,000), and the net win rate of the signalled side. BH-FDR 5% over the four tests on the gross AUC.
Verdict per section 6: nothing renders unless E3. On this store the verdict is fixed in advance as "no evidence, E3 unreachable"; numbers are published for the record and for the K-4 comparison (earlier AUC 0.51).
**Look-ahead gate.** `eval/lookahead.truncation_check` must pass on `detect` (real store sample) before the grid runs; the alignment score is covered by its truncation test.

## 10. T-173 range clock: specifics (added 2026-12-20, before the first run; sections 1 to 9 unchanged)
**Data and window.** Yahoo 5m store and daily bars, as in section 9: one window, so the section 5 pass line can be tested walk-forward only; confirm and holdout do not exist, nothing is adopted into panels, the result is context.
**Snapshots.** 10:30, 11:30, 13:00: bars starting before the snapshot are known. Target = high-low range of bars starting from the snapshot to 15:10 (the closing slots are source-limited, T-205) divided by the close at the snapshot and by ATR (mean of the previous 14 sessions' true range ÷ close, daily bars). A row needs 95% of those bars present and of the bars before the snapshot.
**Quantiles** 0.1, 0.5, 0.9; loss = mean pinball over the three, in ATR units.
**Baselines.** A time profile × ATR: per snapshot and segment, the empirical quantiles of the target over earlier sessions. B EWMA: the same with the ratio to the stock's 60-bar EWMA of 5m range ÷ close (last completed bar), rescaled by EWMA ÷ ATR. "The better of the two" is chosen per snapshot and segment on the test days (this favours the baselines).
**Candidate.** LightGBM quantile models (150 trees, 15 leaves, learning rate 0.05, 200 rows per leaf), features: log ATR, log EWMA range, range so far ÷ ATR, absolute return so far ÷ ATR, market median of range so far, snapshot, segment. Crossing quantiles are sorted. Conformal variant (CQR): the last 8 training sessions are held out; the 10 to 90% band widens by the 80th percentile of max(q10 − y, y − q90) per snapshot.
**Walk-forward.** Test sessions from the 31st; refit every 5 sessions on all earlier sessions less the 8 for calibration; baselines use sessions before the block. Segments as section 9.
**Pass line (KR8.3, section 5).** Candidate pinball ≥ 3% below the better baseline at 10:30 and 13:00 with the 95% day-block interval (1,000 resamples) of the relative gain above zero, pooled over segments; per-segment rows and 80%-band coverage (target 75 to 85%) are published. Whatever the result, it is recorded in `docs/AUC_PLAN.md`.

## 11. T-172 volume clock: specifics (added 2026-12-20, before the first run; sections 1 to 10 unchanged)
**Data and window.** As section 10: Yahoo 5m store, one window, walk-forward only; confirm and holdout do not exist, nothing is adopted, the result is context.
**Target.** Body volume of the session = summed 5-minute volume of the 72 slots 09:15 to 15:10 (the closing slots are source-limited; the 09:15 bar misses the opening auction, so this is about 95% of the exchange's daily volume, T-171). A session needs all 72 slots. Snapshots 10:30, 11:30, 13:00; V = volume of bars starting before the snapshot.
**Inputs.** ADV = mean body volume of the stock's previous 20 sessions in the store (at least 10). Static profile share s = median over the previous 60 sessions (at least 10) of V ÷ body volume at that snapshot. RVOL = V ÷ (ADV × s).
**Baselines** (the plan's "ADV × static profile"): A ADV alone; B static-profile extrapolation V ÷ s. Each gets an 80% interval from the 10th and 90th percentiles of its own past ratio (target ÷ forecast) per snapshot and segment over earlier sessions; the better baseline is chosen per snapshot and segment on the test days (favours the baselines).
**Candidate.** LightGBM quantile models (10/50/90) of log(target ÷ ADV), hyperparameters of section 10; inputs: log RVOL, log s, log(mean body volume of the last 5 sessions ÷ ADV), market median of log RVOL that day and snapshot, absolute return so far ÷ ATR, range so far ÷ ATR, snapshot, segment. Conformal variant: the last 8 training sessions are held out and the 10 to 90% band widens in log space by the 80th percentile of max(log q10 − log y, log y − log q90) per snapshot.
**Walk-forward.** Test sessions from the 31st (of sessions that have ADV), refit every 5 sessions; baselines use sessions before the block.
**Pass line (KR8.2, section 5), judged at 10:30 and published for all three snapshots.** (a) 80% band covers 75 to 85% in every segment; (b) mean absolute percentage error of the median is at least 10% below the better baseline's, 95% day-block interval (1,000 resamples) of the relative gain above zero, pooled over segments. Both are recorded in `docs/AUC_PLAN.md` whatever the result.

## 12. T-175 opening range and gap: specifics (added 2026-12-20, before the first run; sections 1 to 11 unchanged)
**Data and window.** As sections 9 to 11: Yahoo 5m store, one window, no confirm or holdout: best class E2, nothing adopted.
**Definitions** (completed 5-minute bars; the 09:15 bar's prices are usable). OR15 = high and low of the first 3 bars, OR30 of the first 6. Scanning bars after the range, on closes: **break up** = first close above the OR high, **break down** = first close below the OR low; **fail** = the first close back inside the range within 3 bars after that break (flagged at that bar); **retest** = the first bar within 6 bars after the break whose low reaches the OR high (high reaches the OR low for a down break) and whose close stays beyond it. **Gap** = 09:15 open ÷ previous close − 1, in ATR units (section 10); **gap up** if ≥ +0.5 ATR, **gap down** if ≤ −0.5 ATR, flagged at the 09:20 bar. A flag at a bar reads only bars up to it (a missing bar can only delay a first break).
**Evidence grid.** The 14 flags (OR15 and OR30 × break, fail, retest × up, down; gap up, gap down) are tested exactly as section 9 (outcome = return to the close of the bar starting three bars later, net of the stock's cost, matched baseline by bucket, segment and volatility tercile, two-stage test, BH-FDR 5% over this family, classes E0 to E2). Long and short are both reported; the expected fades (fail, gap) are read from the favoured side.
**Descriptive tables** (complete sessions only: all 72 body slots present; no tests, 95% day-block intervals): OR width ÷ ATR quantiles by segment; share of sessions with an up break, a down break, both, none; median minutes from the end of the range to the first break; fakeout rate and retest rate given a break; gap fill rate by gap bucket in ATR (≤ −1, −1 to −0.5, −0.5 to −0.2, 0.2 to 0.5, 0.5 to 1, ≥ 1) where filled = price trades back to the previous close by 15:10, with the median minutes to fill.
Nulls are published like the rest (cells tested = cells published).

## 13. T-174 day type and intraday HAR-RV: specifics (added 2026-12-20, before the first run; sections 1 to 12 unchanged)
**Data and window.** As sections 10 to 12: Yahoo 5m store, one window, walk-forward from the 31st session, refit every 5 sessions; no confirm or holdout, so nothing is adopted and the result is context. A session needs all 72 body bars (09:15 to 15:10).
**Day type (label, fixed here; uses the whole day, so it is a target and never a feature).** m = close of the 09:40 bar ÷ open − 1 (first 30 minutes), r = close of the 15:10 bar ÷ close of the 09:40 bar − 1, ER = |close 15:10 − open| ÷ (day high − day low), ATR as section 10. In this order: **reversal** if |m| ≥ 0.25 ATR, sign(r) = −sign(m) and |r| ≥ |m|; else **trend** if ER ≥ 0.5; else **range**.
**Inputs at 09:45 (first six bars only):** |m| ÷ ATR, |gap| ÷ ATR, gap ÷ ATR × sign(m) (gap in the direction of the move), first-30-minute range ÷ ATR, ER of the first 30 minutes, log(first-30-minute volume ÷ its mean over the previous 20 sessions, at least 10), market median of |m| ÷ ATR that day, log ATR, segment.
**Models.** Base rate: training-session class frequencies per segment (the generous baseline). Candidates: multinomial LightGBM (section 10 hyperparameters) and multinomial logistic regression (standardised inputs, C = 1). **Metrics:** multiclass Brier score (sum over the three classes), log loss, one-vs-rest AUC per class with 95% day-block intervals (300 resamples). **Pass line (section 3):** Brier at least 3% below the base rate, 95% day-block interval (1,000 resamples) of the relative gain above zero, pooled over segments; per-segment rows are published.
**Intraday HAR-RV.** Target = log of the rest-of-day realised variance (sum of squared 5-minute log returns of bars 09:45 to 15:10; the first bar's return is from its open). Candidate = OLS on log RV of the first 30 minutes, log of the previous session's full-day body RV, and log of its 5- and 20-session means (at least 10 sessions of history), fitted on all earlier sessions. Baseline = log of the mean rest-of-day RV of the previous 20 sessions plus the training mean residual (bias-corrected, generous). **Pass line:** mean squared error at least 3% below the baseline, 95% day-block interval above zero, pooled; per-segment rows published.
Both results go to `docs/AUC_PLAN.md` whatever they are.

## 14. T-177 volume spikes and absorption: specifics (added 2026-12-20, before the first run; sections 1 to 13 unchanged)
**Supersedes the unrun draft `scripts/study/run_spike_study.py` (d553183)**, which compared next-bar range ÷ this-bar range against all other bars: a spike bar is large, so that ratio falls by regression to the mean alone, and bars of other slots are not comparable. This section fixes the outcome and baseline instead.
**Data and window.** Yahoo 5m store, one window; sessions from the 21st on (the profile needs 20 earlier sessions); no confirm or holdout, so best class E2 and nothing is adopted.
**Flags (section features/intraday_spikes.py).** Volume profile per stock and slot = median and 1.4826 × MAD of volume over the up to 60 earlier sessions (at least 20 present), slot usable when volume is zero in at most 20% of those sessions. Bar flagged **spike** when (volume − median) ÷ MAD ≥ 3; **absorption** = spike with high − low ≤ the stock's median range for that slot (same window); **wide spike** = spike that is not absorption. Slots 09:15 and the closing slots (15:15 and later) never flag; the next bar must be a body slot (up to 15:10) of the same session.
**Outcome.** y = ln(next-bar range ÷ the stock's median range for the next slot over the same earlier sessions), i.e. range expansion against what is usual for that time of day. Excess = y minus the mean y of non-spike bars in the same slot and segment.
**Grid.** 3 groups (spike, absorption, wide spike) × 5 time buckets (section 9) × 3 segments = 45 cells, plus 3 pooled rows (all buckets and segments); every cell published. Cells with fewer than 100 flags or 30 stocks are E0. Others: day-clustered t screen at p < 0.01, then the day permutation test (2,000 shuffles), BH-FDR 5% over the screened-or-not eligible cells of the 45; E2 = survives, else E1. 95% day-block bootstrap interval (1,000) of the mean excess for every eligible cell.
**Descriptive for the three pooled rows (no test):** flag rate per bucket; median and share above one of next-bar range ÷ spike-bar range (the draft's metric, reported with its regression-to-the-mean caveat); mean excess of the three-bar-ahead range (sum of the next three bars' ranges ÷ sum of their slot medians, log).
No direction outcome and no trading cost (descriptive range context, D-013); nulls are published like the rest.

## 15. T-185 context filters on the pattern grid: specifics (added 2026-12-20, before the first run; sections 1 to 14 unchanged)
**Data and window.** As section 9: Yahoo 5m store (the 15m and 3m grids are left out and counted), one window, no confirm or holdout: best class E2, nothing adopted.
**Contexts (all read at the signal bar from that bar and earlier bars only).** (1) **volume spike**: bar volume at least 3 robust deviations above the stock's median for that slot over up to 60 earlier sessions (section 14 profile, at least 20 sessions, slot usable). (2) **above VWAP** / (3) **below VWAP**: close above / below the session VWAP of typical price (high + low + close) ÷ 3, defined once the stock has traded. (4) **trend up** / (5) **trend down**: the 5m trend state of T-186 (EMA20 with its slope, +1 / −1, from the 20th bar). (6) **day high** / (7) **day low**: the bar's high at least (low at most) every high (low) of the session so far including the bar, and at least six bars into the session.
**Grid.** 20 patterns × 7 contexts × 5 buckets × 3 segments = 2,100 cells, every cell published. A cell is the pattern signals that fall in the context. **The baseline is context-matched**: the excess is the signal's return minus the mean return of all bars in the same context, bucket, segment and volatility tercile, so a context's own drift never counts as a pattern effect. Outcome, costs, minimum n 100 and 30 stocks (else E0), day-clustered t screen at p < 0.01, permutation test (2,000 shuffles) for screened cells, class rules, net-of-cost intervals: as section 9. **One BH-FDR 5% family over all eligible cells of the 2,100.**
**Context alone (descriptive, no test).** For each context: bars, stocks, mean gross 15-minute return in bps and its 95% day-block interval against the all-bars baseline of the same bucket, segment and tercile, and the share of bars in the context.
Direction gating (T-187) is not repeated here. Nulls are published like the rest.

## 10. T-207 pattern grid on the research set: specifics (added 2026-12-21, committed before the first run; sections 1 to 9 unchanged)
**Why.** Section 9 ran the grid on the 60-session Yahoo store, where E3 is unreachable, so K-8 could not be decided. The research set (58 Nifty 50 names, 2022-01-03 to 2026-11-13, 5m and 15m, `data/raw/intraday_research`) is the one store long enough for fit, confirm and holdout.
**Family.** The same 20 patterns, the same five buckets and the same segment rule as section 9, timeframes 5m and 15m, the same outcome (close of the signal bar to the close of the bar three bars later, same session), the same eligibility (n ≥ 100 signals on ≥ 30 stocks, else E0) and the same cost per round trip (statutory charges for a ₹1,00,000 order + stock's Corwin–Schultz spread + 2 × impact), all taken as today's table and per-stock averages over the research bars. Simplification, stated: today's spread and charges are applied to 2022 to 2026.
**Windows (section 1).** Fit 2022-01-03 to 2024-12-31, confirm 2025-01-02 to 2025-11-13, holdout 2025-11-14 to 2026-11-13. The last 5 sessions before each boundary are dropped from the earlier window (purge). No bar's exit crosses a session.
**Split days.** A stock-day is dropped, with the day after it, when the stock's overnight gap exceeds 20% (a split or bonus the unadjusted minute data would turn into a false move); counted and published.
**Stage a, fit.** Run the section 9 grid on fit with its Stage 1 and Stage 2 tests and BH-FDR 5% over all eligible fit cells. A cell that passes is a fit discovery, with its favoured side (long or short) fixed from fit. Nothing is re-chosen later.
**Stage b, confirm.** For each fit discovery, on confirm with the same cell definition and the fixed side: net return per signal (side × return − cost), day-clustered one-sided t-test of net > 0, Holm 5% over the fit discoveries, and a 95% day-block bootstrap interval (1,000 resamples, seed 0) of the net mean. Pass = Holm-significant, mean > 0 and interval above zero. A cell needs n ≥ 100 on ≥ 30 stocks in confirm too, else it fails.
**Stage c, holdout.** Opened once, after stages a and b are written to `reports/pattern_research.json`, only for cells that passed b. Pass = net mean > 0 with the 95% interval above zero, n ≥ 100 on ≥ 30 stocks. The holdout is used for no other purpose and not re-run.
**Class.** E3 = passes a, b and c. E2 = passes a only or a and b. E1/E0 as section 4. Every cell of every stage is published (cells tested = cells published).
**Verdict, fixed now.** If no cell reaches E3, K-8 holds as written: ship the ledger as "no measurable edge after costs", show no rule-based output, and the stock-page caption keeps naming patterns only as descriptions. If a cell reaches E3 it is recorded as evidence, still shown only with its class, n and interval, and still never as advice. Either way the result is logged in `docs/AUC_PLAN.md` with the other results.

### 10a. Outcome of the T-207 run and why the holdout stays closed (written 2026-12-21, after stages a and b, before any holdout access; stated openly as a deviation)
Stages a and b ran as written: 84 fit discoveries (45 on 5m, 39 on 15m), of which **8 passed confirm** (Holm 5%, net mean above zero, interval above zero), **all on 15-minute bars** and all the same shape: after a bullish engulfing bar a short, after a bearish engulfing bar a long, a reversal of 30 to 40 bps gross in 45 minutes in every time bucket.
That is too regular to be a market effect, so before opening the one-time holdout the research bars were checked against Yahoo on the sessions both hold (`scripts/check_research_continuity.py`, `reports/research_continuity.json`). Finding (B-84): high, low and volume agree; **15-minute open and close differ from Yahoo by a median of 10 to 12 bps and a close is a median 15 bps from the next open (Yahoo: 1.1 bps)**; 5-minute bars are closer (3.9 against 1.05 bps) but not clean. A pattern that selects a large candle body on noisy open and close then "reverses" when the noise is undone, which fits every symptom.
**Decision.** The holdout is not opened: a result on bars with unreliable open and close would not be evidence either way, and it can be used only once. No cell is awarded E3. The 8 stage-b passes are recorded as **E2, data-limited, not confirmed**. From now on any study on a store must pass `data/intraday_quality.continuity_bps` (median within 2 bps of Yahoo's on the same bars) before its results count. Volume-only studies (the volume clock, adopted) are unaffected because volume agrees to the share.
**K-8.** Still in force by default: no cell reaches E3, no rule-based output is shown. It becomes testable when the Yahoo store holds 12 months (about 2027-09-21) or a clean multi-year source exists (needs the owner, T-160).

## Forward ledger: specification version 2 (registered 2026-12-23, B-94)

Yahoo reports the 09:15 bar's volume only for a same-day request and returns zero for any longer one. Under version 1 the 10:30, 11:30 and 13:00 fetches
counted it, while the history and the grading did not, so projected volume was too high. Version 2 leaves the opening bar's volume out of every volume figure
(history, snapshot, projection and actual). Prices, range projections, quantiles, baselines and pass lines are unchanged.

The one session graded under version 1 (2026-12-23 13:00: volume coverage 74.3%, range 79.6%) stays in the ledger, is shown apart as `superseded` and is not
counted. The ten-session shakedown (T-203) therefore starts again at zero. A replay of that day under version 2 held 79.3%, 79.8% and 80.6% of names inside
the 80% volume bands at 10:30, 11:30 and 13:00; a replay is a diagnostic and counts for nothing.
