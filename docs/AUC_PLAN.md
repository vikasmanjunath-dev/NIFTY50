# Volatility AUC: plan and experiment tracker

Goal: highest **honest** AUC for "will the next h-day volatility be above usual". Direction is tracked but has shown no edge.

## Rules
1. No future information; targets and rows stay fixed so numbers are comparable.
2. Write the candidates and the adoption rule before running.
3. Select on data not used to judge: from round 4, selection uses 2008-2020 only and 2021+ is the single confirmation.
4. Adopt only if the 95% date-block interval of the gain is above zero.
5. Log every trial, including failures. The forward ledger is the only clean test.

## Results so far (all 2021+ out-of-sample AUC)
| Round | Change | 5-day | 20-day | Outcome |
|---|---|---|---|---|
| 0 | persistence rule | 0.598 | 0.669 | benchmark |
| 1 | HAR + LightGBM blend, 21 features | 0.671 | 0.702 | adopted |
| 2a | delivery %, announcement counts, FII/FX/Brent | no gain or worse | same | rejected |
| 2b | AUC search 1: refits, extra features, Chronos, ensemble | +0.004 holdout | +0.007 holdout | rejected |
| 3a | 2008-2020 training history | 0.684 | 0.739 | adopted |
| 3b | AUC search 2: extra features with history | not adopted | 0.752 | 20-day adopted |

Trials against 2021+ data so far: about 15 model variants per horizon, so small gains are suspect.

## Round 4 (done, nothing adopted)
Select on 2008-2020 walk-forward (8 folds) among 3 feature sets x 5 models; confirm one winner per horizon on 2021+ against the live model.
- Features: `base`, `extra`, `extra+stock` (own past exceedance rate, volatility versus sector and market).
- Models: `blend`, `big_trees`, `cat3` (adds CatBoost), `reg_target` (learn the size of the change, rank by it), `combo` (classifier + reg_target).

Results (`reports/vol_auc_search3.json`):

| | 2008-2020 winner | 2021+ AUC live → winner | 95% interval of gain | Outcome |
|---|---|---|---|---|
| 5-day | `extra_stock/blend` | 0.6843 → 0.6890 | -0.0003 to +0.0095 | rejected (narrowly) |
| 20-day | `extra_stock/combo` | 0.7502 → 0.6385 | -0.146 to -0.074 | rejected |

Lesson: `combo` was a flawed design. It ranked scores inside each validation block, which uses other rows from that block (not possible live) and throws away
differences in level between periods. Do not reuse it. Runners-up were not tried on 2021+ afterwards, which would be picking after seeing the answer.
Learning the size of the change (`reg_target`) is clearly worse than the direct classifier at 20 days. Model changes are now worth about 0.005 at most: the data is the limit.

## Round 5 (done, nothing adopted): overnight US and index features
Downloaded (approved) `^GSPC`, `^VIX`, `^NSEI` from 2008. Candidates: live features, +US, +index, +both; each with `blend` and `big_trees`.

| `reports/vol_auc_search4.json` | 2008-2020 winner | 2021+ AUC live → winner | 95% interval of gain | Outcome |
|---|---|---|---|---|
| 5-day | live features (nothing new helped) | 0.6843 → 0.6843 | none | no change |
| 20-day | live features, larger trees | 0.7502 → 0.7513 | -0.0063 to +0.0087 | rejected |

Every US or index feature set scored **below** the live features on 2008-2020 (except a tie at 5 days).

## Current best and status
**5-day 0.684, 20-day 0.750** (2021+ out-of-sample). Rounds 4 and 5 added nothing, including genuinely new data. Stop searching on daily data.

## Round 6 (done, nothing adopted): intraday realised volatility
Source: Hugging Face `xxparthparekhxx/indian-stock-market-minute-data` (MIT, from Upstox; approved, 2 GB cap). 1.3 GB streamed, 4.8 MB of daily summaries kept.
59 symbols 2022-01 to 2026-11-13 (TATAMOTORS absent); daily returns correlate 0.98 with ours, 0.2% of days differ by more than 2%.

| `reports/vol_intraday.json`, scored from 2023 | first-half pick | second half live → pick | 95% interval | Outcome |
|---|---|---|---|---|
| 5-day | intraday, trained 2022+ only | 0.700 → 0.701 | -0.007 to +0.010 | rejected |
| 20-day | live (intraday was worse) | 0.767 | none | no change |

The dataset refreshes about monthly, so it could not feed a daily live forecast even if it had helped.
Standing result unchanged: **5-day 0.684, 20-day 0.750**.

## Round 7 (done, 5-day adopted): announced board-meeting dates
NSE `corporate-board-meetings` (approved; 5,513 intimations, 59 symbols, 2009-12 to 2026-11, 80 KB). A meeting counts only after its publication timestamp.
Chosen on 2010-2020, confirmed once on 2021+ (`reports/vol_events.json`):

| | chosen | 2021+ AUC live → chosen | 95% interval of gain | Outcome |
|---|---|---|---|---|
| 5-day | events, blend | 0.6843 → **0.6910** | +0.004 to +0.011 | **adopted** |
| 20-day | events, larger trees | 0.7502 → 0.7485 | -0.011 to +0.007 | rejected |

**Current best: 5-day 0.691, 20-day 0.750.** On 2010-2020 the event features helped at 20 days too, but the pre-chosen candidate did not confirm.

## Round 8 (done, nothing adopted): option-implied volatility
NSE daily F&O bhavcopy (approved; 1.3 GB streamed, 3.2 MB kept; 2021-01 to 2026-11, 60 symbols, one day missing: 2021-03-30). No pre-2021 option data,
so rows from 2022 were scored: chosen on the first half, confirmed on the second (`reports/vol_options.json`).

| | first half: live / with options | second half: live / with options | Outcome |
|---|---|---|---|
| 5-day | 0.692 / 0.659 | 0.690 / 0.694 | not chosen, no change |
| 20-day | 0.752 / 0.726 | 0.736 / 0.739 | not chosen, no change |

Option features did worse in the first half (little option history to learn from) and slightly better in the second. Worth one retest after another year of data.

## Backlog (in order)
| Idea | Needs |
|---|---|
| Score the forward ledger | months of new data (`scripts/daily_refresh.py`) |
| Retest option features | about a year more data |

## Next-day range study (T-020), rule written before the first run (2026-11-29)
Target: next session's log(high/low). Forecast: its 10% and 90% quantiles (an 80% band).
Candidate (one only): LightGBM quantile regression of log(next range / EWMA range) on the one-day volatility features, extra features,
meeting dates, previous range, ATR(14) ratio and gap; trained on 2008-2020 plus realised past rows; 6 purged walk-forward folds on 2021+.
Baselines: ATR(14), previous day's range and EWMA range, each turned into a band with quantiles of (next range / baseline) from the same training rows.
Rule (KR4.1): the candidate's mean pinball loss is at least 3% below the **best** baseline and the 95% date-block interval of the loss difference is below zero.
Also reported: the same without next ranges above 15%, and band coverage. Fail → close M7 (K-4).

**Result (`reports/range_study.json`, 56,143 rows, first run): passed.**

| | candidate | EWMA (best baseline) | ATR(14) | previous range |
|---|---|---|---|---|
| mean pinball loss (bps, lower is better) | **15.92** | 16.98 | 17.70 | 21.48 |
| 80% band coverage | 79.5% | 82.4% | 81.6% | 80.8% |
| mean band width | 2.02% | 2.25% | 2.37% | 3.04% |

Loss is 6.3% below EWMA; 95% interval of the difference -1.38 to -0.83 bps. Same without ranges above 15% (6.2%). Same history as earlier studies, so the forward record decides (KR4.2).

## 20-day range width (T-038, 2026-11-30): not adopted

Rule written in `scripts/study/run_range_width_study.py` before the run. Selection (outcomes ended before 2025-11-01): the current
all-history quantiles held 89.6%; the only qualifier, a 500-day window, was effectively tied. On the later year it held 85.8%
against 85.1% with worse tail loss (167.6 vs 167.1 bps), so it was not adopted. Using 3%-97% quantiles would have held 90.1%
there, but it failed selection (93.6% before the split), so choosing it now would be fitting to the test year. The shortfall
is specific to that year so far; the forward record decides.

## Round 9 (2026-12-09): recency weighting, rule written before the run
Candidates: equal weights (live) and training-row half-lives of 2, 4 and 8 years, same features and blend. Half-life chosen on 2008-2020,
confirmed once on 2021+. Adopt only if the 95% date-block interval of the AUC gain is above zero (`scripts/study/run_vol_recency.py`).

**Result (`reports/vol_recency.json`): rejected.** On 2008-2020 equal weights beat every half-life at both horizons (5-day 0.6669 vs 0.6663 best weighted;
20-day 0.6789 vs 0.6780), so 2021+ was not touched.

## Round 10 (2026-12-09): US Fed decision days, rule written before the run
Source (approved): federalreserve.gov meeting pages; scheduled meetings only, in `data/raw/fomc_dates.csv`. Features: days to the next decision,
decision inside the horizon, days since the last. Live features versus live + these, chosen on 2008-2020, confirmed once on 2021+;
adopt only if the 95% date-block interval of the gain is above zero. RBI dates not tested (new site refused the request, old page lists only 2026);
Budget dates not tested (the listing page has none).

**Result (`reports/vol_fomc.json`): rejected.** On 2008-2020 the live features were better at both horizons (5-day 0.6669 vs 0.6667,
20-day 0.6789 vs 0.6754), so 2021+ was not touched. One 2012 date missed by the first parse was added and the run repeated; same outcome.

## 2026-12-15: fundamentals + FII/DII ablation re-run after B-66
`scripts/study/run_phase2_fundamentals_fii_dii_ablation.py`, 63,880 rows, 4 purged folds. Mean gain from adding the 11 columns:

| fundamentals file | accuracy | AUC | IC | log loss |
|---|---|---|---|---|
| corrected | +0.0087 | +0.0088 | +0.0169 | -0.0066 |
| before correction (control) | +0.0081 | +0.0116 | +0.0209 | -0.0087 |

The correction does not explain the gain (the control is as large). The script's own rule says "candidate for promotion"; it has
**not** been confirmed out of sample or after costs, has no interval, and nothing in the live forecasts changed.

## Round of 2026-12-17: Nifty 500 candidates (`reports/vol_500.json`, rule `docs/M12_RULE.md`, committed before the run)

5-day, three segments pooled, unseen stocks, 211k rows in dev (2022-01 to 2024-06) and 139k in confirm (2024-07 to 2025-12-15). Base = frozen model with announced dates.

| Candidate | AUC base, candidate (dev) | Dev gain (95% interval) | Confirm gain (95% interval) | Outcome |
|---|---|---|---|---|
| 1 pooled training | 0.6603, 0.6627 | +0.0024 (-0.0020, 0.0074) | -0.0110 (-0.0200, -0.0018) | rejected: worse in confirm |
| 2 range and semivariance | 0.6603, 0.6641 | +0.0038 (0.0025, 0.0061) | +0.0012 (-0.0012, 0.0047) | rejected: not clear in confirm |
| 3 market and sector | 0.6603, 0.6599 | -0.0004 | -0.0009 | rejected |
| 4 microstructure | 0.6603, 0.6585 | -0.0018 (-0.0035, -0.0005) | -0.0003 | rejected |
| 6 QLIKE-trained level | QLIKE 0.805, 0.629 | diff (-0.206, -0.154) | QLIKE 0.653, 0.508; diff (-0.179, -0.117) | adopted for the variance level |
| 5 adaptive ranges | coverage static 89.4 to 90.6% | adaptive 90.1 to 90.1% | static 89.4 to 91.6%; adaptive 90.1 to 90.3% | passes 88 to 92% everywhere; adaptive adopted |

No classifier candidate cleared the rule, so nothing was combined and the 500 track keeps the frozen classifier (with announced dates). Notes:
QLIKE gains come from a variance-mean target that sits above the median forecast, so it is used for the variance level shown, not for the
median that scales the ranges. The first QLIKE run (QLIKE 79) failed because the custom loss started its trees at zero; fixed by starting at the mean
before any valid result was seen. Candidates 2 to 4 train with missing values for pre-2020 rows (no exchange files then): a limit, not a flaw.



## Gated ranking study (T-150, `reports/rank_study500.json`, rule `docs/GATED_STUDY_RULE.md` committed first)

Weekly top-tenth minus equal-weight group, gross / net of costs. Dev 2020-07 to 2024-06, confirm 2024-07 to 2025-12-15, holdout unopened.

| Test | Dev gross / net | Confirm gross / net | Turnover |
|---|---|---|---|
| mid/momentum_126 | +0.33% / +0.19% | -0.28% / -0.43% | 0.25 |
| mid/reversal_20 | -0.19% / -0.50% | -0.11% / -0.41% | 0.51 |
| small/momentum_126 | +0.09% / -0.22% | -0.13% / -0.44% | 0.26 |
| small/reversal_20 | -0.19% / -0.83% | -0.16% / -0.80% | 0.53 |

**Result: no evidence.** No test had a net interval above zero in both windows; four of four net-negative in confirm. Nothing is built or shown as a signal. Direction and ranking on mid and small caps stay closed until a new, separately pre-registered idea.

## Trend alignment study (T-186, `reports/intraday_trend.json`, rule `docs/INTRADAY_RULE.md`; `scripts/study/run_trend_study.py`)

Yahoo 5m/15m store (about 60 sessions, ~500 names) plus daily bars from earlier sessions. Aligned (5m, 15m, daily states agree, |score| ≥ 0.75) against mixed, by time bucket. The store is under 12 months, so nothing can pass E3; this is context only.

| Outcome | Result |
|---|---|
| Rest-of-day range (bps), 4 buckets | **No evidence.** Aligned minus mixed +5.2, +4.2, +0.2, +0.5 bps; every day-block interval includes 0. The two morning cells had permutation p < 0.01 but their intervals reach below zero, so E1. |
| 15m state unchanged 6 bars later | Higher when aligned (+9 to +19 points, intervals above 0), but partly by definition: aligned needs a non-zero 15m state, mixed includes zero states. Not read as information. |

Nothing is shown as a signal. 3-minute bars left out (7 sessions of 1-minute data). Re-run when the archive holds a year (K-8 applies to rules, not this context feature).

## Duplicate alignment run, discarded (T-186, 2026-12-20)

A second session ran the same question on the same store with a different outcome: at 11:00, alignment of 5m, 15m and daily states (score ±1) against the rest-of-day range as log(range / the stock's earlier median), 29,231 stock-days, 497 stocks, 59 sessions. Aligned mornings had a **narrower** rest-of-day range (−0.047, day-block interval −0.085 to −0.010; not aligned +0.011, −0.028 to +0.056; permutation p 0.004, one test, no FDR). Same-sign share of the rest-of-day return was 0.480 (Wilson 0.468 to 0.492) against an up-day base rate of 0.455. This does not match `reports/intraday_trend.json` (no evidence in bps by time bucket); the two differ in normalisation and buckets, and a narrower range after a trending morning is the usual decay of morning volatility, not a finding. The script and report were removed so `scripts/study/run_trend_study.py` stays the single source; the result is kept here because a failed or contradicting run is still a run.

## Pattern grid and direction gate (T-184, T-187; `reports/pattern_evidence.json`, `reports/intraday_direction_gate.json`; rule `docs/INTRADAY_RULE.md` section 9, committed first)

Yahoo 5m and 15m store, 61 sessions, 499 names, one window (no confirm or holdout exists, so E3 is unreachable). 20 patterns × 2 timeframes × 5 buckets × 3 segments = 600 cells published: 164 E0, 424 E1, **12 E2**, 0 E3. Return from the signal bar's close to the close of the 3rd bar after, net of a median 20.6 bps round trip (₹1,00,000 order: charges, Corwin–Schultz spread, impact). Look-ahead truncation check on `detect`: 4.74M rows compared, 0 mismatches.

| Result | Number |
|---|---|
| E2 cells (significant before costs, BH-FDR 5%) | 12 of 436 eligible, all 5m, none 15m |
| Their gross excess over matched bars | 1.4 to 4.5 bps in 15 minutes |
| Net return of the favoured side | about −14 to −22 bps; no interval above zero |
| Direction of the 12 | all contrarian: after bullish bars (hammer, bull marubozu, dragonfly doji, piercing) a small fall, after bearish bars (bear marubozu, shooting star, three crows) a small rise |

| Direction test | n | Gross AUC [95%] | Net AUC | Class |
|---|---|---|---|---|
| D1 pattern direction, 5m | 586,461 | 0.469 [0.465, 0.473] | 0.472 | E2, wrong way |
| D1 pattern direction, 15m | 148,828 | 0.490 [0.484, 0.495] | 0.490 | E2, wrong way |
| D2 alignment, 5m | 863,326 | 0.497 [0.490, 0.503] | 0.500 | E1 |
| D3 pattern and alignment agree, 5m | 130,121 | 0.471 [0.462, 0.480] | 0.477 | E2, wrong way |

**Verdict: no evidence that patterns or timeframe alignment give direction after costs; nothing renders (rule section 6).** The pattern's own direction is slightly anti-predictive (AUC 0.47 to 0.49, where the earlier daily-intraday history gave 0.51): a short-term reversal worth under 5 bps against about 20 bps of cost. It may partly be bid-ask bounce in last-trade closes. Alignment adds nothing. Re-run unchanged on the 59-name minute data (new download, owner's decision) or on a 12-month archive for confirm and holdout.
Not adopted, not built: any pattern signal or hit rate on a screen. Stays as context at class E1/E2 with n and interval (guardrail).

## Range clock (T-173, `reports/intraday_range.json`, rule `docs/INTRADAY_RULE.md` section 10 committed first; `scripts/study/run_range_clock.py`)

Remaining-day range (to 15:10) as 10/50/90% quantiles at 10:30, 11:30, 13:00, in ATR units; Yahoo 5m store, 61 sessions, 497 names; walk-forward from the 31st session (about 15,360 test rows per snapshot). One window, so nothing can be adopted whatever the numbers.

| Snapshot | Pinball: time-profile × ATR | EWMA (best baseline) | Quantile boosting | + conformal | Gain of conformal over best baseline | 80% band coverage (EWMA / boosting / conformal) |
|---|---|---|---|---|---|---|
| 10:30 | 0.0752 | 0.0694 | 0.0690 | 0.0687 | +1.0% (raw +0.5%, interval [−1.4%, +2.0%]) | 78.7 / 73.3 / 78.0% |
| 11:30 | 0.0664 | 0.0607 | 0.0620 | 0.0616 | −1.4% (raw −2.1%, [−4.1%, −0.3%]) | 77.4 / 71.6 / 78.0% |
| 13:00 | 0.0527 | 0.0475 | 0.0494 | 0.0491 | −3.3% (raw −4.0%, [−6.9%, −1.3%]) | 77.1 / 71.0 / 78.4% |

**Result: KR8.3 line not met** (needs ≥ 3% better at 10:30 and 13:00 with the interval above zero). The stock's own 60-bar EWMA of range is the best forecast at every snapshot; boosting with the range so far, market range and return so far adds nothing at 10:30 and is worse later (by segment, Nifty 50 worst: −7.5% at 13:00). Conformal widening fixes boosting's under-coverage (71–73% → 78%), as do the EWMA and time-profile baselines on their own (75–79%).
Decision: the range clock panel uses the EWMA baseline with its empirical quantiles and shows its 80% band (coverage 77–79%, inside the 75–85% target); no learned model is shipped. Not tried (one change at a time, section 10): volume-so-far features (T-171 profile), a longer history, per-stock EWMA spans.

## Volume clock (T-172, `reports/intraday_volume.json`, rule `docs/INTRADAY_RULE.md` section 11 committed first; `scripts/study/run_volume_clock.py`)

Projected full-day (body) volume with an 80% band at 10:30, 11:30, 13:00. Yahoo 5m store: 50 sessions have an ADV, walk-forward test from the 31st (about 20 sessions, 9,784 rows per snapshot, 497 names). One window, so nothing is adopted whatever the numbers (section 5 needs confirm and holdout).

| Snapshot (all segments) | Median-forecast error: ADV alone | Static-profile extrapolation (best baseline) | Quantile boosting (+ conformal, same median) | Gain over best baseline [95%] | 80% band coverage: ADV / profile / boosting / conformal |
|---|---|---|---|---|---|
| 10:30 | 68.9% | 35.1% | 28.2% | **19.7%** [17.5, 22.0] | 80 / 79 / 75 / 78% |
| 11:30 | 68.9% | 26.4% | 22.5% | 14.6% [12.8, 16.6] | 80 / 79 / 76 / 79% |
| 13:00 | 68.9% | 16.7% | 15.8% | 5.0% [−0.5, 8.7] | 80 / 79 / 76 / 78% |

**Result: the KR8.2 line is met on this window by the conformal variant.** At 10:30 its band covers 77, 77 and 84% in the three segments (Nifty 50 84, Midcap 150 77, other 78) and its error is 19.7% below the better baseline with the interval above zero; raw boosting fails the coverage test (74% in Midcap 150 and other). The profile baseline alone covers 78 to 83%. The gain is largest early and fades by 13:00 (interval includes 0), as the day's volume is mostly known by then.
**Decision (rule section 5):** not adopted yet, because there is no confirm or holdout window. Until the archive allows one, the intraday panels show the static-profile projection and its empirical band (coverage 78 to 83% at 10:30), labelled as such; the boosting model is the candidate to re-test unchanged on a confirm window (about 60 further sessions) and on the 59-name minute data. Weaknesses: about 20 test sessions, one regime, the 09:15 bar lacks the opening auction so the target is about 95% of exchange volume, ADV comes from at most 20 stored sessions.

## Opening range and gap (T-175, `reports/intraday_opening.json`, rule `docs/INTRADAY_RULE.md` section 12 committed first; `scripts/study/run_opening_study.py`)

14 flags (OR15 and OR30 × break, fail, retest × up, down; gap up, gap down at 09:20) on the Yahoo 5m store, 61 sessions, 497 names, 30,414 stock-sessions. Look-ahead truncation check on the events: 3,320,422 rows compared, 0 mismatches. Grid as T-184 (three-bar horizon, matched baseline, two-stage test, BH-FDR 5%, median round-trip cost 20.6 bps): 210 cells published, 69 E0 (too few), 141 E1, **0 E2, 0 E3**. Only 2 cells passed the screen, both OR fail-down in 13:30-15:00 (other segment, n 313 and 369, favoured side short, excess about −5.7 bps); neither survives the permutation test and FDR, and net of cost both are about −13 bps with intervals below zero. One window, so nothing is adopted either way.

**Descriptive (95% day-block intervals, all sessions with every body bar):**
- **Width:** OR15 median 0.39 ATR (Nifty 50 0.41, Midcap 150 0.39, other 0.40); OR30 0.46 ATR.
- **Breaks (OR15):** up only 33% [29, 38], down only 41% [36, 45], both directions 21% [19, 23], no break 5%. The first break comes a median of 20 minutes after the open for OR15 (30 for OR30). The range gets broken almost every day, so a break alone says little.
- **Fakeouts and retests (OR15, given a break):** back inside within 3 bars 46% up [44, 48] and 47% down [44, 49]; retest within 6 bars 50% up and 55% down. OR30 is the same within about 1.5 points.
- **Gap fill (price trades back to the previous close by 15:10):** −0.2 to −0.5 ATR gaps 57%, +0.2 to +0.5 62%; beyond 0.5 ATR it falls: 0.5 to 1 ATR up 34% [29, 42], 1 ATR and over 11% [6, 17]; down gaps −0.5 to −1 ATR 32%, below −1 ATR 13% (n 148). Median time to fill grows with size (5 to 65 minutes); 16 to 41% of fills happen inside the first 5-minute bar.
**Reading:** the opening range and gaps describe the session (small ranges get broken, big gaps usually stay unfilled) but no flag predicts the next 15 minutes after costs. Weaknesses: one window of 61 sessions, large-gap buckets are small (n 148 to 219), Yahoo bars, and fill counts include the opening bar's own range.

## Day type and intraday HAR-RV (T-174, `reports/intraday_day_type.json`, rule `docs/INTRADAY_RULE.md` section 13 committed first; `scripts/study/run_day_type.py`)

Classes from the whole day (reversal: first-30-minute move of at least 0.25 ATR that is fully reversed by 15:10; trend: otherwise efficiency ratio ≥ 0.5; range: the rest), predicted at 09:45 from the first six 5m bars. Yahoo 5m store, 50 sessions with history, walk-forward from the 31st (about 20 test sessions, 9,782 stock-sessions, 497 names; test shares range 47.6%, trend 45.2%, reversal 7.2%). One window, nothing adopted.

**Day type, multiclass Brier (lower is better) against the per-segment base rate, pooled:** base rate 0.5653, boosting 0.5207 (**7.9% better**, 95% interval [5.7, 9.7]), logistic 0.5238 (7.3% [5.7, 8.9]). Every segment passes too (Nifty 50 5.8% / 7.5%, Midcap 150 6.5% / 6.3%, other 9.0% / 7.8%). **The pre-registered line (≥3%, interval above zero) is met.**
**But the gain is smaller than it looks.** One-vs-rest AUC (boosting): range 0.69, trend 0.62, reversal 0.85. Reversal needs an opening move of 0.25 ATR by definition, so the model gets that gate for free. Post-hoc split on the gate (diagnostic, not part of the line): with opening move under 0.25 ATR (n 5,477, no reversals) the AUC is only 0.56 for range versus trend; with 0.25 ATR or more (n 4,305, reversal 16%) the AUCs are 0.56 (range), 0.60 (trend) and 0.61 (reversal). So the honest ability to tell the day type from the first 30 minutes is weak (AUC 0.56 to 0.61), and part of the Brier gain inside each split still comes from the gate (the base rate has no gate).
**Intraday HAR-RV (log rest-of-day realised variance):** candidate MSE 0.4278 against 0.4901 for the bias-corrected 20-session mean, **12.7% lower** [8.9, 17.4], line met pooled. By segment: Midcap 150 +12.8% [8.6, 17.4], other +13.9% [9.1, 19.7], **Nifty 50 −4.7% [−21.6, +8.8]** (not better; the pooled fit is not tuned to the 50 large caps, n 980). The first-30-minute RV is the driving input, as expected.
**Decision:** descriptive context only (no confirm or holdout window). The panels may show the HAR-RV expected variance for the rest of the day where it beats the baseline; the day type is shown only as an "opening so far" description, not a forecast, until a confirm window gives the weak 0.56 to 0.61 AUC a second look. Not tried: more first-30-minute inputs, per-segment fits, a 0.3 or 0.2 ATR gate, a 60-minute snapshot.


## Volume clock at 10:30 (T-172, KR8.2; rule `docs/INTRADAY_RULE.md` section 5), 2026-12-20
Research set: 58 Nifty 50 names, 5-minute bars 2022-01-03 to 2026-11-13 (`scripts/oneoff/backfill_research_bars.py`, 120 MB). One segment only (large). Walk-forward, refit each quarter, 5-session purge, 1,000 date-block bootstrap resamples.

| Window | Rows | Candidate MAPE | vs ADV x static profile (KR8.2 baseline) | vs cum / share (stronger) | 80% coverage |
|---|---|---|---|---|---|
| Dev 2023-01 to 2024-12 | 28,408 | 0.248 | gain 46.0% [37.6, 53.6] | gain 14.2% [9.3, 18.2] | 77.2% |
| Confirm 2025-01 to 2025-11-13 | 12,412 | 0.234 | gain 35.3% [32.5, 37.9] | gain 24.7% [22.6, 26.7] | 79.6% |
| Holdout 2025-11-14 to 2026-11-13 (opened once, 2026-12-20) | 14,126 | 0.241 | gain 37.0% [34.5, 39.3] | gain 24.9% [22.4, 27.4] | 78.7% |

Reading: the candidate clears the 10% bar and the coverage band on dev and confirm, including against the stronger baseline. The named baseline is weak
(it adds a fixed remainder whatever today's volume so far), so the stronger one is the fair yardstick. 
**Verdict: adopted for the 58 Nifty 50 names.** It holds on confirm and on the holdout (opened once, after T-173, T-174 and T-177 had each run on their own windows without touching it):
gain 37.0% over the KR8.2 baseline and 24.9% over the stronger one, intervals above zero, coverage 78.7%. Not shown for mid and small caps: the rule asks for coverage in every segment
and only one segment has a long history, so those names keep the static-profile projection until the archive allows a test.

## Volume spikes and absorption (T-177, `reports/intraday_spikes.json`, rule `docs/INTRADAY_RULE.md` section 14 committed first; `scripts/study/run_spike_study.py`)

Does the next 5-minute bar's range exceed what is usual for its slot after a volume spike? Spike = volume ≥ 3 robust deviations above the slot's median over earlier sessions (`features/intraday_spikes.py`); absorption = spike with a range at or below the slot median; wide spike = the rest. Outcome ln(next range ÷ the stock's median range for that slot), excess against non-spike bars of the same slot and segment. Yahoo 5m store, 41 sessions after the 20-session profile start, 497 names, 3 groups × 5 buckets × 3 segments = 45 cells, 198,592 spikes. This replaces the earlier unrun draft script (its next ÷ this range ratio falls after any big bar by regression to the mean). One window, so nothing is adopted.

**Grid:** 45 cells published: 1 E0, 12 E1, **32 E2**, 0 E3 (34 passed the screen, 2,000-shuffle permutation test, BH-FDR 5%).
- **Spike (pooled):** next bar is wider than usual by a mean log excess of **+0.458 [0.437, 0.480]** (about 58% wider); 71% of next bars exceed the slot median. All 15 spike cells except the thin ones are E2 with excess +0.33 to +0.56 (Nifty 50 smallest, "other" largest). Wide spikes: +0.526 [0.507, 0.545].
- **Absorption (pooled):** +0.032 [0.013, 0.052] (about 3%), only 2 of 15 cells E2 (09:15-10:00 and 13:30-15:00, "other" segment, +0.13 and +0.04); in Nifty 50 and Midcap 150 the cells are E1 and several intervals include zero or fall below it. Heavy volume with little range is **not** followed by an expansion.
- **Three bars ahead:** pooled excess +0.342 (spike), +0.397 (wide spike), +0.001 (absorption). Draft metric (next ÷ this range): median 0.75 for spikes (0.69 wide), 1.25 for absorption; below 1 for spikes is mostly regression to the mean.
- **Flag rate:** the 3-deviation line flags 11 to 15% of bars (12 to 15% in the morning, 11% at the close), because volume is heavily skewed. It is a loose "unusually busy bar", not a rare event.

**Post-hoc diagnostics (not part of the rule's grid):** volatility clusters, so a wide spike bar is followed by a wide bar regardless of volume. Controlling for the spike bar's own range (matching on slot, segment and its own-range decile) halves the effect: spike **+0.228 [0.211, 0.246]** (about 26% wider), wide spike +0.248, absorption **+0.100 [0.082, 0.119]** (about 10%). With stricter lines the controlled effect grows: z ≥ 6 (7.1% of bars) +0.306 and z ≥ 10 (3.9%) +0.398 for spikes; absorption +0.113 and +0.141.
**Reading:** a busy bar tells the user that the next bar will probably be a larger one than usual, by about 26% beyond what the bar's own size implies, more for more extreme volume; the absorption flag adds little on its own. Descriptive context, not a signal (D-013). Weaknesses: one window of 41 test sessions, Yahoo bars, only the clustering control and a stricter line were examined after the fact, no direction outcome by design.


## Range clock: remaining high-low range quantiles (T-173, KR8.3; rule `docs/INTRADAY_RULE.md` section 5), 2026-12-20
Same research set (58 Nifty 50 names). Candidate: LightGBM quantile regression (0.1, 0.5, 0.9) with a conformal shift, refit each quarter, 5-session purge.
Baselines: time-profile x ATR and EWMA (the better one is the yardstick). Metric: mean pinball loss on the range as a fraction of price. Bar: gain at least 3% at 10:30 and 13:00, interval above zero, on confirm AND holdout.

| Cut | Window | Rows | Candidate | Best baseline | Gain [95%] | 80% band coverage |
|---|---|---|---|---|---|---|
| 10:30 | dev | 28,418 | 0.00182 | 0.00191 (EWMA) | 4.9% [3.8, 6.1] | 79.4% |
| 10:30 | confirm | 12,412 | 0.00157 | 0.00162 (EWMA) | **2.7%** [1.8, 3.8] | 81.7% |
| 11:30 | dev | 28,418 | 0.00161 | 0.00169 (EWMA) | 4.9% [3.7, 6.4] | 79.7% |
| 11:30 | confirm | 12,412 | 0.00142 | 0.00146 (EWMA) | 2.9% [1.8, 4.0] | 81.6% |
| 13:00 | dev | 28,302 | 0.00129 | 0.00137 (EWMA) | 5.4% [3.9, 7.4] | 79.9% |
| 13:00 | confirm | 12,412 | 0.00112 | 0.00116 (EWMA) | 4.0% [2.6, 5.6] | 80.9% |

**Verdict: not adopted.** On confirm the 10:30 gain, 2.7%, misses the 3% bar, though its interval sits above zero; 13:00 passes. The rule needs both. The candidate was not
tuned after seeing this, and the holdout was not opened for it. The live range panels keep the EWMA baseline.
The edge over EWMA is real but small (about 3 to 5% of pinball loss) and shrinks out of sample: dev 5%, confirm 3%. Only the 58 Nifty 50 names were tested.

## Context filters on the pattern grid (T-185, `reports/pattern_context.json`, rule `docs/INTRADAY_RULE.md` section 15 committed first; `scripts/study/run_context_study.py`)

Do patterns work better in a context (volume spike, side of VWAP, 5m trend state, at the day high or low)? 20 patterns × 7 contexts × 5 buckets × 3 segments = 2,100 cells on the Yahoo 5m store (61 sessions, 497 names; the store grew since T-184 so bars are recomputed, not taken from its cache). Baseline is context-matched (all bars in the same context, bucket, segment and volatility tercile), so a context's own drift never counts. One BH-FDR 5% family over all 1,328 eligible cells. Look-ahead truncation check on the context flags: 1,660,211 rows compared, 0 mismatches. One window, so nothing is adopted.

**Result:** 772 cells E0 (too few), 1,287 E1, **41 E2**, 0 E3 (48 passed the screen; 41 survive the permutation test and FDR). **None is profitable:** the best favoured-side mean net of costs is −10.8 bps (median round-trip cost about 20.6 bps), and no net interval is above zero. 40 of the 41 are the same contrarian pattern as T-184 (after a bullish pattern a small fall, after a bearish one a small rise, 1.4 to 6.8 bps gross); the one exception is bull marubozu on a volume spike, 10:00-11:30, other segment (n 1,215, +6.7 bps gross, net −11.4). By context: trend down 13, below VWAP 12, trend up 6, above VWAP 5, day low 4, volume spike 1, day high 0; 25 in 11:30-13:30, 30 in the "other" segment, none in Nifty 50.
**Context alone (excess 15-minute return against all bars of the same bucket, segment and tercile):** volume spike +0.78 bps [−0.22, 1.73], day high +0.50 [−0.41, 1.31], day low +0.06, above VWAP +0.08, below VWAP −0.10, trend up −0.02, trend down +0.02; every interval includes zero. Bars in each context: spike 9.4% of bars, above VWAP 42%, below 57%, trend up 46%, down 54%, day high 4.5%, day low 7.3%.
**Reading:** context does not rescue the patterns. Qualifying by volume, VWAP, trend or day extreme finds no cell where a signal beats its own context after costs; the gross effect stays a few bps of short-term reversal, far below cost. Not tried: 15m context grids, combinations of two contexts, other thresholds (z 6, VWAP bands).

## T-207: pattern grid on the research set, fit / confirm / holdout (`reports/pattern_research.json`, rule `docs/INTRADAY_RULE.md` sections 10 and 10a; `scripts/study/run_pattern_research.py`)

58 Nifty 50-heavy names (49 in the Nifty 50), 5m and 15m, 2022-01-03 to 2026-11-13; fit 735 sessions, confirm 210, holdout 248 (five sessions dropped before each boundary); each window prepared on its own bars; look-ahead truncation on the detectors: 34.6M rows compared, 0 mismatches; no split gaps found.
**Stage a (fit):** 600 cells, 138 eligible, **84 discoveries** after FDR (45 on 5m, 39 on 15m). **Stage b (confirm):** 8 pass (Holm 5%, net mean above zero, interval above zero), all 15m: bull engulfing then short and bear engulfing then long in every bucket, net +9.6 to +22.8 bps per signal after about 21 bps of cost. 62 more fit discoveries were eligible on confirm and failed; 14 had too few signals. Across all 84, the mean confirm net was −4.3 bps.
**Why this was not believed:** the same reversal in every bucket and both directions is too regular. Checked against Yahoo on shared sessions: 15m open and close differ by a median 10 to 12 bps and a close sits 15 bps from the next open (Yahoo 1.1); 5m is 3.9 against 1.05. High, low and volume match. A rule that selects large bodies on noisy open and close picks up noise that then reverses.
**Result:** the holdout was **not opened** (a result on those bars would prove nothing and the holdout works once). No E3. The 8 are recorded as E2, data-limited, not confirmed (B-84). Failure and lesson: a confirm pass is not a validity check; check the data's own consistency first. `data/intraday_quality.continuity_bps` now exists for that, and every future store must pass it.
**K-8:** stays in force by default (no rule-based output). It becomes testable at 12 months of Yahoo bars (about 2027-09-21) or with a clean multi-year source.

## VaR, beta and covariance holdout (T-229, opened once 2026-12-25; 2025-12-16 to 2026-12-24)
Rule: [QUANT_RULE.md](QUANT_RULE.md). Numbers: `reports/holdout.json`.
| Model | Chosen | Holdout | Baseline on the same days | Verdict |
|---|---|---|---|---|
| 1-day 95% loss | EWMA Student-t (5) | breaches 6.2% (90% interval 4.7-7.8), pinball 19.40 bp | 6.9% (4.9-9.1), 19.89 bp | pass |
| 5-day 95% loss | 250-day historical | breaches 6.9% (4.5-9.9) | — | baseline kept |
| Beta, 63 days | shrunk | RMSE 0.358 on 9 dates | 0.363 | pass, gain not distinguishable from zero |
| Mix volatility | EWMA correlation, past-only level correction | standardised moves 1.04 | 1.23 | pass |
Read with care: breach rates ran above 5% for every loss method, one day saw 54-78% of names breach together, and the intervals are wide.

## Next-candle range (rule `docs/NEXT_RANGE_RULE.md` committed first; `scripts/study/run_next_range.py`, `reports/next_range.json`), 2026-12-27
**Verdict: fails on all five frames; nothing adopted.** On confirm (2025, 58 names) LightGBM quantiles beat a three-term linear formula by 2.4% (5m), 2.2% (15m), 2.3% (30m),
2.1% (1h) and 0.0% (4h), against a pass mark of 3%. Band coverage 77% to 80%. The holdout was not read.
