# Operations

## Install
`pip install -r requirements.txt` (research studies also need `requirements-optional.txt`).

## Start the app
Double-click `Nifty Analyser.command`, or `python3 scripts/serve.py` and open http://127.0.0.1:8310/.
Add `--evidence --explain` for the Ask page (needs Ollama).

Shortcuts: `/` focuses the search box; Cmd-K or Ctrl-K jumps to a stock; a focused chart steps with the arrow keys.

## Unattended job
Installed as `com.stm.daily-refresh` (weekdays 19:00, log `~/Library/Logs/stm-daily-refresh.log`). Check: `launchctl print gui/$(id -u)/com.stm.daily-refresh`. Remove: `launchctl bootout gui/$(id -u)/com.stm.daily-refresh`, then delete `~/Library/LaunchAgents/com.stm.daily-refresh.plist`.

## Daily (after 15:30 IST, ideally evening)
`python3 scripts/daily_refresh.py`, or the button on the System page.

## First-time data setup
| Order | Command | Gets |
|---|---|---|
| 1 | `python3 scripts/backfill_bars.py` | prices since 2021 |
| 2 | `python3 scripts/backfill_history.py` | 2008-2020 training history |
| 3 | `python3 scripts/backfill_announcements.py` | company filings |
| 4 | `python3 scripts/backfill_board_meetings.py` | meeting dates |
| 5 | `python3 scripts/build_serving_artifacts.py` | direction model and serving features |
| 6 | `python3 scripts/run_vol_forecast_v2.py`, `run_vol_history.py`, `run_vol_ranges.py` | backtests, ranges |
| 7 | `python3 scripts/forecast_volatility.py` | live forecasts |

Macro series are refreshed by the daily job. Optional research data: `backfill_global.py`, `backfill_intraday.py`, `backfill_options.py`.

The System page lists each data source with its newest date. The daily job also adds new company filings (`refresh_announcements.py`) and embeds them if Ollama is running; restart the server for the Ask page to see them. A running server picks up new forecasts, features and models by itself within about five minutes. `backfill_announcements.py` rebuilds the whole set.

`python3 scripts/forward_report.py` summarises the forward record and its scores.

The daily publish (`scripts/daily_publish.sh`) refuses to run while there are uncommitted changes or failing tests; commit first.

The System page lists the last refreshes and any trading day with no saved forecast. To back up the forward records automatically, put one folder path (outside this project) in `data/processed/backup_dir.txt`; or run `python3 scripts/backup_ledgers.py <folder>`.

`forecast_volatility.py` also saves next-day range bands (`data/processed/range_latest.json`, ledger `range_ledger.jsonl`), shown on stock pages only on this computer.

Before 09:00 on a trading day, `python3 scripts/preopen_risk.py` builds the Pre-open page (results due, last US session, past gap frequency). It is scheduled as `com.stm.preopen` (weekdays 08:30, log `~/Library/Logs/stm-preopen.log`; remove like the refresh job). `backfill_time_of_day.py` rebuilds the time-of-day pattern from the public minute data (about 1.3 GB transfer).

Stock pages on this computer also have a position-size calculator (arithmetic only; not published).

## Kill switch
`POST /v3/admin/kill` (server started with `STM_ADMIN_TOKEN`). Forecasts are withheld until reset.

## When something looks wrong
| Symptom | Meaning | Action |
|---|---|---|
| "Out of date" notice, AMBER | data older than the limit | refresh |
| Fewer stocks or an older date than expected | the price vendor is late | refresh later |
| Audit log "BROKEN" | a log line was changed | stop and inspect `data/processed/ops/audit.jsonl` |
| Ask page says it is off | server started without the flags | restart with `--evidence --explain` |

## Backups
System page → *Download a backup of these records* (a zip with each chain's status), then keep it off this machine; they cannot be recreated.

## Tests and docs
`python3 -m pytest -q`; `python3 scripts/smoke_web.py` checks every app route against your real data. After adding or renaming code run `python3 scripts/build_docs.py`.

If the price vendor omits a whole session, fetch it from NSE once: `python3 scripts/backfill_missing_session.py <missing day> <next day>`; ingestion keeps it in place.

Restore the forward ledgers: copy the `*.jsonl` files from the newest `nifty-ledgers-*` folder in the backup location into
`data/processed/`, then check the System page says the record is intact. Never overwrite a live ledger that has more entries.
