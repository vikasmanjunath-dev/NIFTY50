# Goals (why, and what counts as success)
Owns vision, metrics, scope. Design: [blueprint.md](blueprint.md). Order: [PLAN.md](PLAN.md). State: [TRACKER.md](TRACKER.md#execution-tracker).

**Vision:** tell one investor, honestly, how big the next moves in Nifty 50 stocks are likely to be, and prove it on data saved before the outcome.

**Problem:** direction forecasts are not predictable here `[F]` (AUC 0.50). Size of moves is `[F]` (back-test AUC 0.691 / 0.750), but that history was searched many times, so it is not yet proof `[R]` R-01.

## Personas
| ID | Who | Job to be done | Pain |
|---|---|---|---|
| P1 | Owner-investor (primary) | each evening: which holdings may swing, and by how much | raw data, false confidence |
| P2 | Visitor to the public snapshot `[A]` A-01 | browse a read-only view | stale or misleading figures |

## North Star
**Forward AUC of the 5-day forecast** on graded ledger entries recorded before the next session opens (D-015). Inputs: data dates recorded; refresh success rate; price-range coverage.

## OKRs
| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O1 | Prove the forecast forward | | | |
| KR1.1 | data dates recorded before the next session opens (D-015) | 3 → 60 | 2027-03-31 | `scripts/forward_report.py` (T-213) |
| KR1.2 | forward 5-day AUC | none graded → ≥0.65 | 2027-03-31 | same |
| KR1.3 | forward 90% range coverage | none graded → 85–93% | 2027-03-31 | `/api/record` |
| O2 | Keep it running unattended | | | |
| KR2.1 | trading days whose forecast was recorded before the next open (D-015) | 81% (17 of 21, 2026-12-23) → ≥95% | 2027-01-31 | same |
| KR2.2 | off-machine ledger backups | 0 → weekly, 1 restore tested | 2026-12-12 | restore check (T-003) |
| O3 | Publish only what may be published | | | |
| KR3.1 | data-licence position decided and acted on | decided 2026-11-28 (D-005) | 2026-12-05 | ADR D-005 |
| KR3.2 | open known defects of priority P0/P1 | 0 → 0 | always | [BUGS.md](BUGS.md) |

## Quant and intraday lens (added 2026-11-29)
Use: **risk sizing for the next session**, not signals. Intraday direction was tested: AUC 0.51 `[F]` (`reports/intraday_direction.json`), no edge.

| Job (persona P1 as day trader) | In scope | Why |
|---|---|---|
| How wide may tomorrow's range be, per stock | yes | extends the working volatility result `[A]` A-06 |
| Which names carry results-day or gap risk before the open | yes | meeting dates and overnight data exist `[F]` |
| Position size for a fixed rupee risk | yes, as a calculator | arithmetic on a range; no return claim |
| Buy/sell, entry, exit, order routing | no | no edge; regulatory risk R-09 |

| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O4 | Next-session risk that beats a trader's usual rule | | | |
| KR4.1 | pinball loss of the 80% next-day high-low band vs the **best** of ATR(14), previous range and EWMA, 2021+ walk-forward | 0% → ≥3% lower; **met in back-test 2026-11-29: 6.3%** | 2026-12-31 | `scripts/run_range_study.py` (T-020) |
| KR4.2 | forward coverage of that band | none → 75–85% over 40 sessions | 2027-03-31 | ledger (T-023) |
| O5 | Show current data, on every screen | | | |
| KR5.1 | data sources showing a current date or a stale flag (added 2026-12-14) | 5 → 9 of 9 | 2026-12-31 | System page |
| KR5.2 | collected company data visible in the app, described, never as a signal | 0 → results, delivery, flows | 2026-12-31 | stock, sector and Today pages |

K-4: KR4.1 missed → drop the intraday track; keep ATR on screen, clearly labelled.

## Expansion: Nifty 500 (added 2026-12-15)
Universe: Nifty 500 = Nifty 100 + Midcap 150 + Smallcap 250 `[F]`; the three asked-for lists are one universe with segment tags.

| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O6 | Cover the Nifty 500 without losing correctness | | | |
| KR6.1 | members with a current forecast | 50 → ≥475 | 2027-01-31 | coverage check (T-134) |
| KR6.2 | daily refresh time, 95th percentile | unmeasured for 500 → ≤45 min | 2027-02-15 | run log (T-135) |
| KR6.3 | adjusted daily returns within 0.5 point of a second source | unmeasured → ≥99% of 2,000 sampled stock-days | 2027-01-15 | `reports/price_check500.json` (T-131) |
| O7 | More accurate, and explain each day's move | | | |
| KR7.1 | frozen Nifty 50 model, 5-day AUC on stocks never used to build it, per segment | unknown → ≥0.65 | 2027-01-31 | `reports/vol_unseen.json` (T-137) |
| KR7.2 | accuracy candidates judged under a rule written first | 0 → 6 | 2027-03-15 | `docs/AUC_PLAN.md` (T-138…T-143) |
| KR7.3 | 90% range coverage, each segment, walk-forward | unmeasured → 88–92% | 2027-03-15 | T-141 |
| KR7.4 | descriptive daily-move measures on every covered stock | 2 → 8 | 2027-02-15 | stock page (T-144…T-148) |

| ID | Rule |
|---|---|
| K-5 | a segment's KR7.1 AUC < 0.55 → show no forecast for it, descriptions only |
| K-6 | KR6.3 missed → no forecast is computed from the new price store |

Direction on mid and small caps: one gated study after costs (T-150); nothing is shown as a signal. The Nifty 50 model, ledger and KR1.x forward test stay frozen (D-009).

## Intraday track (added 2026-12-18)
Plan: [docs/INTRADAY_PLAN.md](docs/INTRADAY_PLAN.md). Scope: equities in the Nifty 50, Midcap 150 and Nifty 500; volume, candlesticks, 3/5/15-minute and daily bars, time of day. Use: **context and measured statistics for a day trader, never a signal** (the line in the lens above stands: no buy/sell, entry, exit or order routing). New: read-only intraday bars from one source (D-011).

| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O8 | Intraday context that is measured, cost-aware and honest | | | |
| KR8.1 | names with ≥99.5% of expected 5-minute bars outside the last 15 minutes, last 60 sessions | 59 (research set) → **484 of 499 measured 2026-12-18** (463 if a new listing's missing days count) → keep ≥450 | 2027-02-15 | `reports/intraday_quality.json` (T-164, T-206) |
| KR8.2 | 80% interval for full-day volume made at 10:30 | none → covers 75–85% per segment, and absolute error ≥10% below ADV × static profile; **measured 2026-12-20 on the 58-name research set: dev 77.2% coverage and 46% gain, confirm 79.6% and 35%, holdout (opened once) 78.7% and 37.0% [34.5, 39.3]; adopted for the Nifty 50 names at 10:30; mid and small caps have no long history, so the per-segment part is untested there and they keep the static profile** | 2027-03-01 | `reports/intraday_volume.json` (T-172) |
| KR8.3 | pinball loss of remaining-day range quantiles vs the best of time-profile × ATR and EWMA | none → ≥3% lower at 10:30 and 13:00, walk-forward; **measured 2026-12-20 on the research set, confirm window: +2.7% at 10:30, +2.9% at 11:30, +4.0% at 13:00 (bar is 3% at both 10:30 and 13:00): not met, not adopted, not tuned afterwards, holdout not opened; the EWMA baseline stays** | 2027-03-01 | `reports/intraday_range.json` (T-173) |
| KR8.4 | candlestick, opening-range and VWAP rules studied under one rule written first, all results published with class E0–E3 | 0 → ≥20 patterns × 4 timeframes | 2027-03-12 | `reports/pattern_evidence.json` (T-184) |
| KR8.5 | features that pass the no-look-ahead truncation test | none → 100% | 2027-02-12 | T-178, T-193 |
| KR8.6 | working local product: stock panels, breadth, scanner, journal, replay | none → all five, p95 snapshot ≤20 s, scanner ≤1 s | 2027-03-31 | T-179, T-190, T-200 |

| ID | Rule |
|---|---|
| K-7 | KR8.1 below 450 names on 2027-02-15, or Yahoo unusable with no second source → no live panels; intraday stays a research track on the 59-name set |
| K-8 | no pattern or opening-range rule reaches class E3 on the holdout → ship the ledger as "no measurable edge after costs" (education, not signals); drop any rule-based output |
Guardrail added: no screen shows a stock-level intraday statistic without its n and interval. K-4 stays: the next-day range band is a separate, met result.

## Guardrails (must not get worse)
No direction signal shown as usable · forecasts withheld when data > 5 days old · all tests pass before any push · no secrets or holdings in the repo · the public site is built only from committed code (T-212).

## Scope
| MoSCoW | Items |
|---|---|
| Must | daily refresh, forward ledger and grading, backup, licence decision |
| Should | CI on push, fresh-install check, scorecard with uncertainty |
| Could | split `web/app.js`, retest option features after 12 more months |
| Won't | buy/sell signals, order execution, multi-user accounts, public hosting of the live server, more model search on the same history |

## Success and kill criteria
| ID | Rule |
|---|---|
| S-1 | success: KR1.2 and KR1.3 met on 2027-03-31 |
| K-1 | forward 5-day AUC < 0.55 with ≥60 data dates (quote its interval) → stop presenting forecasts as useful; show history only |
| K-2 | KR1.1 below 30 dates on 2027-01-31 → fix automation before any feature work |
| K-3 | source terms forbid republication → take the public snapshot down within 7 days |

### Interim verdict per KR8.x (T-204, written 2026-12-20; the final one needs T-203's ten live sessions and the dates in the table)
| Item | Verdict | Numbers |
|---|---|---|
| Verdict on KR8.1 | on track | 484 of 499 names (463 if a new listing's missing days count) against ≥450; K-7 not triggered (date 2027-02-15; Yahoo worked every session since collection began; no second source exists, so a Yahoo outage is the live risk) |
| Verdict on KR8.2 | met for the Nifty 50, untested elsewhere | holdout gain 37.0% [34.5, 39.3] against ≥10%; coverage 78.7% inside 75–85% |
| Verdict on KR8.3 | not met | +2.7% at 10:30 and +4.0% at 13:00 on confirm against ≥3% at both |
| Verdict on KR8.4 | partly met | 600 pattern tests published (300 on 5-minute and 300 on 15-minute bars, all with a class); 3-minute and daily frames are not in the grid; no test is above E2 |
| Verdict on KR8.5 | met for what is registered | VWAP, bands, anchored VWAP, 20 detectors, volume and range clock inputs pass the truncation test; the spike feature (T-177) is not registered yet |
| Verdict on KR8.6 | built, one measurement missing | stock panel, breadth, scanner, journal and replay exist; snapshot p95 0.68 s (≤20 s) and scanner p95 1 ms (≤1 s); live network time unmeasured |
| Verdict on K-8 | in force by default | T-207 ran on the 2022 to 2026 research set: 84 fit discoveries, 8 passed confirm (all 15m engulfing reversals), holdout deliberately not opened because the set's 15m open and close fail the continuity check against Yahoo (B-84). No E3 anywhere. Nothing rule-based is shown. Testable at 12 months of Yahoo bars (about 2027-09-21) or with a clean multi-year source (T-160) |

