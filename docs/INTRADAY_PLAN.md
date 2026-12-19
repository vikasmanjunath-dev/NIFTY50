# Intraday track: plan (2026-12-18)

Status: **plan; data collection started 2026-12-18 (T-159, T-160, T-163, T-170 done); no features built yet.** IDs continue the project's scheme: O8, KR8.1–KR8.6, K-7, K-8, D-011–D-014, R-18–R-25, A-12–A-17, M14–M17, T-159–T-204. Owners of each fact: goals in [goals.md](../goals.md), design in [blueprint.md](../blueprint.md) §16, order in [PLAN.md](../PLAN.md), state in [TRACKER.md](../TRACKER.md).
Tags: `[F]` fact checked, `[A]` assumption, `[R]` risk.

## 1. Where the project stands
| Item | State |
|---|---|
| Daily data, 500 names (M10) | `[F]` 3.64M rows from 2020, price check 99.42% |
| Daily-move measures, screener, breadth (M13) | `[F]` built, local only (D-010) |
| Intraday direction | `[F]` hourly bars, AUC 0.51: no tradable direction (`reports/intraday_direction.json`) |
| Minute data | `[F]` 59 names, 2022-01-03 to 2026-11-13, monthly update, from a public dataset (`data/raw/intraday/`); **not** 500 names |
| Intraday bars, 500 names | `[F]` fetched 2026-12-18 from Yahoo: 5m and 15m for 60 sessions, 1m for 7, 64 MB; 482 of 497 names have ≥99.5% of 5-minute bars outside the last 15 minutes ([INTRADAY_SOURCES.md](INTRADAY_SOURCES.md)) |
| Live feed | `[F]` none yet; end-of-day jobs only |
| Spread estimators, hash-chained ledgers, walk-forward harness, evidence-rule habit | `[F]` exist and are reused |

Gap that remains: **history depth**. Yahoo serves 5m and 15m for 60 sessions and 1m for 7 and has no 3-minute interval, so long-history studies use the 59-name set (2022+) while a daily archive grows; a free broker API can add a year (D-011).

## 2. What the references say
| Evidence | Finding | Consequence here |
|---|---|---|
| SEBI study on FY23 equity-cash intraday: [Business Standard](https://www.business-standard.com/markets/news/7-in-10-intraday-traders-in-equity-cash-suffered-losses-in-fy23-sebi-study-124072400975_1.html) | 71% of individual intraday traders lost money; 80% of those with more than 500 trades | `[F]` Product must reduce over-trading and show costs (IF-20, IF-22); success is not "more trades" |
| SEBI F&O studies FY22–FY26: [Open](https://openthemagazine.com/business/sebi-fo-loss-study-explained-why-9-in-10-retail-traders-lost-91685-crore-in-fy26), [Business Today](https://www.businesstoday.in/personal-finance/story/87-7-of-fo-traders-lost-money-in-fy26-despite-sebi-curbs-why-retail-investors-keep-losing-567419-2026-11-14) | 93% lost over three years; 87.7% lost in FY26 (secondary report, primary PDF not opened) | `[A]` same lesson; derivatives are out of scope (equities only) |
| Sampath and Gopalaswamy 2020, tick data on NSE: [EconPapers](https://econpapers.repec.org/RePEc:sae:emffin:v:19:y:2020:i:3:p:271-295) | volume, trade count and volatility are highest at the open and the close (U shape) | `[F]` time-of-day baselines are mandatory (IF-01, IF-05, IF-06) |
| Singh and Gangwar, one-minute Nifty futures 2011–2018: [MPRA](https://mpra.ub.uni-muenchen.de/89689/1/MPRA_paper_89689.pdf) | U-shaped hourly volatility, falling over time | `[F]` rebuild profiles on a rolling window, not once |
| Intraday volume seasonality: [arXiv 1810.12099](https://arxiv.org/pdf/1810.12099) | stock-specific and cross-sectional seasonal profiles, non-stationary | `[F]` per-stock rolling profile with a robust scale |
| Duvinage, Mazza, Petitjean 2013, 83 candlestick rules on 5-minute DJIA stocks: [EconPapers](https://econpapers.repec.org/RePEc:taf:quantf:v:13:y:2013:i:7:p:1059-1070) | some patterns predict before costs; none beat buy-and-hold net of 0.05% one-way cost | `[F]` expect **net-of-cost nulls**; publish them (IF-10) |
| Sullivan, Timmermann, White 1999; Bajgrowicz and Scaillet 2012 (cited in [AEA 2024](https://www.aeaweb.org/conference/2024/program/paper/39bh2s45)) | technical rules lose significance after data-snooping and false-discovery control | `[F]` BH-FDR plus a holdout are non-negotiable (T-166, T-167) |
| Opening-range breakout on NSE | **no source found** | `[A]` untested here; study T-175 decides, nulls kept |
| SEBI retail algo framework (circulars 4 Feb 2025, extended; [SEBI](https://www.sebi.gov.in/legal/circulars/sep-2025/extension-of-timeline-for-implementation-of-sebi-circular-dated-february-04-2025-on-safer-participation-of-retail-investors-in-algorithmic-trading-_96979.html)) | brokers must register algos with the exchange; vendors act as agents | `[R]` no order routing, ever (R-18) |
| SEBI Research Analysts Regulations and 2025 amendment: [SEBI](https://www.sebi.gov.in/legal/regulations/aug-2025/securities-and-exchange-board-of-india-research-analysts-amendment-regulations-2025_95990.html) | registration applies to entities doing research and recommendations | `[R]` descriptive statistics, local only, wording checklist (T-201) |
| Broker and Yahoo limits, probed 2026-12-18 ([INTRADAY_SOURCES.md](INTRADAY_SOURCES.md)) | Yahoo: all 497 names, 5m/15m 60 sessions, 1m 7 sessions, summed volume 95.3% of NSE daily volume; Fyers free: 1 year intraday; Upstox: from 2022, conflicting per-request limits; Kite: paid `[A]` | `[F]` Yahoo now, broker for depth; volume only compared with Yahoo volume |

## 3. The trader we serve
Persona P1 (day trader, one to a few positions at a time, equities only: Nifty 50, Midcap 150, Nifty 500). A Bloomberg or quant-desk habit is: **context first, numbers with error bars, costs always visible, nothing without a baseline.** Jobs:
| Job | Question | Feature |
|---|---|---|
| Pick names | which stocks are in play, and is the volume real | IF-17 IF-01 IF-02 IF-24 |
| Time the day | is this a trend or range day, how much range is left | IF-05 IF-15 IF-16 |
| Read the bars | what has this pattern actually done on this stock, at this hour, after costs | IF-09 IF-10 IF-11 |
| Check the stack | do 3m, 5m, 15m and daily agree | IF-13 IF-14 |
| Size and cost | quantity for ₹X risk, break-even move, best hour | IF-20 IF-21 IF-06 |
| Learn | what do my own trades say, replay the day | IF-22 IF-23 |
Wedge: nobody shows retail traders **measured, cost-adjusted, multiplicity-corrected** pattern and time-of-day statistics next to their own journal. That is also the honest answer to the SEBI loss statistics.

## 4. Principles (each becomes a test)
1. **Conditional statistics, not signals** (D-013). Every stock-level number carries n and an interval, or it does not render (T-198).
2. **Evidence classes** on every pattern or rule: E0 too few cases (n < 100 or fewer than 30 stocks) · E1 no measurable effect · E2 significant before costs, not after · E3 passes FDR 5%, confirmed on the untouched last 12 months, mean net of cost above zero with its interval above zero. Only E3 may use words like "worked"; even E3 is not advice.
3. **No look-ahead**: completed bars only; every feature is recomputed on truncated data and must match (T-178).
4. **Rule before run** (`docs/INTRADAY_RULE.md`, T-167); failures are logged with successes in `docs/AUC_PLAN.md` style.
5. **Local only** (D-014): no intraday data in `dist/` or the public site; credentials in the environment, never in files.
6. **No order routing, no buy or sell wording** (R-18).

## 5. Feature catalogue (26 features, ranked)
Score = value .35 + evidence feasibility .25 + data availability .20 + ease .20, each 1–5 `[A]` judgement.

| ID | Feature | Group | Value | Evidence | Data | Ease | Score |
|---|---|---|---|---|---|---|---|
| IF-01 | Volume clock: cumulative volume vs own time-of-day curve, RVOL(t), projected day volume | Volume | 5 | 5 | 4 | 4 | **4.60** |
| IF-02 | Volume spike and absorption flags (effort vs result) | Volume | 4 | 4 | 4 | 4 | **4.00** |
| IF-03 | Session volume profile (point of control, value area) | Volume | 3 | 3 | 4 | 3 | **3.20** |
| IF-04 | Liquidity tier: delivery %, impact cost, circuit proximity | Volume | 3 | 4 | 4 | 4 | **3.65** |
| IF-05 | Range clock: range used vs expected, remaining-range 10/50/90 | Time | 5 | 4 | 4 | 3 | **4.15** |
| IF-06 | Best-hours heat map per stock: cost-to-range, volume share, reversals | Time | 4 | 5 | 4 | 4 | **4.25** |
| IF-07 | Session phase map (open drive, lull, afternoon, close) | Time | 3 | 5 | 4 | 5 | **4.10** |
| IF-08 | Event overlay: results day, expiry day, index changes | Time | 3 | 3 | 3 | 3 | **3.00** |
| IF-09 | Candlestick engine, 20 patterns, 3m/5m/15m/daily | Patterns | 3 | 5 | 4 | 3 | **3.70** |
| IF-10 | Pattern evidence ledger: frequency, forward move, interval, net of cost, evidence class | Patterns | 5 | 4 | 4 | 2 | **3.95** |
| IF-11 | Context-qualified patterns (volume, VWAP side, trend, day extreme) | Patterns | 4 | 3 | 4 | 3 | **3.55** |
| IF-12 | Pattern-state model (gated, null expected) | Patterns | 2 | 2 | 4 | 2 | **2.40** |
| IF-13 | Timeframe stack with completed bars only | Timeframes | 4 | 5 | 4 | 4 | **4.25** |
| IF-14 | Trend alignment score across 3m/5m/15m/daily | Timeframes | 4 | 3 | 4 | 3 | **3.55** |
| IF-15 | Opening range, gap and day-type statistics | Timeframes | 5 | 3 | 4 | 3 | **3.90** |
| IF-16 | VWAP toolkit: bands, anchored VWAP, reversion half-life | Timeframes | 4 | 4 | 4 | 4 | **4.00** |
| IF-17 | Stocks in play and leaders/laggards (market + sector split) | Cross-section | 5 | 3 | 4 | 3 | **3.90** |
| IF-18 | Intraday breadth by segment | Cross-section | 4 | 4 | 4 | 4 | **4.00** |
| IF-19 | Scanner and local alerts on descriptive states | Cross-section | 5 | 5 | 4 | 3 | **4.40** |
| IF-20 | Cost, break-even and slippage model | Execution | 5 | 5 | 5 | 4 | **4.80** |
| IF-21 | Risk sizer from remaining expected range | Execution | 4 | 5 | 5 | 4 | **4.45** |
| IF-22 | Trade journal analytics (local only) | Execution | 5 | 5 | 5 | 3 | **4.60** |
| IF-23 | Replay any past day bar by bar | Execution | 4 | 5 | 4 | 3 | **4.05** |
| IF-24 | Pre-market brief: stocks in play, expected range and volume | Execution | 4 | 4 | 4 | 4 | **4.00** |
| IF-25 | Feed health and bar completeness | Platform | 4 | 5 | 5 | 4 | **4.45** |
| IF-26 | Forward intraday ledger and live scorecard | Platform | 4 | 5 | 4 | 4 | **4.25** |

Top 8 by score: IF-20 (4.80), IF-01 (4.60), IF-22 (4.60), IF-21 (4.45), IF-25 (4.45), IF-19 (4.40), IF-06 (4.25), IF-13 (4.25).

### 5.1 Volume
- **IF-01 Volume clock.** Profile `s_b` = median share of the day's volume in 5-minute bucket b over the last 60 sessions (existing `time_of_day.parquet` has this for 59 names). RVOL(t) = cumulative volume ÷ (ADV20 × Σ s_b up to t). Projected day volume = cumulative ÷ Σ s_b, interval from the stock's own historical log-ratio quantiles per bucket. Test: 80% interval covers 75–85% (KR8.2).
- **IF-02 Spike and absorption.** Bar volume ÷ bucket median, robust z (MAD). Effort-versus-result = volume z ÷ |range z|. Flags: climax (volume z ≥ 3 and range z ≥ 2), absorption (volume z ≥ 3 and range z ≤ 0.5). Outcome measured: next-6-bar range expansion, not direction.
- **IF-03 Volume profile.** Session volume at price (bar volume placed at typical price, labelled approximate); point of control and 70% value area.
- **IF-04 Liquidity tier.** Previous-day delivery % vs usual (exists), spread proxy (Corwin–Schultz, Abdi–Ranaldo on bars), square-root impact for a stated quantity, distance to the circuit limit.
### 5.2 Time of day
- **IF-05 Range clock.** Deseasonalised intraday volatility (Andersen–Bollerslev style, per-bucket scale), then remaining-day range quantiles 10/50/90 at fixed clock times from quantile boosting on: range so far, opening range, prior-day ATR, RVOL(t), market range; conformal widening (Gibbs–Candès). Baselines: time-profile × ATR(14), EWMA. Adopt only if pinball loss ≥ 3% lower (mirrors KR4.1).
- **IF-06 Best hours.** Per stock and 5-minute bucket: median range, spread-plus-fee cost ÷ range, volume share, reversal frequency, stop-out probability for a fixed ATR-multiple stop. Output: the hours where cost-to-range is lowest.
- **IF-07 Phase map.** Pre-open 09:00–09:15, open drive 09:15–09:45, mid-morning, lull about 11:30–13:30, afternoon, close 14:30–15:30 (`[A]` boundaries fitted from the volume curve, not assumed).
- **IF-08 Event overlay.** Results day, monthly derivatives expiry day, index change days as flags on every statistic; results and meeting dates exist for the Nifty 50 and are being extended (T-156).
### 5.3 Candlesticks (the evidence-first engine)
- **IF-09 Engine.** 20 definitions: doji family, hammer and shooting star, marubozu, engulfing, harami, piercing and dark cloud, morning and evening star, three soldiers and crows, inside and outside bar, NR4 and NR7. Thresholds ATR-normalised and fixed in `docs/PATTERNS.md` before any study. Timeframes 3m, 5m, 15m, daily.
- **IF-10 Evidence ledger.** For each cell (pattern × timeframe × bucket × segment): n, share of stock-days, forward return at +1, +3, +6 bars, hit rate with Wilson interval, mean net of cost, maximum favourable and adverse excursion, and a permutation baseline matched on bucket and volatility regime. Grid is several thousand cells, so BH-FDR 5% across the grid and a Step-SPA style check on the top cells; fit on 2022–2024, confirm on the last 12 months. Everything published, nulls included.
- **IF-11 Context filters.** Only count a pattern at the day high or low, at VWAP, after a volume spike, or in a stated trend state; avoids naive hit rates.
- **IF-12 Pattern-state model.** Gradient boosting on bar-shape features for next-bar range expansion and, gated, for direction. Expected null for direction (`[F]` AUC 0.51 earlier).
### 5.4 Timeframes
- **IF-13 Stack.** 3m and 5m from 1-minute, 15m from 5-minute, daily from the existing store; 125, 75 and 25 bars in a full 375-minute session `[F]`; anchored at 09:15.
- **IF-14 Alignment.** Trend state per timeframe from EMA(20) slope, close versus VWAP and swing structure (fractal pivots); score = number of timeframes agreeing. Measured outcome: forward range and persistence; direction gated.
- **IF-15 Opening range and day type.** OR15 and OR30 width as ATR percentile; breakout and fakeout rates, time to break, retest rate; gap fill by gap bucket; multinomial day-type model (trend, range, reversal) from the first 30 minutes, scored by Brier against base rates.
- **IF-16 VWAP.** Session and anchored VWAP (open, prior high, prior low), ±1σ and ±2σ bands, Ornstein–Uhlenbeck half-life of close − VWAP by bucket.
### 5.5 Cross-section
- **IF-17 In play.** Gap × RVOL(t) × own-move z × meeting-today; own move = return − β·market − sector (extends the daily split in M13 to 5-minute snapshots); ranked within Nifty 50, Midcap 150 and Nifty 500.
- **IF-18 Breadth.** Advancers and decliners, share above VWAP, new day highs and lows, volume-weighted breadth, dispersion; per segment, per snapshot.
- **IF-19 Scanner.** Filters over every state above; saved scans; CSV; local alerts on descriptive triggers (no order links).
### 5.6 Execution, learning, platform
- **IF-20 Cost model.** Dated table of intraday equity charges (securities transaction tax, exchange transaction charge, SEBI fee, stamp duty, GST, brokerage input) `[A]` A-14: rates must be copied from official schedules with their date; break-even move in basis points and in ATRs.
- **IF-21 Risk sizer.** Quantity = rupee risk ÷ (stop distance), stop from the remaining-range quantiles; daily loss budget meter.
- **IF-22 Journal.** Import broker trade book CSV; P&L, expectancy and win rate by bucket with bootstrap intervals; hold time; cost share; flags for trades within 5 minutes after a loss and for trade counts above the SEBI-cited high-frequency band; stays on the machine.
- **IF-23 Replay.** Re-render any past day bar by bar; doubles as a leakage audit.
- **IF-24 Pre-market brief.** Existing pre-open page plus stocks in play, expected range and volume.
- **IF-25 Feed health.** Per symbol: bars present ÷ 375, last bar age, OHLC sanity, frozen price at a circuit.
- **IF-26 Forward ledger.** Every volume and range projection stored in a hash-chained ledger and graded at the close; live scorecard like the daily one.

## 6. Statistics and models toolkit
| Method | Use | Kind |
|---|---|---|
| Robust per-bucket median and MAD | profiles, spikes | description |
| Wilson interval, block bootstrap by date | every proportion and mean | measurement |
| Permutation baseline matched on bucket and volatility | pattern effects | measurement |
| Benjamini–Hochberg FDR; Romano–Wolf or Step-SPA; Holm for small families | grids | measurement |
| Purged walk-forward by date, last 12 months held out | all fits | protocol |
| Quantile gradient boosting, quantile loss (pinball) | remaining range | candidate |
| Conformal intervals (split and adaptive) | coverage near target | candidate |
| HAR-RV with intraday seasonal factor | range baseline and candidate | candidate |
| Multinomial logistic and boosting; Brier and log loss | day type | candidate |
| Ornstein–Uhlenbeck fit | VWAP reversion half-life | description |
| Corwin–Schultz, Abdi–Ranaldo, Roll | spread from bars | description |
| Square-root impact law | cost for a stated size | description |
| Hidden Markov regimes (existing `regime_learned.py`) | trend vs range backdrop | candidate |
| Deflated Sharpe, probability of backtest overfitting | only if a rule is ever shown as a strategy | measurement |

## 7. Data and decisions
D-011 intraday source (criteria: coverage .30, history depth .15, terms .20, owner effort and credentials .15, cost .20; scores 1–5 `[A]`, revised 2026-12-18 after probing):
| Option | Cov | Depth | Terms | Effort | Cost | Score |
|---|---|---|---|---|---|---|
| A. Public minute dataset (59 names, monthly) | 1 | 4 | 2 | 5 | 5 | 3.05 |
| B. Free broker API under the owner's own account | 5 | 4 | 3 | 3 | 5 | **4.15** |
| C. Paid vendor or exchange data licence | 5 | 5 | 5 | 2 | 1 | 3.75 |
| D. Yahoo through yfinance (measured: 497/497, 60 sessions of 5m) | 5 | 2 | 2 | 5 | 5 | 3.95 |
Pick **D now** (no credential, already collecting) **and B for depth** (Fyers Standard first: 1 year, 100 days per request) when the owner supplies a token; A stays the long-history research set. Revisit if Yahoo's endpoint breaks or refuses the daily load, or use goes beyond personal analysis → C. T-160 is accepted as D with B optional (owner may change).
D-012 timeframes and storage: 1-minute kept 90 days, 5-minute 3 years, 15-minute and daily derived. 500 names × 75 bars × 250 days ≈ 9.4M five-minute rows a year; one-minute for 90 days ≈ 7M rows `[A]`; target ≤ 1.2 GB total (A-11 keeps the 2 GB cap). Consequence: **3-minute studies reach back only as far as 1-minute data**: 90 days for 500 names, 2022 onward for the 59.
D-013 evidence policy: conditional statistics with classes E0–E3 (section 4); no direction output unless E3; the daily forecast ledgers stay as they are.
D-014 local only: extends D-010. Intraday data never enters `dist/`; export test (T-201).

## 8. Architecture and budgets
```mermaid
flowchart LR
  S[source adapter: backfill + live] --> Q[quality checks] --> B[(1m 90d, 5m 3y Parquet)]
  B --> G[aggregator 3m/5m/15m, completed bars only]
  G --> F[features: volume clock, range clock, VWAP, patterns, trend]
  D[(daily store M10)] --> F
  F --> N[snapshot every 5 min] --> L[(intraday ledger)]
  N --> A[/api/i500/*, local/] --> U[panels, scanner, replay]
  J[trade book CSV, local] --> U
  E[(research reports)] --> U
```
| NFR | Number |
|---|---|
| Bar close to snapshot, p95 | ≤ 10 s |
| Snapshot for 500 names, p95 | ≤ 20 s |
| Scanner query on 500 rows, p95 | ≤ 1 s |
| Bar completeness per symbol-day | ≥ 99.5% of 375 minutes; ≥ 450 of 500 names meet it (KR8.1) |
| Storage | ≤ 1.2 GB |
| Replay equals stored values | 100% of features |
| Page contrast | ≥ 4.5:1; no horizontal scroll at 320 px |

## 9. Risks and assumptions
| ID | Risk | P×I | Mitigation | Trigger |
|---|---|---|---|---|
| R-18 | stock-level intraday output read as advice or research needing registration | 3×5=15 | descriptive only, local, no buy/sell words, no order routing, wording test (T-198), review (T-201) | any screen with a bare call |
| R-19 | data terms forbid storing or showing the feed | 3×4=12 | read terms first (T-159), local only (D-014) | terms say no local storage |
| R-20 | thousands of pattern cells produce luck | 4×4=16 | FDR, holdout, rule first, publish nulls | gain in sample absent in holdout |
| R-21 | incomplete-bar or future-data leak in multi-timeframe features | 3×5=15 | completed bars only, truncation test, replay | any truncation mismatch |
| R-22 | storage or refresh time breaks the 2 GB cap | 3×3=9 | rolling 1-minute window, monthly partitions | > 1.2 GB |
| R-23 | traders over-trade on statistics, which is how most lose | 4×4=16 | cost always shown, n and interval rule, journal shows over-trading | tests T-198 fail |
| R-24 | 500-name recompute is too slow | 3×3=9 | vectorised per bar, incremental state | p95 > 20 s |
| R-25 | split, bonus or circuit days create false bars | 3×3=9 | daily factors applied to intraday, frozen-bar flag | quality report flags |
| A-12 | the chosen source returns ≥ 2 years of 5-minute bars for 500 names | | | **false for Yahoo (60 sessions)**; open for a broker API |
| A-13 | the owner can open an API-enabled broker account for depth (optional) | | | T-160 |
| A-14 | charge rates are copied from current official schedules | | | T-168 done: rates copied from the Zerodha charges page (a broker copy, no effective date) and dated 2026-12-20; replace with the NSE, SEBI and income-tax circulars when read |
| A-15 | agent sessions deliver ~22 h a week; owner time ≤ 12 h in 13 weeks | | | weekly tracker hours |
| A-16 | 5-minute polling latency is acceptable for planning, not scalping | | | user feedback after T-203 |
| A-17 | NSE monthly derivatives expiry weekday is read from the exchange calendar, not assumed | | | T-161 calendar |

## 10. Three-month roadmap (14 weeks, 2026-12-21 to 2027-03-31)
| M | Goal | Weeks | Tasks | Exit criteria | P50 h | P90 h (+20%) |
|---|---|---|---|---|---|---|
| M14 | data and research harness | W1–W4, to 2027-01-15 | T-159…T-170, T-205, T-206 | 497-name bars collected daily; harness passes synthetic null; rule committed | 65 | 98 (117) |
| M15 | volume and range engine | W5–W8, to 2027-02-12 | T-171…T-182 | KR8.2 and KR8.3 studies reported; look-ahead suite green; snapshot p95 ≤ 20 s | 84 | 126 (151) |
| M16 | patterns, timeframes, scanner, journal | W9–W12, to 2027-03-12 | T-183…T-194 | KR8.4 grid published; scanner p95 ≤ 1 s | 84 | 126 (151) |
| M17 | UI, hardening, launch | W13–W14, to 2027-03-31 | T-195…T-204 | KR8.6; ten graded sessions; K-7 and K-8 verdicts | 57 | 86 (103) |
Total 290 h P50, 435 h P90, 522 h with the buffer. Critical path: T-206 (daily collection, running from W1) → T-171 → T-172/T-173 → T-179 → T-182 → T-195; the owner is off the critical path (T-160 default accepted). Risk: only ~60 sessions exist when M15 starts, so volume and range studies carry wide intervals until the archive or a broker backfill grows (re-baseline rule: slip over 20% needs an ADR).
Week plan: W1 T-159 T-161 T-163 T-170 (done 2026-12-18) · W2 T-160 T-166 T-167 · W3 T-162 T-206 · W4 T-164 T-165 T-168 T-169 T-205 · W5 T-171 T-172 · W6 T-173 T-174 · W7 T-175 T-176 T-177 · W8 T-178 T-179 T-180 T-181 T-182 · W9 T-183 T-184 · W10 T-185 T-186 T-187 · W11 T-188 T-189 T-190 T-191 · W12 T-192 T-193 T-194 · W13 T-195 T-196 T-197 T-198 T-199 · W14 T-200 T-201 T-202 T-203 T-204.
Definition of ready: dependencies done, acceptance written. Definition of done: test written and passing, seen working, bug and tracker updated, small commit.
Success and kill rules live in goals.md (O8, K-7, K-8).

## 11. Pre-mortem and red-team
Dead by 2027-06 because: (1) Yahoo changes or blocks its endpoint and no second source is in place, leaving the 59-name research set (K-7); (2) every pattern is a null after costs and the product feels empty, which is why the evidence ledger, cost model and journal are the product and the patterns are one input; (3) users treat a 52% hit rate as an edge; (4) regulatory reading changes (R-18).
Five gaps found and fixed in this plan: 1 3-minute history is only 90 days for 500 names → D-012 states it · 2 owner decision on the critical path → fallback fixed · 3 pattern grid size → FDR plus holdout in the rule · 4 SEBI wording → T-198 and T-201 · 5 refresh load → rolling 1-minute window and T-179 budget.
Top assumptions to falsify first: A-12 (T-159, week 1), A-14 (T-168), volume-profile stability (T-172).

## 12. Not in scope
Derivatives, order routing or execution, signals sold as advice, tick-by-tick order book, public hosting of any intraday statistic.
