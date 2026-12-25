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
| explain | `qwen3:8b` local | citations, numbers, overlap, abstain | local, no fee | `scripts/study/run_explain_eval.py` |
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
| D-011 | intraday source: Yahoo through yfinance now (measured 2026-12-18: 497 of 497 names, 5m and 15m for 60 sessions, 1m for 7), plus a free broker API for depth when the owner supplies a token (Fyers Standard first). Scores (coverage .30, depth .15, terms .20, owner effort .15, cost .20): free broker API 4.15 · Yahoo 3.95 · paid licence 3.75 · public minute dataset (59 names) 3.05 | personal and local use only (the terms read on 2026-12-25 grant no such permission, docs/SECURITY.md); the free-broker-API part is not taken up (D-031); a daily fetch builds the archive; volume compared only with Yahoo volume (it sums to 95.3% of NSE daily volume); order routing stays out | Yahoo blocks or breaks, or use goes beyond personal analysis → paid licence |
| D-012 | bars: 1-minute kept 90 days, 5-minute 3 years, 15-minute and daily derived; 3-minute from 1-minute. Scores (storage .4, research power .4, effort .2): this 4.2 · 1-minute for 3 years 2.9 · 5-minute only 3.3 | ≤1.2 GB; 3-minute studies on 500 names reach 90 days back, on the 59 names to 2022 | owner raises the 2 GB cap |
| D-013 | outputs are conditional statistics with evidence classes E0–E3; direction only at E3. Scores (honesty .4, risk .4, value .2): this 4.4 · pattern signals with hit rates 2.0 · no patterns at all 3.2 | nulls are published; the product value is evidence, costs and the journal | an E3 result appears and the owner reviews wording |
| D-014 | intraday data and statistics are local only, extending D-010 | export test must find no intraday file in `dist/` | licence reviewed and owner asks to publish |
| D-015 | evidence = ledger entries written before the next session's 09:15 IST; later ones are reported separately, never dropped from the ledger. Scores (honesty .5, sample .3, effort .2): this 4.5 · same evening only 3.9 · all entries 3.5 | 11-25, 11-26, 12-22 leave KR1.x (17 of 20 dates stay). Chosen after seeing AUC 0.690, so both figures are always shown. Adopted by the owner 2026-12-23 | before the first KR1.x verdict (2027-01-31); frozen after it |
| D-016 | publish guard: check clean tree and same HEAD again after export, before deploy. Scores (safety .5, effort .3, breakage .2): this 4.0 · export from a HEAD worktree 3.7 · start-only check (now) 3.0 | an edit during a run stops the deploy; a change made and reverted during export still passes | it happens again → worktree export |
| D-017 | jobs hold the Mac awake while running (reuse `ops/preopen.keep_awake`). Scores (coverage .5, effort .2, risk .3): this 4.0 · this plus `pmset repeat` wake 4.0 (owner, sudo) · cloud host 3.3 (data leaves, D-014) | does not wake a sleeping Mac or survive a closed lid | still <95% on 2027-01-15 → owner sets the wake |
| D-018 | Quant Lens shows separate evidence-tagged measures, no composite. Scores (honesty .4, user value .35, effort .25): tagged panel 4.40 · raw export only 3.95 · 0–100 score 2.95 · factor ranking signals 1.95 | user does the judging; no rating to defend or validate | a measure set passes a pre-written forward test as a ranking |
| D-019 | risk methods are picked by walk-forward test under a rule written first, not by preference. Scores (honesty .4, risk .4, effort .2): test-selected 4.6 · standard textbook (normal VaR, sample covariance) 2.8 · vendor model 2.0 | about 28 h of study; a method may be rejected and nothing new shown | data frequency or universe changes |
| D-020 | measures precomputed each evening to Parquet, mix maths done on request. Scores (speed .4, simplicity .3, audit .3): precompute 4.5 · compute per page 3.0 · database 2.6 | values are reproducible per date; one more refresh step | a user needs intraday recompute |
| D-021 | Nifty 50 first; 500 names only after M25. Scores (evidence .5, effort .3, value .2): 50 first 4.3 · both at once 2.8 · 500 only 2.2 | long history (2008) behind loss figures | M25 done and refresh p95 ≤45 min |
| D-022 | north star is kept-promise rate. Scores (honesty .4, user value .35, measurability .25): kept-promise 4.40 · forward AUC 3.95 · weekly use 2.70 | every shown claim needs a ledger | fewer than 3 claim types by 06-30 |
| D-023 | 2027 order: record, trust, product, breadth. Scores (risk .4, value .35, effort .25): trust first 4.3 · features first 2.8 · models first 2.5 | screens arrive in Q2 | timely rate ≥95% for two months |
| D-024 | idea space lives in `docs/BRAINSTORM.md` with verdicts. Scores (findability .5, upkeep .5): own file 4.5 · inside blueprint 3.0 · discard 2.0 | one more file, reviewed quarterly | unused for two quarters |
| D-025 | stay local and installable; no hosted service in 2027. Scores (risk .5, effort .3, reach .2): local 4.2 · hosted with login 1.9 · static only 3.0 | second users install it | legal note and demand |
| D-026 | second price check is the NSE daily file. Scores (independence .4, cost .3, effort .3): NSE file 4.4 · paid feed 3.0 · none 2.0 | nightly comparison | NSE withdraws the file |
| D-027 | champion stays frozen; challengers record in shadow; one review a year. Scores (evidence .5, effort .2, risk .3): shadow 4.5 · quarterly retrain-and-swap 2.6 · never change 3.0 | forward record stays clean | champion breaks K-1 or K-14 |
| D-028 | a gate is judged against the spread a correct method would show, with both error chances stated. Scores (honest .5, simple .2, usable .3): acceptance band 4.3 · fixed range 2.4 · no gate 2.1 | wide bands let weak claims pass; the band is shown | enough dates that a fixed range errs under 10% |
| D-029 | fix the evening run by order, mains power and morning catch-up first. Root cause 2026-12-24: asleep on battery, the job advanced only in brief background wakes (1,051 min; price step capped at 30 took 440). Scores (reliability .5, cost .25, effort .25): order + mains + catch-up (`com.stm.catch-up.plist`) 4.3 · `pmset disablesleep` 3.2 · always-on machine 3.0 · cloud 2.0 | lid and charger matter; no sudo change | under 95% timely over 20 sessions → always-on machine (K-15) |
| D-030 | data source gate for 2028 (T-312, KR13.2), decided on the terms read 2026-12-25 and the five `reports/spike_*.md`. **Drop:** half-yearly balance sheet (0 of 10 companies parsed), share count (no permitted point-in-time source), shareholding and pledge (announcements hold 13 pledge titles in six years), insider trades (1 trade title in six years, Nifty 50), ASM/GSM lists (none fetched). **Build, narrow:** AMFI half-year average market cap and size label, local only, never on the public copy (498 of 500 names found for Jan–Jun 2026). Scores (permission .5, value .3, effort .2), judged not measured: drop all but AMFI 4.2 · buy a licensed feed 3.0 (no quote obtained) · scrape the exchanges 1.0 | no new 2028 filing-based features. NSE and Yahoo terms also bar the automated collection the app already does (R-03, R-19, D-005): the owner's call, not settled here | written permission or a licensed feed; AMFI terms change |
| D-031 | broker feed: none; the free, no-credential Yahoo default stays (updates D-011; approved by the owner in chat 2026-12-25). Scores (owner effort .35, secret custody .35, depth .30): no broker feed 4.2 · free broker API, owner's token 3.1 · paid feed 2.4 | no credential held or read; depth grows only from the daily fetch (Yahoo gave 60 sessions of 5m and 15m, 7 of 1m, on 2026-12-18); no second intraday source, so a Yahoo outage is the live risk; no broker's terms have been read | Yahoo blocks or breaks, long-history studies need more than the archive holds, or the owner supplies a token after reading that broker's terms |
| D-032 | intraday pages (K-12 keep-or-cut review): keep all, review again. Evidence: `data/processed/usage.json` on 2026-12-25 holds one day, `{"2026-12-25": 37}`: it counts app opens per day, not pages, and may include opens made while testing, so it cannot say whether any intraday page is used. Scores (evidence .5, cost of a wrong cut .3, upkeep .2): keep and re-review 4.3 · cut now 1.8 · add a per-page count first 3.2 (T-281 records no content, by design) | upkeep continues; no claim that the pages are used | 2027-03-31, with at least 8 weeks of counts; separating pages needs a per-page count, which the owner must agree to |
| D-033 | public copy 2028: **remove** (recommended on the evidence; not yet confirmed by the owner). Terms read by an agent 2026-12-25, not by the owner ([docs/SECURITY.md](docs/SECURITY.md)): Yahoo says "You must not redistribute information displayed on or provided by Yahoo Finance"; NSE says content shall not be published or distributed "without prior written permission of NSE"; the snapshot carries daily prices and filing text. Scores (terms risk .5, value to owner .3, effort .2): remove 4.5 · shrink to own forecasts and record, no source data 3.0 (derived works may still be covered) · keep as now 1.6 | the public link goes away; published copies cannot be recalled. This does not wait for 2028: K-3 gives 7 days from 2026-12-25. No opinion from a qualified adviser yet (T-327) | written permission from both sources, or an adviser's written view that a shrunk copy is allowed |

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
| R-03 | Yahoo/NSE terms breached by public site. **Triggered 2026-12-25:** the terms, read by an agent (not the owner), forbid redistribution and automated collection ([docs/SECURITY.md](docs/SECURITY.md)) | 4×4=16 | D-005 reversal and K-3: take the snapshot down by 2027-01-01 unless written permission; D-033 | owner | notice, or terms read |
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
| R-30 | a loss figure or percentile is read as a limit or a recommendation | 4×4=16 | class and caveat beside each number, wording test, no colour meaning good or bad | dev | T-238 wrong reading |
| R-31 | P/E or history distorted: split between quarters, dividend-adjusted past prices, late or restated filings | 4×3=12 | split-adjust EPS, price-only series for history, hide quarters over 140 days old (trailing EPS was clean for 50 of 50 on 2026-12-25; on 2026-12-26, 45 of 46 P/E were within 5% of DalalOS, which reads the same filings, so this is not an independent check; KOTAKBANK differed, 23.6 against 26.3) | dev | spot check <95% within 5% |
| R-32 | loss model calm-period fit understates crash losses | 3×5=15 | show worst observed windows beside VaR/ES; 2008 and 2020 in development data | dev | exceedance >7% over 60 sessions |
| R-33 | Quant Lens work displaces or disturbs the forward test | 3×4=12 | separate files and ledger, K-2 gate, step runs after the forecast | owner | a missed forecast day |
| R-34 | disk 98% full (8.8 GB free, 2026-12-25) stops writes | 4×4=16 | free space before M22; quant outputs ≤200 MB | owner | <5 GB free |
| R-35 | owner time runs out; actions queue | 4×4=16 | at most 3 open owner actions, each ≤30 min | owner | one waits over 14 days |
| R-36 | scope spreads and nothing is finished | 4×4=16 | 1% spare: add only by cutting; cut order in PLAN | owner | a new idea enters mid-quarter |
| R-37 | a year of studies yields a lucky result | 3×4=12 | experiment register, one holdout, forward record | dev | gain absent forward |
| R-38 | agent sessions are not scheduled, so weeks pass idle | 4×3=12 | next-5 list; re-baseline after two empty weeks | owner | no changelog line for 14 days |
| R-39 | Yahoo stops serving or blocks | 3×5=15 | NSE daily-file path, cached history, K-13 | dev | 2 failed days |
| R-40 | a second user arrives before the legal note | 2×5=10 | KR14.3 gate | owner | any sharing request |
| R-41 | tuning toward the scoreboard | 3×4=12 | rules frozen per period, late records shown apart | dev | a tolerance edited after results |
| R-42 | a page breaks without a test noticing | 3×3=9 | browser smoke test | dev | manual find of a blank page |
| R-43 | new data sources cost more than planned | 4×2=8 | time-boxed spikes, ADR gate | dev | a spike passes 8 h |
| R-44 | OS, Python or library update breaks the job | 3×4=12 | lock file, health command | dev | failed run after an update |
| R-45 | a verdict is decided by chance: a sound method fails or a weak one passes | 4×4=16 | operating characteristics before each rule, shadow mixes, intervals shown | owner | any rule whose false alarm exceeds 30% |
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
| A-18 | users are the owner and people running the app on their own computer; no hosted multi-user service | owner says otherwise → licence, SEBI and login work first |
| A-19 | Quant Lens stays off the public copy until the owner asks (extends D-014) | owner asks to publish |
| A-20 | **false** (2026-12-25): `run_portfolio_backtest.py` and `replay_recent.py` already used 2025–26 for mix and range checks. Loss confirm and holdout are not used by a loss study; mix results on history are contaminated, so only the forward ledger counts | T-220 records each prior use |
| A-21 | NSE daily files and announcement endpoints stay reachable through 2027 | nightly check count |
| A-22 | half-yearly XBRL carries a usable balance sheet | T-308 |
| A-23 | the owner will import holdings rather than type them | diary and use count |
| A-24 | 2027 trading days come from the exchange calendar; no holiday is assumed here | first closed day in the run log |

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

## 17. Quant Lens design (added 2026-12-25)
Goals O9 · order [PLAN.md](PLAN.md) · tasks T-220…T-238.

### 17.1 What the brainstorm kept
| Lens | Insight | Effect |
|---|---|---|
| User | evening question is "what can hurt my holdings", not "which stock"; a figure without context is unreadable | the mix is a first-class view; every value carries its own-history percentile |
| Alternatives | screeners list hundreds of ratios with no reliability | the difference is n, interval, class and back-test per number |
| Core loop | open mix → see top risk source → check that stock → see what is coming | mix panel links to stock panel and events |
| States | short history, stale source, corporate action, late results | each shows a reason in place of a number |
| Data | adjusted prices (50) vs price-only (500); no share count or balance sheet | label return basis; drop ROE, P/B, debt, market cap |
| Evidence | direction, ranking and patterns failed here; size of move did not | build risk and context only |
| Pre-mortem | dead because: too many numbers; one wrong number destroys trust; read as advice; record breaks while building | 6 panels, ≤6 numbers open by default; KR9.4; R-30; R-33 |
| Upside | loss forecast with its own forward record is rarer than any indicator list | ledger from T-231 |
| Cheapest test | loss coverage on stored out-of-sample forecasts, before any screen | T-226 first |

### 17.2 Classes (shown on screen)
| Class | Meaning | Must show |
|---|---|---|
| FACT | exact arithmetic on stored data | as-of, window |
| ESTIMATE | a fitted quantity | n, interval, how well it held in the next window |
| FORECAST | a statement about the future | back-test result, forward record, where it failed |

### 17.3 Measure catalogue
`pct` = percentile against the stock's own 5 years; `peer` = against the 50, or its sector when the sector has ≥5 names (Financials, Consumer, Auto, Materials, IT).

| Panel | Measure | Definition | Class | Min n |
|---|---|---|---|---|
| Move size | chance of busier-than-usual 5/20 days; 90% range; next-day band | existing model, unchanged | FORECAST | as now |
| | realised volatility 20/66d, pct | annualised daily returns | FACT | 250 |
| Loss risk | 1d and 5d VaR95 and ES95, % and ₹ | best candidate of 17.4 | FORECAST | 500 |
| | current and worst 1y drawdown, recovery days | from running peak | FACT | 250 |
| | worst 5 days and worst 20-day window on record | dated | FACT | 250 |
| What moves it | beta, up and down beta | 252d vs Nifty, shrunk | ESTIMATE | 200 (60 per side) |
| | share of variance: market, sector, own | regression, sector index of the other members | ESTIMATE | 200 |
| Trend and position | return 1, 3, 6, 12 months, also minus Nifty and sector; distance from 52-week high/low, 50 and 200-day averages | price arithmetic, `peer` | FACT | window |
| Activity | median ₹ traded, relative volume, delivery vs usual, pct | 20d vs 250d | FACT | 250 |
| | days to exit the user's amount at 10% of median value traded | amount ÷ (0.1 × median) | ESTIMATE | 60 |
| Events | next announced meeting; size of past results-day moves vs ordinary | existing | FACT | 4 events |
| Company | revenue, profit, margin, year-on-year growth; trailing P/E and its own range; trailing dividend yield | 4 filed quarters, NSE actions | FACT (P/E: ESTIMATE) | 4 quarters |
| Mix | volatility, VaR95, ES95 | 17.4 | FORECAST | 250 common days |
| | risk share per holding; effective number of bets 1/Σshare²; sector weights; most linked pairs | from covariance | ESTIMATE | 250 |
| | what if Nifty falls 3% or 5% | Σ weight × beta × shock, 80% residual band | ESTIMATE | 200 |
| | today's mix through 2008, March 2020, 2024-06-04 | replay; names without data listed | FACT | n/a |

Each value: `what it says` (one sentence) and `what it does not say` (one sentence).

### 17.4 Models, candidates and adoption (rule file `docs/QUANT_RULE.md`, T-220)
Data: development 2008/2021 to 2024; confirm 2025-01-01 to 2025-12-15; holdout from 2025-12-16, opened once. A-20 is false for mix results, so history can reject a mix method but not prove it. Walk-forward, date-purged; intervals by date-block bootstrap.

| Model | Baseline | Candidates | Scores | Adopt when (confirm) |
|---|---|---|---|---|
| Loss (VaR, ES) | 250d historical simulation | EWMA normal · Student-t · filtered historical simulation on forecast volatility (`vol_oos_h5`, EWMA for 1 day) · same with residuals pooled over stocks | pinball and joint VaR/ES score, breaches by year, stock and date, Kupiec, Christoffersen | KR9.2 met; replaces the baseline only if its score gain interval is above 0 |
| Co-movement | forecast vol × 250d correlation (live today) | EWMA correlation · market + sector factor · each with a level multiplier fitted on the past only · Ledoit–Wolf as control | QLIKE and std(r/σ) on 1,000 fixed random mixes of 5–15 names | std in 0.9–1.1 and QLIKE not worse than baseline |
| Beta | 252d least squares | Vasicek shrinkage · EWMA | squared error against next 63 days' beta | gain interval >0 |

No winner → keep the baseline, label it, publish the null. History already searched for volatility, so the forward ledger is the clean test.

### 17.5 Architecture and data
```mermaid
flowchart LR
  U((User)) --> W[web/quant.js] --> A[ops/quant_api.py, 127.0.0.1]
  R[(data/raw)] --> B[scripts/build_quant.py]
  V[(vol forecasts, vol_oos)] --> B
  B --> Q[(quant_latest.parquet, quant_cov.parquet)] --> A
  B --> L[(quant_ledger.jsonl)]
  A --> M[mix maths on request]
```
| Component | Owns |
|---|---|
| `features/quant/registry.py` | one spec per measure: id, panel, class, unit, window, min n, two sentences |
| `features/quant/{facts,market,company,risk}.py` | pure functions of bars up to a date |
| `eval/var_backtest.py` | coverage and loss tests |
| `scripts/build_quant.py` | evening step after the forecast; atomic write |
| `ops/quant_api.py`, `web/quant.js` | read-only serving and panels |

Table `quant_latest`: `instrument_id, metric_id, value, lo, hi, pct_own, pct_peer, n, as_of, class, reason` (value empty ⇔ reason set). Ledger payload: `date, model, rows[instrument_id, var95_1d, es95_1d]`, append-only, once per date, same chain and late rule as D-015. Keep: latest table plus one dated copy per month; ≤200 MB.

| Interface | Returns | Errors |
|---|---|---|
| `GET /api/quant/stock/{iid}` | panels of values | 404 unknown id, 503 no build |
| `POST /api/quant/portfolio` `{holdings:[{id,amount}]}` | mix panel; a body, so amounts stay out of access logs (today's GET `/api/portfolio` puts them in the URL) | 422 bad input |
| `GET /api/quant/screen?metric=&sort=&page=` and `.csv` | one row per stock | 422 unknown metric |

`/api/quant` is private to the app; new fields are additive; same date and inputs give the same output.

```mermaid
sequenceDiagram
  participant J as Refresh
  participant B as build_quant
  participant F as Files
  participant A as App
  J->>B: after forecast
  B->>F: atomic write, append ledger once
  A->>F: read
  Note over B,F: failure 1: crash mid-build, previous file stays, page shows its as-of date
  Note over B,A: failure 2: stale or missing source, value empty, reason shown, other panels unaffected
```

### 17.6 Quality, security, operations
| Area | Target |
|---|---|
| Speed | build ≤180 s for 50 stocks; API p95 <200 ms warm, mix of 50 names <500 ms |
| Availability | a quant failure never fails the forecast step |
| Recovery | ledger in the existing iCloud copy (RPO ≤7 days); all else rebuildable ≤1 h |
| Cost | ₹0 |
| Access | WCAG 2.1 AA; every chart has a text value; no meaning by colour alone |
| Security | existing host check and CSP; `textContent` only; CSV formula guard; no new login or secret; holdings never stored server side |
| Observability | build step in the run log with seconds; count of empty values by reason on System |
| Tests | unit on synthetic series with known answers · truncation test on every measure · independent recompute (T-236) · wording scan · export excludes `quant*` · fuzzed API, no 5xx |
| Not used | language models: every number and sentence is deterministic |

Glossary: **VaR95** loss exceeded on 1 day in 20 · **ES95** average loss on those days · **beta** typical move per 1% Nifty move · **effective bets** how many independent positions the mix behaves like.

## 18. 2027 architecture additions
```mermaid
flowchart LR
  subgraph ext[untrusted]
    Y[Yahoo]; N[NSE]; H[holdings or trade CSV]
  end
  Y & N --> C[data contracts] --> S[(parquet store)]
  C -->|reject| Qn[(quarantine)]
  N --> X[price cross-check] --> C
  S --> F[forecast step, first] --> L[(ledgers: vol, range, loss, mix, challenger)]
  S --> Q[quant build] --> P[(quant tables)]
  H --> M[mix engine, on device] --> L
  P --> M --> UI[local web]
  L --> E[eval/promises] --> UI
  S --> V[calendar] --> UI
  U((user)) --> J[(journal, append only)] --> E
```
| Component | Task range | Contract |
|---|---|---|
| `data/contracts.py`, `check_nse_daily.py` | M27 | a failing source never overwrites a good file |
| `eval/promises.py` | M28 | `{claim, n_dates, observed, low, high, state: kept, broken, not_yet}` |
| `ops/holdings.py` | M30 | CSV to `[{instrument_id, quantity, cost?}]`; unknown lines returned, never guessed |
| mix routes | M30 | POST only; response carries method id, data date, class and tolerance |
| `features/calendar.py` | M31 | `{instrument_id, kind, date, known_at}`; shown only if `known_at` ≤ now |
| journal | M32 | hash-chained like ledgers; user may add, not edit |

```mermaid
sequenceDiagram
  participant U as User
  participant A as App
  participant M as Mix engine
  participant L as Ledger
  U->>A: choose holdings file
  A->>M: POST rows
  M-->>A: figures and unreadable lines
  M->>L: record mix forecast, once per date
  Note over A,M: failure 1: unknown symbol, listed and left out, total says so
  Note over M,L: failure 2: ledger write fails, figures shown marked unrecorded, health flags it
```
| NFR 2027 | Target |
|---|---|
| forecast written after data ready | ≤20 min even if side steps hang |
| mix of 50 holdings | p95 <1 s |
| storage growth | ≤2 GB in the year; refuse to run under 5 GB free |
| RPO / RTO | 1 day / 2 h on a second machine |
| privacy | holdings, trades, journal: local files, excluded from export and backup unless the owner opts in |

STRIDE additions: tampering with a holdings file → strict parser, size cap, formula-safe export · information disclosure through logs → POST bodies, no query strings · repudiation of journal entries → hash chain.
