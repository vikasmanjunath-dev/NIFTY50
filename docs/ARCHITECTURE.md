# Architecture

```
sources ──> data/ (ingest, point-in-time stamps) ──> features/ ──> models/ ──> ops/ ──> web app + /v3 API
   NSE filings ──> documents/ (retrieval, guarded answers, classifier) ───────────┘
                 validation/ (purged walk-forward)  eval/ (metrics, costs)  monitoring/ (drift)
```

## Contracts
- Every record has `event_time` and `available_time`; nothing is used before it was knowable (`data/store.py`).
- Ingestion never stores the unfinished bar of an open session.
- Live forecasts need data for at least 95% of that date's index members.

## Volatility pipeline (live)
1. `features/volatility*.py`: range-based HAR terms, extra features (20-day), announced board meetings (5-day).
2. `models/volatility.py`: blend of a linear model and shallow gradient boosting; `models/ranges.py`: price-move ranges.
3. `ops/vol_forecast.py`: trains on realised outcomes only (2008 onwards), forecasts, appends to a hash-chained ledger, scores it later.

## Direction pipeline (kept, no edge)
Ensemble served by `/v3/analyse`, which mostly abstains.

## Web app
`web/` is plain HTML, CSS and JavaScript with no build step; `ops/web.py` serves read-only JSON plus a protected refresh.
Server text is inserted with `textContent` only; foreign `Host` names are rejected.

## Intraday track (local only, D-014)
```
Yahoo 5m bars --> data/raw/intraday_bars (completed bars only, adjusted for actions on read)
        |                                   research set: data/raw/intraday_research (58 names, 2022 to 2026, 5m and 15m)
        v
features/intraday_state.prepare (once a session: usual volume share, ADV, previous close, history)
        v
ops/intraday_feed.Publisher.step (poll 3 s after each 5-minute bar; atomic write; a failed poll keeps the last file)
        v
data/processed/i500_states.parquet --> ops/intraday_api (11 read-only GET /api/i500/*) --> web/intraday.js, stock-page block, brief
        |-> ops/intraday_replay (bar-by-bar replay of a stored session; compares every cell with the live path)
        '-> ops/intraday_ledger (hash-chained forward projections, graded at the close)
```
Rules the code keeps: completed bars only (look-ahead truncation tests in `eval/lookahead.py`); every number carries its n or basis; no buy or sell wording (`ops/wording.py`, scanned in tests); the public export leaves out `intraday.js`, its cache entry and every `/api/i500` call. Time and memory budget: [OPERATIONS.md](OPERATIONS.md). Review: [blueprint.md §16a](../blueprint.md).

## Files not in git
`data/raw/` (downloads), `data/processed/` (models, features, ledgers).
