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

## Nifty 500 and Quant Lens (local only)
- Nifty 500: NSE daily files -> `data/adjust.py` -> `scripts/build_bars500.py`, `build_m500.py` -> `ops/market500.py` (`/api/m500/*`, `web/market500.js`); forecasts go to `vol_ledger500.jsonl`.
- Quant Lens (`serve.py --quant`): `features/quant/` -> `scripts/build_quant.py` -> `ops/quant_api.py` (`/api/quant/*`, `web/quant.js`); what it showed is recorded through `ops/quant_ledger.py`.

## Intraday desk

`nifty_analyser/desk/` holds 49 cards. Each is a function registered with `@card` (`desk/core.py`) that reads stored files only and returns tiles, tables and notes. `ops/desk_api.py` serves the list and one card; `web/desk.js` draws any card from that shape. `desk.js` is left out of the public copy (`scripts/export_static.py`).

## Forward records
Append-only, hash-chained JSON-lines ledgers in `data/processed/` (forecasts, ranges, intraday, quant, mix, paper, decisions). `scripts/backup_ledgers.py` copies them; `scripts/forward_report.py` grades them.
