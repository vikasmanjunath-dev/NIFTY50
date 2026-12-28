# Operations

## Install
`pip install -r requirements.txt` (research studies also need `requirements-optional.txt`).

## Start the app
Double-click `Nifty Analyser.command`, or `python3 scripts/serve.py` and open http://127.0.0.1:8310/.
Add `--evidence --explain` for the Ask page (needs Ollama).

Shortcuts: `/` focuses the search box; Cmd-K or Ctrl-K jumps to a stock; a focused chart steps with the arrow keys; `?` lists the shortcuts and Esc closes the list.

## Unattended job
Installed as `com.stm.daily-refresh` (weekdays 19:00, log `~/Library/Logs/stm-daily-refresh.log`). Check: `launchctl print gui/$(id -u)/com.stm.daily-refresh`. Remove: `launchctl bootout gui/$(id -u)/com.stm.daily-refresh`, then delete `~/Library/LaunchAgents/com.stm.daily-refresh.plist`.

## Daily (after 15:30 IST, ideally evening)
`python3 scripts/daily_refresh.py`, or the button on the System page.

The daily job runs, in order (a step that fails or times out does not stop the later ones, except where the forecast needs it):

| Steps | What |
|---|---|
| `backfill_bars.py` (up to 3 tries), macro series, `backfill_board_meetings.py`, `refresh_announcements.py` | prices, India VIX and other macro, meeting dates, filings |
| `forecast_volatility.py`, `backup_ledgers.py` | the Nifty 50 forecast, then its backup |
| `backfill_delivery.py`, `backfill_fii_dii.py`, `refresh_fundamentals.py` | delivery, FII/DII, quarterly results |
| `check_nse_daily.py`, `backfill_global.py`, `build_quant.py`, `kept_promises.py` | price cross-check, index series, Quant Lens figures, promise scoreboard |
| `build_serving_artifacts.py`, `paper_trade.py`, `backup_ledgers.py` | serving features, paper book, backup |
| `backfill_bhav500.py`, `fetch_index_lists.py`, `fetch_corporate_actions.py`, `build_bars500.py` | all-NSE files, index lists, splits and dividends, Nifty 500 bars |
| `build_quant.py --500`, `check_thresholds.py` | figures for the 500 names, notices for your own limits |
| `backfill_meetings500.py`, `refresh_filings500.py`, `build_m500.py`, `forecast_500.py` | Nifty 500 meetings, filings, pages, forecasts |
| `fetch_intraday_yahoo.py` (1m, 5m, 15m), `snapshot_states.py` | minute bars and the Intraday table |

Other scheduled jobs: `com.stm.catch-up` (at login, runs the refresh if a forecast was missed) `com.stm.preopen` (weekdays 08:30) and `com.stm.intraday-shakedown` (`intraday_shakedown.py`); see the launchd README linked below.

## First-time data setup
| Order | Command | Gets |
|---|---|---|
| 1 | `python3 scripts/backfill_bars.py` | prices since 2021 |
| 2 | `python3 scripts/backfill_history.py` | 2008-2020 training history |
| 3 | `python3 scripts/backfill_announcements.py` | company filings |
| 4 | `python3 scripts/backfill_board_meetings.py` | meeting dates |
| 5 | `python3 scripts/build_serving_artifacts.py` | direction model and serving features |
| 6 | `python3 scripts/run_vol_forecast_v2.py`, `scripts/study/run_vol_history.py`, `run_vol_ranges.py` | backtests, ranges |
| 7 | `python3 scripts/forecast_volatility.py` | live forecasts |

Macro series are refreshed by the daily job. Yahoo has no 3-minute interval; 3-minute bars would have to be built from 1-minute bars, which Yahoo keeps for 7 sessions. Optional research data: `backfill_global.py`, `oneoff/backfill_intraday.py`, `oneoff/backfill_options.py`.

The System page lists each data source with its newest date. The daily job also adds new company filings (`refresh_announcements.py`) and embeds them if Ollama is running; restart the server for the Ask page to see them. A running server picks up new forecasts, features and models by itself within about five minutes. `backfill_announcements.py` rebuilds the whole set.

`python3 scripts/forward_report.py` summarises the forward record and its scores.

The daily publish (`scripts/daily_publish.sh`) refuses to run while there are uncommitted changes or failing tests; commit first.

The System page lists the last refreshes and any trading day with no saved forecast. To back up the forward records automatically, put one folder path (outside this project) in `data/processed/backup_dir.txt`; or run `python3 scripts/backup_ledgers.py <folder>`.

`forecast_volatility.py` also saves next-day range bands (`data/processed/range_latest.json`, ledger `range_ledger.jsonl`), shown on stock pages only on this computer.

Before 09:00 on a trading day, `python3 scripts/preopen_risk.py` builds the Pre-open page (results due, last US session, past gap frequency). It is scheduled as `com.stm.preopen` (weekdays 08:30, log `~/Library/Logs/stm-preopen.log`; remove like the refresh job). `scripts/oneoff/backfill_time_of_day.py` rebuilds the time-of-day pattern from the public minute data (about 1.3 GB transfer).

Stock pages on this computer also have a position-size calculator (arithmetic only; not published).

## Intraday time and memory budget (T-200, measured 2026-12-18, 499 names)
Run `python3 scripts/measure_intraday_budget.py`; it writes `reports/intraday_budget.json`. Numbers are for this Mac (25.8 GB RAM) and exclude the network time of a live Yahoo poll, which needs a trading day to measure.

| Job | p50 | p95 | Target |
|---|---|---|---|
| Prepare (once a session, before the open) | 9.59 s | n/a | no target set (runs once) |
| State snapshot per 5-minute bar | 0.591 s | 0.676 s | 20 s |
| Bar to readable table, replay clock (`reports/intraday_feed_sim.json`) | 3.57 s | 3.69 s | 10 s |
| Scanner, two conditions, sorted, 50 rows | 1 ms | 1 ms | 1 s |
| API `states` | 4 ms | 4 ms | 1 s |
| API `scan` | 4 ms | 5 ms | 1 s |
| API `breadth` | 4 ms | 5 ms | 1 s |
| API `play` | 6 ms | 7 ms | 1 s |
| API `stock` | 7 ms | 8 ms | 1 s |
| API `replay_frame` | 6 ms | 6 ms | 1 s |

Memory: peak **1847 MB** for a process that loads the 5-minute store (775 MB once loaded) and runs prepare. No memory target existed before this review, so one is set: the live runner stays under 2.5 GB (about 10% of this Mac's RAM). Most of the peak is the per-row text columns `day` and `slot` made in `prepare`; storing them as categories would cut it, and is not done because nothing needs it yet.

## Kill switch
`POST /v3/admin/kill` (server started with `STM_ADMIN_TOKEN`). Forecasts are withheld until reset.

## When something looks wrong
| Symptom | Meaning | Action |
|---|---|---|
| "Out of date" notice, AMBER | data older than the limit | refresh |
| Fewer stocks or an older date than expected | the price vendor is late | refresh later |
| Audit log "BROKEN" | a log line was changed | stop and inspect `data/processed/ops/audit.jsonl` |
| Ask page says it is off | server started without the flags | restart with `--evidence --explain` |

## Results notices
Off by default. To get a desktop notice when a company you hold or star has had its results meeting: in the app, *My summary* → *Settings and backup* → *Turn on*. This saves the stock ids (no amounts) to `data/processed/result_notice.json`, checked after each daily refresh. When your stars or holdings change, the same place says so; press *Update the list*. *Turn off* deletes the saved list (*Remove my holdings and journal* does too).

## Backups
System page → *Download a backup of these records* (a zip with each chain's status), then keep it off this machine; they cannot be recreated.

## Tests and docs
`python3 -m pytest -q`; `python3 scripts/smoke_web.py` checks every app route against your real data. After adding or renaming code run `python3 scripts/build_docs.py`.

If the price vendor omits a whole session, or serves it as a flat zero-volume placeholder, fetch it from NSE once: `python3 scripts/backfill_missing_session.py <missing day> <next day>`, then `python3 scripts/backfill_bars.py`; ingestion keeps it in place.

For an encrypted copy every day as well (in `<backup folder>/encrypted/`, last 12 kept), store a passphrase of 12 or more characters once, in the Keychain:
`security add-generic-password -s stm-ledger-pass -a "$USER" -w` (it asks for it). Keep it somewhere else too: without it the copies cannot be read.
Restore one with `python3 -m nifty_analyser.ops.ledger_crypt restore <file> <new empty folder>`. Removing your data in the app also removes these copies.

"backup failed: shorter or changed since the last backup" means a ledger lost lines or was edited. Nothing older was deleted. Compare the file in
`suspect-ledgers-*` with the newest `nifty-ledgers-*` copy and restore from the copy before the next refresh.

Restore the forward ledgers: copy the `*.jsonl` files from the newest `nifty-ledgers-*` folder in the backup location into
`data/processed/`, then check the System page says the record is intact. Never overwrite a live ledger that has more entries.
The same folder (and the download zip) holds `thresholds.json` (your limits) and `holidays.txt` when you have them; copy those back too.

## Health and recovery

- `python3 scripts/health.py`: data age, last run, ledger chains, free disk, scheduled jobs, wake time. Non-zero exit on any failure.
- `python3 scripts/disk_report.py`: free space and the largest paths under `data/`. A refresh does not start under 5 GB free; the 08:30 pre-open run notifies you under 8 GB.
- Jobs and the wake schedule: [../scripts/launchd/README.md](../scripts/launchd/README.md).
