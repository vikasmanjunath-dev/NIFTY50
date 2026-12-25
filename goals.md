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
| KR4.1 | pinball loss of the 80% next-day high-low band vs the **best** of ATR(14), previous range and EWMA, 2021+ walk-forward | 0% → ≥3% lower; **met in back-test 2026-11-29: 6.3%** | 2026-12-31 | `scripts/study/run_range_study.py` (T-020) |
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

Verdict K-7 (2026-12-25, interim; the rule's date is 2027-02-15): not triggered on the latest report. `reports/intraday_quality.json`: **484 of 499 names** hold ≥99.5% of expected 5-minute bars over 60 sessions (data to 2026-12-18), against ≥450; counting a new listing's missing days it is **463**, still above. There is no second intraday source (D-031), so Yahoo becoming unusable would trigger K-7 by itself. Read again on 2027-02-15.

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

## Quant Lens (added 2026-12-25)
Design: [blueprint.md §17](blueprint.md). Purpose: a user judges a stock or their own mix from numbers, each saying how far to trust it. No rating, score, pick or direction (D-018).

**Six questions it must answer:** how far can it move · how much can I lose · what moves it (market, sector, itself) · is today unusual · what is coming · what do my holdings do together.

| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O9 | Answer the six questions with numbers that state their reliability | | | |
| KR9.1 | stock-page metrics showing class, n and as-of date | 0 → 100% | 2027-03-26 | API test (T-232, T-233) |
| KR9.2 | 1-day 95% loss figure holds | pooled 5.4% in a probe to 2024 → pooled rate inside the 90% acceptance band of a correct method for that period, ≥90% of stocks with ≥250 days in 2–8%; each year reported, not gated | 2027-02-12 | `reports/var_study.json` (T-226, T-229, T-346) |
| KR9.3 | mix volatility is not understated | standardised mix moves about 1.25 in a proxy probe → 0.9–1.1, and QLIKE no worse than today's method | 2027-02-12 | `reports/cov_study.json` (T-228) |
| KR9.4 | shown values reproduced by independent code from raw files | none → 100% of metrics, 50 stocks | 2027-04-23 | T-236 |
| KR9.5 | owner answers the six questions for 3 stocks and own mix | unmeasured → ≤5 min, no help, no wrong reading | 2027-04-23 | T-238 |

**Guardrails:** forward ledger and frozen model untouched (D-009) · no buy, sell, target, score or rating wording · evening refresh +≤3 min · no Quant Lens file in the public copy · a metric short of its minimum n shows the reason, not a number.

| ID | Kill / pivot rule |
|---|---|
| K-9 | no loss method meets KR9.2 on confirm → show only historical facts (worst days, drawdown), no VaR |
| K-10 | KR9.5 failed twice → cut to the panels the owner used |

**Non-goals:** stock picking, ranking by expected return, price targets, factor or alpha signals (tested: `reports/rank_study500.json`, no evidence), ROE, P/B, debt or market-cap metrics (no balance sheet or share count), live prices, hosting for other people.

## 2027 (added 2026-12-25; ideas [docs/BRAINSTORM.md](docs/BRAINSTORM.md), order [PLAN.md](PLAN.md))
**Vision 2027:** one place where an investor sees what they hold, what could hurt it, why it moved and what is coming, and can check how often each number has been right.

**Problem:** screeners show many figures; none found in a 2026-12-25 web search states per-figure reliability `[A]`. This project's own record has holes (81% timely) and its evening run succeeded in 50 of 72 tries `[F]`, so trust has to be earned before features.

### Personas
| ID | Who | Job | Pain | Priority |
|---|---|---|---|---|
| P1 | owner-investor | each evening: what changed in my risk | numbers without reliability | primary |
| P3 | long-term holder (view preset) | how concentrated, how deep can it fall | intraday noise | second |
| P4 | learner | understand each number on own holdings | jargon | second |
| P5 | a second local user | install and read it unaided | setup, wording | only after KR14.3 |

### North star: kept-promise rate (D-022)
Share of the app's claim types (probability, range, band, loss figure, mix swing) inside their stated tolerance on forward records. A claim type with too few dates counts as "not yet", never as kept. Forward 5-day AUC (KR1.2) remains the verdict metric until 2027-03-31.

| Input metric | Definition |
|---|---|
| timely record rate | trading days recorded before the next open |
| coverage | index members with a forecast |
| freshness | sources inside their limit |
| claims under forward check | claim types with a ledger ÷ claim types shown |
| weekly use | days per week the owner opens a risk view (local count) |

### Objectives
| ID | Objective / key result | Baseline → target | By | Measured by |
|---|---|---|---|---|
| O10 | Keep every promise | | | |
| KR10.1 | kept-promise rate | unmeasured → ≥5 claim types judged and ≥80% inside their 90% acceptance band (a correct set of 5 passes 92% of the time if independent) | 2027-12-31 | `reports/kept_promises.json` (T-255…) |
| KR10.2 | timely record rate | 81% → ≥90% in March, ≥95% over the year (≥98% stretch) | 2027-12-31 | `forward_report.py` |
| KR10.3 | evening refresh p95 | 136 min → ≤45 | 2027-03-31 | run log |
| KR10.4 | stock-days differing from NSE by >0.5 point, unexplained | unmeasured nightly → ≤0.5% | 2027-03-31 | `reports/price_check50.json` (T-250) |
| KR1.4 | forward 5-day AUC over ≥200 timely dates | 0.668 on 17 dates → ≥0.60 with its interval (a model as good as back-test passes about 2 in 3) | 2027-12-31 | `forward_report.py` |
| O11 | A mix workbench the owner uses | | | |
| KR11.1 | holdings file to risk view | manual typing → ≤2 min | 2027-06-25 | timed run (T-269, x9) |
| KR11.2 | forward mix loss breaches, 100 fixed shadow mixes | none → pooled 3–8.5% over ≥125 sessions; the owner's own mix is reported, not judged | 2027-12-31 | mix ledger (T-279, T-347) |
| KR11.3 | weeks with ≥3 days of use | unmeasured → 8 in a row | 2027-09-30 | local count |
| O12 | A reader understands it | | | |
| KR12.1 | two outside readers answer the six questions | 0 → 2, ≤8 min, no wrong reading | 2027-09-24 | T-299 |
| KR12.2 | shown measures with a definition and limit | 0 → 100% | 2027-09-24 | registry test |
| KR12.3 | journal entries graded | 0 → ≥30 | 2027-12-31 | journal |
| O13 | Widen only where it holds | | | |
| KR13.1 | names with quant panels | 0 → ≥475, failed segments show no loss figure | 2027-09-30 | coverage check |
| KR13.2 | build-or-drop verdict per new data source | 0 → 4 | 2027-08-31 | ADR |
| O14 | Survive the owner's laptop and absence | | | |
| KR14.1 | restore drills on a second machine | 0 → 4 (one a quarter) | 2027-12-31 | tracker |
| KR14.2 | clean install to first screen | unmeasured → ≤30 min | 2027-10-29 | timed run |
| KR14.3 | written legal position before anyone else uses it | none → filed | 2027-10-29 | T-327 |

### 2027 scope
| MoSCoW | Items |
|---|---|
| Must | timely record, data contracts, price cross-check, scoreboard, verdicts, loss and mix figures that passed their tests |
| Should | holdings import, mix workbench, calendar and brief, explanations |
| Could | 500 panels, journal, trade book, new data spikes, packaging spike |
| Won't | signals, targets, ratings, order routing, hosted accounts, paid product, derivatives, direction models |

### Guardrails
Those above, plus: no new feature while two or more trading days were missed in the past 20 · no figure whose forward breach rate left its bounds for 40 sessions · no price-move alerts · no model change without a rule committed first · no holdings in a URL, log or export.

### Success and kill, 2027
| ID | Date | Rule |
|---|---|---|
| S-2 | 2027-12-31 | success: KR10.1 met, KR10.2 ≥95% over the year, KR11.3 met |
| K-11 | 2027-02-12 | beta interval half-width over 0.5 for more than 30% of names → no per-stock shock, mix shock only |
| K-12 | 2027-06-30 | owner opens a risk view on fewer than 1 day a week for 8 weeks → stop features, keep the record |
| K-13 | any | price source broken over 14 days with no second path → freeze forecasts, show history |
| K-14 | 2027-09-30 | kept-promise rate under 50% → withdraw the failing figures |
| K-15 | 2027-03-31 | timely rate under 90% in March → move the job to an always-on machine or lower the claim to "when recorded" |

### Can these targets be judged? (simulated 2026-12-25, block resampling; reproduced by `scripts/study/rule_power.py` → `reports/rule_power.json`)
| Rule | If the method is as good as history says | Meaning |
|---|---|---|
| S-1 / KR1.2: 5-day AUC ≥0.65 at 60–70 dates | passes about 13% | a miss on 03-31 would say little. Rule left as set before results; read it with its interval |
| K-1: AUC <0.55 at ≥60 dates | fires about 15–20% | a trigger may be chance. Rule unchanged; owner may decide a confirmation period before 03-31 results are read |
| one-mix loss breaches in 3–7%, 125 sessions | fails about 60% | useless as a gate, so KR11.2 uses 100 shadow mixes and a wider band |
| mix volatility level in 0.9–1.1, 230 sessions | passes about 97% | KR9.3 is judgeable |
| Q4 timely rate ≥98% | passes 65% at a 2% miss rate, 18% at 5% | kept as a stretch only |
Source: back-test forecasts 2022–2026 (about 16 independent 70-date windows, so these odds are themselves rough) and prices to 2024.

### Readings, 2026-12-25 (`scripts/forward_report.py`, run log)
| Measure | Reading | Target | State |
|---|---|---|---|
| Dates recorded in time (KR1.1) | 17 (2026-12-24 counts once the 12-28 bar is stored) | 60 by 03-31 | open; K-2 needs 30 by 01-31 |
| Forward 5-day AUC (KR1.2) | 0.664 on 746 graded, no interval yet | ≥0.65 by 03-31 | too early |
| 90% range coverage (KR1.3) | 95% | 85–93% | off (R-28) |
| Refresh p95 (KR10.3) | 2 timed runs only | ≤45 min | not measurable yet |
| Refresh runs ok | 51 of 73 | — | 70% |
No verdict is due before 2027-01-31; no `Verdict` line is written yet.

### Quant study results, 2026-12-25 (`reports/holdout.json`)
| Measure | Result | State |
|---|---|---|
| 1-day loss figure (KR9.2) | Student-t passes confirm and holdout; 90% interval of the breach rate contains 5% | met, with holdout breaches at 6.2% |
| Mix volatility (KR9.3) | standardised moves 1.04 on holdout against 1.23 for the method the app uses today | met; the live page understates swings until T-234 |
| Beta shock (K-11) | 0% of names have a wide interval | not triggered |
