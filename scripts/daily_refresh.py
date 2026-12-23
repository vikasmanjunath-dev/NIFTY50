"""One command to keep the forward test accruing (safe to run daily; books are only added at rebalances):
Yahoo bars refresh -> rebuild serving features (and refit the model only when a rebalance is due: >= hold_days trading days
since the last book) -> paper_trade -> forecasts.
Run: python3 scripts/daily_refresh.py      Cron (weekdays 19:00 IST):  0 19 * * 1-5 cd /Users/vkm/Desktop/STM && python3 scripts/daily_refresh.py >> data/processed/refresh.log 2>&1"""
import os, subprocess, sys, time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.macro import MACRO_SERIES, ingest_macro
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops import paper
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.preopen import keep_awake
from nifty_analyser.ops.refresh import refresh_macro, single_instance
from nifty_analyser.ops.runlog import append_run, step_p95
failed: list[str] = []
seconds: dict[str, float] = {}


@contextmanager
def timed(step: str):
    """Wall-clock time, so that time asleep counts: the run has to finish before the next open (T-215)."""
    t0 = time.time()
    try:
        yield
    finally:
        seconds[step] = round(seconds.get(step, 0) + time.time() - t0, 1)


def run(script, *args, timeout=None):
    """One step. A step that hangs (a slow exchange site) is cut off and counted as failed, so it cannot hold up the forecast."""
    try:
        with timed(script.removesuffix(".py") + (f" {args[1]}" if args[:1] == ("--interval",) else "")):
            subprocess.run([sys.executable, str(root / "scripts" / script), *args], cwd=root, check=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        failed.append(script)
        raise subprocess.CalledProcessError(124, exc.cmd) from exc
    except subprocess.CalledProcessError:
        failed.append(script)
        raise


def newest_day_coverage() -> float:
    """Share of today's index members with a usable bar on the newest date. Never raises: a broken check must not stop a refresh."""
    try:
        from nifty_analyser.data.index_membership import instrument_ids_as_of

        rows = load_universe_bars(drop_fail=False)
        day = rows.event_time.max()  # a day of empty bars still counts as the newest day (B-57)
        bars = rows[rows.quality_flag != "FAIL"]
        members = instrument_ids_as_of(day)
        return len(set(bars[bars.event_time == day].instrument_id) & members) / max(len(members), 1)
    except Exception:  # noqa: BLE001
        return 1.0


def main():
    for attempt in range(3):   # the vendor is sometimes late for a few stocks; the forecast waits for 95% of members
        try:
            run("backfill_bars.py", timeout=1800)
        except subprocess.CalledProcessError as exc:   # keep going on cached prices; the run is logged as failed
            print(f"some prices were not refreshed: {exc}")
        if newest_day_coverage() >= 0.95 or attempt == 2:
            break
        print("prices for the newest day are incomplete; trying again in 5 minutes")
        time.sleep(300)
    with timed("macro"):
        failed.extend(f"macro {name}" for name in refresh_macro(MACRO_SERIES, ingest_macro))     # keeps India VIX etc. in step with the bars
    for script, args, what in (("backfill_delivery.py", ["--recent"], "delivery"), ("backfill_fii_dii.py", [], "FII/DII"),
                                ("refresh_fundamentals.py", [], "quarterly results")):
        try:                                                    # inputs of the direction study, not of the forecast
            run(script, *args, timeout=1800)
        except subprocess.CalledProcessError as exc:
            print(f"{what} refresh failed, keeping cache: {exc}")
    try:   # paper trading is a side study: its failure must never cost the day's forecast
        dates = sorted(str(d.date()) for d in load_universe_bars().event_time.unique())
        bk = paper.books(AuditLog(DATA_PROCESSED_DIR / "paper_ledger.jsonl"))
        if not bk or paper.is_due(AuditLog(DATA_PROCESSED_DIR / "paper_ledger.jsonl"), dates[-1], dates):
            print("rebalance due -> rebuilding serving artifacts"); run("build_serving_artifacts.py")
        else:                                                  # health is judged on the store's age, so refresh it daily
            run("build_serving_artifacts.py", "--features-only")
        run("paper_trade.py")
    except Exception as exc:  # noqa: BLE001
        if not isinstance(exc, subprocess.CalledProcessError):   # script failures are already listed
            failed.append("paper trading")
        print(f"paper trading failed: {exc}")
    try:
        run("backfill_board_meetings.py", timeout=900)                      # newly announced meeting dates
    except subprocess.CalledProcessError as exc:
        print(f"board-meeting refresh failed, keeping cache: {exc}")
    try:
        run("refresh_announcements.py", timeout=900)                        # new company filings
    except subprocess.CalledProcessError as exc:
        print(f"filings refresh failed, keeping cache: {exc}")
    try:
        run("forecast_volatility.py")
    except subprocess.CalledProcessError as exc:   # records already written must still be backed up
        print(f"forecast step failed: {exc}")
    destination = DATA_PROCESSED_DIR / "backup_dir.txt"   # one line: a folder outside the project
    if destination.exists():
        try:
            run("backup_ledgers.py", destination.read_text().strip())
        except subprocess.CalledProcessError as exc:
            print(f"ledger backup failed: {exc}")
    # the 500-stock track runs after the Nifty 50 forecast and its ledger backup are safe; each step has its own time limit, and one failing never stops the next
    for script, args, limit in (("backfill_bhav500.py", ["--start", str((datetime.now() - timedelta(days=14)).date())], 1200), ("fetch_index_lists.py", [], 300),
                                ("fetch_corporate_actions.py", [], 600),   # a split or bonus missing here shows as a false 50% crash on the page (B-81)
                                ("build_bars500.py", [], 900), ("backfill_meetings500.py", ["--members"], 900), ("refresh_filings500.py", [], 600), ("build_m500.py", [], 600),
                                ("forecast_500.py", [], 1500),
                                # minute bars from Yahoo (no 3-minute interval exists; 1m keeps only 7 sessions, so a missed day is the one that cannot be refilled)
                                ("fetch_intraday_yahoo.py", ["--interval", "1m", "--period", "7d"], 600), ("fetch_intraday_yahoo.py", ["--interval", "5m", "--period", "60d"], 600),
                                ("fetch_intraday_yahoo.py", ["--interval", "15m", "--period", "60d"], 600),
                                ("snapshot_states.py", [], 600)):          # the table behind #/intraday; after the 5m bars, or the page stays on an old day
        try:
            run(script, *args, timeout=limit)
        except subprocess.CalledProcessError as exc:
            print(f"Nifty 500 step {script} failed: {exc}")


# --wait (used by the daily publish): queue behind a refresh that is already running instead of failing
with single_instance(DATA_PROCESSED_DIR / "refresh.lock", wait="--wait" in sys.argv[1:]) as mine:
    if not mine:
        sys.exit("another refresh is already running")
    keep_awake(os.getpid())       # asleep, this run took hours and its requests failed (T-211); this cannot wake a Mac that is already asleep
    started, ok = datetime.now().isoformat(timespec="seconds"), False
    try:
        main()
        ok = not failed
    finally:
        append_run(DATA_PROCESSED_DIR / "refresh_runs.jsonl", started, datetime.now().isoformat(timespec="seconds"), ok, failed, seconds)
        slow = list(step_p95(DATA_PROCESSED_DIR / "refresh_runs.jsonl").items())[:5]
        print("slowest steps, p95 seconds over the last 10 timed runs:", ", ".join(f"{k} {v:.0f}" for k, v in slow))
