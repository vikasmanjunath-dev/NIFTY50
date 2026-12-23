# Blueprint (how)
Goals: [goals.md](goals.md). Module list: [nifty_analyser/README.md](nifty_analyser/README.md). Routes: [docs/API.md](docs/API.md). Pipelines: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Run: [docs/OPERATIONS.md](docs/OPERATIONS.md). Protections: [docs/SECURITY.md](docs/SECURITY.md).

## 1. Scope boundary
In: Nifty 50 end-of-day data, volatility forecasts, filings search and guarded answers, local web app, read-only public snapshot, Nifty 500 (§15, local), intraday statistics (§16, local). Out: trading, order routing, accounts, public intraday.

## 2. Architecture
L1 context:
```mermaid
flowchart LR
  O((Owner)) <--> S[STM on the owner's Mac]
  S --> P[Public read-only copy] --> G((Visitor))
  X[Yahoo, NSE, Hugging Face] --> S
```
L2 containers, then L3 components:
```mermaid
flowchart LR
  subgraph ext[External, untrusted]
    Y[Yahoo]; N[NSE]; H[Hugging Face]; V[Vercel]
  end
  U((Owner)) --> W
  G((Visitor)) --> V
  subgraph mac[Owner's Mac, trusted]
    J[Refresh job] --> D[(data/ parquet)]
    D --> M[Forecaster] --> L[(Hash-chained ledgers)]
    M --> S[volatility_latest.json]
    W[Browser app] --> A[FastAPI 127.0.0.1] --> D & S & L
    A --> O[Ollama]
    X[Static export] --> V
  end
  Y --> J; N --> J; H -.research.-> D; A --> X
```
| Component (L3) | Responsibility | Code |
|---|---|---|
| Ingest | point-in-time rows; drop unfinished bars; never shrink files | `data/` |
| Features, models | volatility terms; linear + boosted blend; ranges | `features/`, `models/` |
| Forecaster | train on realised outcomes, record, grade | `ops/vol_forecast.py` |
| Web | read-only JSON, protected refresh | `ops/web.py`, `web/` |
| API v3 | direction (mostly abstains), evidence, explain, kill switch | `ops/api.py` |
| Export | JSON snapshot plus browser shim | `scripts/export_static.py` |
| Nifty 500 | separate store, model tag, ledger (§15, D-009) | `data/bhav500.py`, `scripts/*500*` |
| Intraday | 5-minute state table, ledger, `/api/i500/*` (§16) | `features/intraday_*`, `ops/intraday_*` |
| Schedulers | launchd: refresh 19:00, pre-open 08:30, shakedown; desktop task: publish | `scripts/launchd/`, `daily_publish.sh` |

## 3. Stack
| Choice | Why | Rejected |
|---|---|---|
| Python 3.12, pandas, LightGBM, scikit-learn | existing, fits tabular data | deep models: no gain measured |
| Parquet + JSON lines files | one user, no server to run | database: no concurrent users |
| FastAPI on localhost | typed, small | desktop shell: more upkeep |
| Plain HTML/CSS/JS | no build step, strict CSP | React: tooling cost for one page app |
| Vercel static | no server to attack | hosting the API: no login |
| Ollama local models | filings stay on device | hosted LLM: cost, data leaves |

## 4. Data
```mermaid
erDiagram
  INSTRUMENT ||--o{ BAR : has
  INSTRUMENT ||--o{ FILING : publishes
  INSTRUMENT ||--o{ MEETING : announces
  BAR }o--o{ FORECAST : informs
  FORECAST ||--|| LEDGER_ENTRY : recorded_in
  BAR { string instrument_id; datetime event_time; datetime available_time; float close; string quality_flag }
  LEDGER_ENTRY { int seq; string date; int horizon_days; json forecasts; string prev_hash; string hash }
```
Retention: keep everything; raw is re-downloadable except ledgers (irreplaceable, `data/processed/*.jsonl`). Migrations: ledger payload is versioned by `model` tag; new fields must be optional.

## 5. Interfaces
Routes in [docs/API.md](docs/API.md). Errors: 404 unknown id, 422 bad input, 403 foreign refresh, 409 refresh running; pages show status `OK/STALE/HALTED/NO_DATA`. Versioning: `/v3/*` contract; `/api/*` is private to the app. Idempotency: a forecast is recorded once per (date, horizon).

## 6. Flows
```mermaid
sequenceDiagram
  participant J as Refresh
  participant Y as Vendor
  participant F as Files
  participant L as Ledger
  J->>Y: prices, meetings, filings
  Y-->>J: rows
  J->>F: atomic write (only if not shorter)
  J->>L: append forecast (file lock) if ≥95% members have the date
```
```mermaid
sequenceDiagram
  participant J as Refresh
  participant Y as Vendor
  participant A as App
  Note over J,Y: failure 1: truncated or missing data
  J->>Y: request
  Y-->>J: short history
  J-->>J: refuse overwrite, keep file
  A-->>A: after 5 days show STALE, no forecasts
  Note over J,A: failure 2: crash mid-write
  J--xL: torn ledger line
  A-->>A: skip line, report chain broken, keep serving
```

## 7. Non-functional targets
| ID | Target | Now |
|---|---|---|
| N1 | page data p95 < 200 ms warm | `[F]` ≤70 ms; record 286 ms on first call after change |
| N2 | first System page < 1 s after start | `[F]` 0.23 s |
| N3 | evening refresh p95 ≤45 min (KR6.2) | `[F]` **missed**: p50 16, p95 138 min over the last 30 runs; Mac slept mid-run on 12-16 (D-017) |
| N4 | data age shown; forecasts withheld > 5 days | `[F]` |
| N5 | ledger RPO ≤ 7 days, RTO ≤ 1 h | iCloud copy on each refresh; restore not rehearsed on another machine |
| N6 | running cost ₹0/month (free tiers) | `[A]` A-03 |
| N7 | WCAG 2.1 AA contrast, keyboard use | `[F]` contrast tested; no screen-reader test |
| N8 | forecast recorded before the next open on ≥95% of trading days (KR2.1) | `[F]` 81% (17/21) |

## 8. Security and privacy
| STRIDE | Threat | Mitigation | Gap |
|---|---|---|---|
| Spoofing | foreign site reaches localhost | host check, same-origin + custom header on refresh | no login (by design) |
| Tampering | edit history | hash chains | whole-file rewrite possible without backup |
| Repudiation | "forecast made after outcome" | timestamped chain | chain not anchored externally (T-012) |
| Info disclosure | public export leaks owner activity | stripped | licence of data (R-03) |
| DoS | malformed input | validation, fuzzed routes | none known |
| Elevation | hostile filing text | textContent, CSP, answer guardrails | guardrails check support, not truth |
Secrets: only `STM_ADMIN_TOKEN` (env) and Vercel CLI login; none in repo. PII: none stored; holdings stay in the browser.

## 9. AI components
| Use | Model | Guardrail | Budget | Eval |
|---|---|---|---|---|
| explain | `qwen3:8b` local | citations, numbers, overlap, abstain | local, no fee | `scripts/run_explain_eval.py` |
| retrieval | `mxbai-embed-large` + BM25 | time firewall | local | `reports/judged_eval.json` |
Fallback: evidence-only digest, or BM25 only.

## 10. Delivery and observability
Env: one (owner's Mac) plus static prod. CI: tests on push (`.github/workflows/test.yml`). Deploy: daily task ~19:00 runs `scripts/daily_publish.sh` on the working folder, only if it is clean and tests pass (R-04). Rollback: redeploy a previous commit's export, or Vercel's previous deployment. Observability: audit log, System page, publish live-check; a run log and missed-day notice on System (no push alert).

## 11. Tests and layout
pytest: unit, route, point-in-time, doc-freshness, static checks; `scripts/smoke_web.py` on real data. Not covered: coverage %, load, browser automation. Layout and generated docs: [docs/README.md](docs/README.md); regenerate with `scripts/build_docs.py`.

## 12. Decisions
| ID | Decision | Options (score /5, weights: honesty .4, effort .3, risk .3) | Consequence | Revisit when |
|---|---|---|---|---|
| D-001 | forecast volatility, not direction | volatility 4.4 · direction 1.8 · rank 2.6 | no trade signal | new data type |
| D-002 | files, not a database | files 4.2 · SQLite 3.6 · Postgres 2.2 | simple; single writer locks | second user |
| D-003 | localhost app, static public copy | static 4.1 · hosted API 2.0 · none 3.9 | public copy has no Ask/refresh | login needed |
| D-004 | single `main` branch (owner's rule) | main 3.8 · feature branches 3.7 · trunk+CI 4.0 | no review gate | second contributor |
| D-005 | keep the public snapshot online (owner, 2026-11-28), against the recommendation | private 4.6 · summaries only 3.8 · as now 2.0 | terms still unread; owner accepts R-03; cannot recall what was published | any notice from a source, terms read, or wider sharing (K-3) |
Reversibility: all cheap except published data (D-005: cannot be recalled).

| D-006 | quant/intraday scope: next-session risk from daily data first (weights: evidence .4, effort .3, risk .3) | next-day range 4.5 · live intraday feed 2.1 · intraday direction signals 1.4 · time-of-day profile 3.2 | no live prices, no signals, no orders | KR4.1 passes and owner funds a feed |
| D-007 | universe: point-in-time liquidity universe (top 750 by 6-month traded value) for research, official index tags for display. Scores (accuracy .4, effort .3, risk .3): liquidity rank 4.3 · today's members backfilled 2.4 · bought historical lists 3.0 | no survivorship bias; tags before the first saved list are unknown | a free dated constituent archive is found |
| D-008 | prices from NSE `sec_bhavdata_full`, one file a day for all stocks. Scores (coverage .4, effort .3, risk .3): bhavcopy 4.4 · Yahoo per ticker 2.6 · paid feed 2.9 | own adjustment factors needed (R-12); adds VWAP, trade count, delivery | A-08 false, or files withdrawn |
| D-009 | two tracks: Nifty 50 model and ledger frozen; Nifty 500 gets its own model tag and ledger. Scores (evidence .5, effort .2, risk .3): two tracks 4.6 · one retrained model 2.4 · 500 only 1.9 | forward test stays valid; two things to run | after 2027-03-31 verdict |
| D-010 | public copy stays Nifty 50 until the licence and advice risks are reviewed. Scores (risk .5, value .3, effort .2): Nifty 50 4.2 · all 500 2.3 · summaries only 3.4 | 450 stocks are local only | owner asks to publish |
| D-011 | intraday source: Yahoo through yfinance now (measured 2026-12-18: 497 of 497 names, 5m and 15m for 60 sessions, 1m for 7), plus a free broker API for depth when the owner supplies a token (Fyers Standard first). Scores (coverage .30, depth .15, terms .20, owner effort .15, cost .20): free broker API 4.15 · Yahoo 3.95 · paid licence 3.75 · public minute dataset (59 names) 3.05 | personal and local use only; a daily fetch builds the archive; volume compared only with Yahoo volume (it sums to 95.3% of NSE daily volume); order routing stays out | Yahoo blocks or breaks, or use goes beyond personal analysis → paid licence |
| D-012 | bars: 1-minute kept 90 days, 5-minute 3 years, 15-minute and daily derived; 3-minute from 1-minute. Scores (storage .4, research power .4, effort .2): this 4.2 · 1-minute for 3 years 2.9 · 5-minute only 3.3 | ≤1.2 GB; 3-minute studies on 500 names reach 90 days back, on the 59 names to 2022 | owner raises the 2 GB cap |
| D-013 | outputs are conditional statistics with evidence classes E0–E3; direction only at E3. Scores (honesty .4, risk .4, value .2): this 4.4 · pattern signals with hit rates 2.0 · no patterns at all 3.2 | nulls are published; the product value is evidence, costs and the journal | an E3 result appears and the owner reviews wording |
| D-014 | intraday data and statistics are local only, extending D-010 | export test must find no intraday file in `dist/` | licence reviewed and owner asks to publish |
| D-015 | evidence = ledger entries written before the next session's 09:15 IST; later ones are reported separately, never dropped from the ledger. Scores (honesty .5, sample .3, effort .2): this 4.5 · same evening only 3.9 · all entries 3.5 | 11-25, 11-26, 12-22 leave KR1.x (17 of 20 dates stay). Chosen after seeing AUC 0.690, so both figures are always shown. Adopted by the owner 2026-12-23 | before the first KR1.x verdict (2027-01-31); frozen after it |
| D-016 | publish guard: check clean tree and same HEAD again after export, before deploy. Scores (safety .5, effort .3, breakage .2): this 4.0 · export from a HEAD worktree 3.7 · start-only check (now) 3.0 | an edit during a run stops the deploy; a change made and reverted during export still passes | it happens again → worktree export |
| D-017 | jobs hold the Mac awake while running (reuse `ops/preopen.keep_awake`). Scores (coverage .5, effort .2, risk .3): this 4.0 · this plus `pmset repeat` wake 4.0 (owner, sudo) · cloud host 3.3 (data leaves, D-014) | does not wake a sleeping Mac or survive a closed lid | still <95% on 2027-01-15 → owner sets the wake |

## 14b. Intraday risk design
| Part | Design |
|---|---|
| Target | log(next-session high/low); quantiles 10/90 |
| Inputs | existing daily features (`features/volatility*.py`, h=1) plus previous range and gap; all known at the close |
| Baselines | ATR(14) band, previous day's range, EWMA; same rows |
| Study | purged walk-forward, date-block interval; adoption rule fixed before the run (KR4.1) |
| Output | `band_low/high` per stock in the forecast JSON; ledger kind `range_forecast`, same grading rule |
| Sizing | quantity = rupee risk ÷ (chosen multiple × expected range × price); shows inputs, never recommends a trade |
| Data limits | end-of-day only; minute file ends 2026-11-13 and updates about monthly, so it cannot drive anything live |
| Not built | broker API, tick capture, order management, backtest of entries |

## 13. Risks (score = probability × impact, 1–5)
| ID | Risk | P×I | Mitigation | Owner | Trigger |
|---|---|---|---|---|---|
| R-01 | back-test flatters the model | 3×4=12 | forward grading, K-1 | owner | forward AUC < 0.60 at 30 dates |
| R-02 | ledgers lost with the Mac | 3×5=15 | weekly off-machine copy | owner | no backup 7 days |
| R-03 | Yahoo/NSE terms breached by public site | 3×4=12 | D-005 | owner | notice, or terms read |
| R-04 | half-done work auto-deployed | 1×3=3 | publish refuses a dirty tree or failing tests (T-004, done) | dev | dirty tree at 19:00 |
| R-05 | vendor changes or blocks access | 3×3=9 | caches, freshness panel | dev | 2 failed refreshes |
| R-06 | refresh or snapshot missed because the Mac sleeps. **Triggered:** 12-21 forecast never recorded; 12-23 10:30 and 11:30 snapshots missed | 4×4=16 | D-017, T-211, T-216 | owner | missed trading day |
| R-07 | one person knows the system | 3×3=9 | operations doc, tests | owner | — |
| R-09 | publishing per-stock levels or sizing could count as investment research or advice (SEBI) `[A]`, not legally checked | 2×5=10 | keep sizing local; keep it out of the public export; no buy/sell words | owner | before any public intraday page |
| R-10 | range band mistaken for a stop-loss guarantee; gaps jump past it | 4×3=12 | show coverage and gap caveat next to every band | dev | coverage < 75% |
| R-11 | no live intraday data: band is stale once the session moves | 5×2=10 | label as fixed at the previous close | dev | owner asks for live use |
| R-12 | splits, bonuses, demergers misadjusted: false volatility spikes | 4×4=16 | factor from the NSE action list, second-source sample, quarantine > 25% jumps | dev | KR6.3 < 99% |
| R-13 | survivorship or look-ahead in the universe inflates skill | 4×4=16 | D-007, membership test on dead names | dev | a delisted name missing from history |
| R-14 | circuit limits and thin trading distort range estimators, worst in small caps | 4×3=12 | flag limit days, liquidity floor, report by segment | dev | range coverage outside 80–97% |
| R-15 | ten times the names breaks refresh time or disk (volume 96% full) | 3×3=9 | one file a day, incremental features, 2 GB cap | dev | refresh > 45 min or < 5 GB free |
| R-16 | many new studies on the new data find luck | 3×4=12 | rule first, last 12 months untouched, Holm correction | dev | gain seen in study but not in holdout |
| R-17 | small-cap outputs are easier to misread as tips | 3×4=12 | no direction, liquidity warning, D-010 | owner | per-stock small-cap page published |
| R-18 | stock-level intraday output read as advice, or as research needing registration under SEBI rules | 3×5=15 | descriptive only, local, no buy/sell wording, no order routing; wording test T-198 and review T-201 | owner | any screen with a bare call |
| R-19 | source terms forbid storing or showing the feed; Yahoo's endpoint is unofficial and personal-use only | 4×4=16 | local only (D-014), one chunked request set a day, second source via a broker API | dev | Yahoo refuses the daily load, or terms forbid local storage |
| R-20 | thousands of pattern cells produce luck | 4×4=16 | FDR 5%, untouched 12-month holdout, rule first, publish nulls | dev | sample gain absent in holdout |
| R-21 | incomplete-bar or future-data leak in multi-timeframe features | 3×5=15 | completed bars only, truncation test T-178, replay T-193 | dev | any truncation mismatch |
| R-22 | intraday storage or refresh time breaks the 2 GB cap | 3×3=9 | rolling 1-minute window, monthly partitions | dev | > 1.2 GB |
| R-23 | traders over-trade on statistics, which is how most lose (71% of FY23 intraday cash traders lost) | 4×4=16 | cost always visible, n and interval on every number, journal flags over-trading | owner | T-198 fails |
| R-24 | 500-name recompute too slow | 3×3=9 | vectorised per bar, incremental state | dev | snapshot p95 > 20 s |
| R-25 | splits, bonuses and circuit freezes create false bars | 3×3=9 | daily factors applied to intraday, frozen-bar flag | dev | quality report flags |
| R-26 | publish builds from a folder edited after the clean check (files changed during the 12-23 20:16 run) | 3×4=12 | D-016, T-212 | dev | tree dirty at deploy |
| R-27 | forecast written after its outcome window opened is counted as forward proof | 3×4=12 | D-015, T-213 | dev | entry timestamp after next 09:15 |
| R-28 | KR1.3 missed high: 5-day ranges held 95% against 85–93% | 4×2=8 | model stays frozen (D-009); report the miss; candidate fix only after the verdict | owner | verdict 2027-03-31 |
| R-29 | two sessions edit one checkout: half-done files get tested, run or committed | 3×3=9 | one writer per file set; commit by path | owner | tree changes under a running job |
| R-08 | public repo had no licence file (closed, T-013) | 3×2=6 | choose one | owner | outside use |

## 14. Assumptions and open questions
| ID | Assumption | Falsify by |
|---|---|---|
| A-01 | the snapshot has outside visitors | Vercel analytics, or ask owner |
| A-02 | refresh < 15 min | **false** (2026-12-23): p50 16, p95 138 min |
| A-03 | free tiers suffice | billing page |
| A-04 | planning inputs not supplied: one owner-developer, ~5 h/week, ₹0 budget, deadline = OKR dates | owner corrects |
| A-05 | 5 data dates a week are achievable | KR1.1 trend |
Decided: backup to iCloud Drive; licence all rights reserved. Open: A-06, A-07.

| A-06 | daily-data volatility skill carries to the one-day range | `[F]` in back-test (T-020); forward check KR4.2 |
| A-07 | planning defaults for intraday: Nifty 50 cash equities, decisions before the open, no broker integration, ₹0 data budget, personal use only | owner corrects |
| A-08 | bhavcopy PREV_CLOSE is restated on split and bonus ex-dates | **false** (2026-12-15, six actions): factors come from NSE's corporate-action and symbol-change lists |
| A-09 | NSE Indices constituent CSVs for Nifty 500 and its parts can be downloaded | T-130 |
| A-10 | full bhavcopy exists in one format from 2020; older days need the old archive | held: 2020 on stored; 2019 returns no file |
| A-11 | the owner's 2 GB data limit still applies: prices for all names from 2019 fit in ≤1 GB | T-128 size report |
| A-12 | the chosen source returns ≥2 years of 5-minute bars for 500 names | **false for Yahoo** (60 sessions, T-159); test a broker API |
| A-13 | the owner can open an API-enabled broker account for depth (optional) | T-160 |
| A-14 | intraday charge rates are copied from current official schedules with their date | T-168 cites source and date |
| A-15 | agent sessions deliver ~22 h a week; owner time ≤12 h in 13 weeks | weekly hours in the tracker |
| A-16 | five-minute snapshots are fast enough for planning (not scalping) | feedback after T-203 |
| A-17 | the derivatives expiry weekday is read from the exchange calendar, not assumed | T-161 |

## Pre-mortem (dead by 2027-05)
Laptop asleep at 19:00 so the record has holes → R-06. Disk lost → R-02. Takedown notice → R-03. Numbers read as buy signals → guardrail in goals. Forward AUC near 0.5 → K-1.
**Cheapest test of the riskiest assumption (R-01):** change nothing; record daily for 60 days.

## Glossary
AUC: chance a busy period is ranked above a calm one. Ledger: append-only hash-chained forecasts. Coverage: share of outcomes inside the predicted range.

## 15. Nifty 500 design
```mermaid
flowchart LR
  B[NSE bhavcopy, 1 file/day] --> S[(price store, partitioned by year)]
  C[corporate actions + symbol changes] --> A[adjustment factors] --> S
  I[index lists, saved dated] --> T[segment tags]
  S --> U[liquidity universe per date] --> F[features] --> M[pooled models] --> L[(ledger 500)]
  S --> D[daily-move measures] --> W[web: screener, breadth, stock page]
  T --> W
```
Scale rules: vectorised per-date jobs, incremental features (last 260 sessions), one Parquet file per year, lists paged in the UI, no per-ticker network calls.

### Quant methods (candidate = must pass T-136's rule before it changes a number)
| Method | Definition | Use here | Kind |
|---|---|---|---|
| Parkinson (1980) | σ² = ln(H/L)² / (4 ln 2) | volatility input | candidate |
| Rogers–Satchell (1991), Yang–Zhang (2000) | drift-robust range; overnight + intraday + RS | handles gaps and trends | candidate |
| HAR (Corsi 2009) with semivariance | daily, weekly, monthly; down and up moves apart | falls predict more volatility | candidate |
| Factor volatility | market and sector volatility, average pairwise correlation | shared risk across 500 names | candidate |
| Pooled cross-section | one model, 10× rows, segment and liquidity as inputs | more data for the same structure | candidate |
| Microstructure | trades count, close − VWAP, delivery %, Amihud \|r\|/value | liquidity-driven volatility | candidate (delivery alone was rejected on 50 names) |
| QLIKE (Patton 2011) | σ²/h − ln(σ²/h) − 1 | second score beside AUC | measurement |
| Adaptive conformal (Gibbs–Candès 2021) | widen or narrow ranges from recent misses | coverage near 90% | candidate |
| Return split | move = β·market + sector + own | explains each day | description |
| Surprise | return ÷ forecast daily σ; volume and trades ÷ 20-day median | "how unusual was today" | description |
| Breadth and dispersion | advancers, % above 50/200-day, new highs and lows, cross-section σ | market state per segment | description |

## 16. Intraday design (added 2026-12-18; full text in [docs/INTRADAY_PLAN.md](docs/INTRADAY_PLAN.md))
| Part | Design |
|---|---|
| Source | one adapter behind an interface: Yahoo fetch after each close (`scripts/fetch_intraday_yahoo.py`), broker API for depth, live poll later; read-only; any credential in the environment (D-011) |
| Store | monthly Parquet: 1-minute 90 days, 5-minute 3 years; session calendar 09:15–15:30 IST, 375 one-minute bars (125 three-, 75 five-, 25 fifteen-minute) |
| Aggregation | completed bars only; split and bonus factors from the daily store |
| Features | volume clock, range clock, VWAP and bands, 20 patterns, trend state, opening range, breadth, in-play rank |
| Evidence | `eval/intraday_stats.py`: date-purged walk-forward, Wilson, block bootstrap, permutation baseline, BH-FDR; rule in `docs/INTRADAY_RULE.md` committed first |
| Serving | snapshot job each 5-minute bar → `/api/i500/*` (read-only, local) → panels, scanner, replay; journal import stays local |
| Ledger | hash-chained intraday ledger for volume and range projections, graded at the close |
| NFRs | bar-to-snapshot p95 ≤10 s · snapshot p95 ≤20 s · scanner p95 ≤1 s · ≥99.5% bars per symbol-day · storage ≤1.2 GB · 100% features pass truncation test · contrast ≥4.5:1 |
| Security | no credential in files or logs; no intraday file in `dist/`; no order routing; wording checklist |
| Not built | derivatives, execution, tick order book, public intraday pages |

### 16a. Intraday security, privacy and wording review (T-201, 2026-12-20)
Reviewer: the engineering session that built it. `[F]` = checked by a test or a command that ran; `[R]` = a risk that stays with the owner.
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | No credential in code, files or logs | `[F]` pass: no key, token or password appears in any intraday module; the only live source is public Yahoo bars | grep of `intraday_*.py`, `run_live_states.py`, `fetch_intraday_yahoo.py`, `intraday.js` (hits are comments saying "no credential") |
| 2 | Credential custody for a broker feed | `[R]` open: nothing is built; who holds the key is D-011 / T-160, the owner's decision | `intraday_feed.py` docstring |
| 3 | Local-only guard (D-014) | `[F]` pass: a request under a foreign host name is refused | `test_a_foreign_host_is_refused` |
| 4 | No intraday file or data in the public copy | `[F]` pass: `intraday.js` is a lazy import, left out of the export, and removed from both service-worker caches; the export fetches no intraday API; a real export was searched | `test_the_public_copy_has_no_intraday_page_file_or_cache_entry_or_import`; `grep -rl intraday.js dist/` finds only the lazy-import string in `app.js` and nothing else |
| 5 | Read-only API, no order routing (R-18) | `[F]` pass: 11 routes, all GET; a POST to each is refused; no order or broker-order code exists in the repo | `test_every_intraday_route_is_read_only` |
| 6 | Input validation | `[F]` pass: bad segment, page, sort, condition, day, bar end, stock name and saved-scan name get a short 4xx; a path-walking name is refused; a missing state file is a 503, not a crash | `test_bad_input_gets_a_4xx_with_a_short_message`, `test_a_saved_scan_name_cannot_walk_out_of_its_folder`, `test_missing_state_file_is_a_503_not_a_crash` |
| 7 | Server text cannot run as script | `[F]` pass: the page writes server text with `textContent` (the shared `h` helper); the app's content-security policy allows only its own scripts | `ui.js h`; response headers in `web.py` |
| 8 | Wording: no buy, sell, target or tip words on any intraday screen or API note | `[F]` pass: every string in `intraday.js` and the API notes is scanned; a planted word is caught | `tests/test_intraday_wording.py` |
| 9 | Every number on the stock panel carries its n or its basis; patterns are named with the study's own verdict | `[F]` pass: pattern counts and best class come from `reports/pattern_evidence.json` at request time | `test_stock_carries_the_pattern_study_verdict_from_its_report` |
| 10 | SEBI rules on research analysts and on retail algo trading | `[R]` open: the output is descriptive, local and gives no personal recommendation, which is the design intent, but whether any use needs registration is a legal question this review cannot settle. Do not publish or share stock-level intraday output before the owner has taken advice | R-18, `docs/INTRADAY_PLAN.md` |
| 11 | Source terms (R-19) | `[R]` open: Yahoo's endpoint is unofficial and personal-use only; the research-set licence is MIT. A-14 (cost-rate source) still cites a broker copy, not the circulars | `docs/INTRADAY_SOURCES.md` |
| 12 | Privacy of the owner's activity | `[F]` pass: no intraday route records what the owner looks at; saved scans hold conditions only | code read of `intraday_api.py` |
Verdict: no blocker for local use. Three `[R]` items stay with the owner (2, 10, 11).
