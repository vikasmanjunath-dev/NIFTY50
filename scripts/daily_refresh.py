"""One command to keep the forward test accruing (safe to run daily; books are only added at rebalances):
Yahoo bars refresh -> rebuild serving features (and refit the model only when a rebalance is due: >= hold_days trading days
since the last book) -> paper_trade -> forecasts.
Run: python3 scripts/daily_refresh.py      Cron (weekdays 19:00 IST):  0 19 * * 1-5 cd /Users/vkm/Desktop/STM && python3 scripts/daily_refresh.py >> data/processed/refresh.log 2>&1"""
import os, subprocess, sys, time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.contracts import hold_aside
from nifty_analyser.data.macro import MACRO_SERIES, ingest_macro
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops import paper
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops import pyversion
from nifty_analyser.ops.notify import message, notify
from nifty_analyser.ops.preopen import keep_awake
from nifty_analyser.ops.refresh import disk_problem, refresh_macro, single_instance
from nifty_analyser.ops.runlog import append_run, budget_report, budget_text
from nifty_analyser.ops.vol_forecast import LEDGER_KIND
IST = ZoneInfo("Asia/Kolkata")
DEADLINE_S = 150 * 60     # wall clock, sleep included: optional steps are skipped after this (T-247)
BARS_RETRY_S = 10 * 60    # no further price retries after this, so the forecast is not held back
started_at = time.time()
failed: list[str] = []
failed_calls: dict[str, tuple] = {}     # script step -> how to call it again (T-246)
RETRY_WAIT_S = 15 * 60
ASLEEP_WORTH_SAYING_S = 10 * 60
seconds: dict[str, float] = {}


@contextmanager
def timed(step: str):
    """Wall-clock time, so that time asleep counts: the run has to finish before the next open (T-215)."""
    t0 = time.time()
    try:
        yield
    finally:
        seconds[step] = round(seconds.get(step, 0) + time.time() - t0, 1)


def run(script, *args, timeout=None, optional=False):
    """One step. A step that hangs (a slow exchange site) is cut off and counted as failed, so it cannot hold up the forecast.
    An optional step is not started once the run is past its deadline; it is listed as skipped."""
    if optional and time.time() - started_at > DEADLINE_S:
        failed.append(f"skipped after deadline: {script}")
        print(f"{script} skipped: the run is past its deadline")
        return
    try:
        kind = f" {args[1]}" if args[:1] == ("--interval",) else " --500" if args[:1] == ("--500",) else ""   # one script, several steps
        with timed(script.removesuffix(".py") + kind):
            subprocess.run([sys.executable, str(root / "scripts" / script), *args], cwd=root, check=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        failed.append(script)
        failed_calls[script] = (args, timeout, optional)
        raise subprocess.CalledProcessError(124, exc.cmd) from exc
    except subprocess.CalledProcessError:
        failed.append(script)
        failed_calls[script] = (args, timeout, optional)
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


def optional_step(what: str, script: str, *args, timeout: int) -> None:
    try:
        run(script, *args, timeout=timeout, optional=True)
    except subprocess.CalledProcessError as exc:
        print(f"{what} failed, keeping cache: {exc}")


def side_record(script: str, *, timeout: int) -> None:
    """A side record no page reads: it is not started past the deadline, and its failure is only printed, never a failed refresh."""
    if time.time() - started_at > DEADLINE_S:
        print(f"{script} skipped: the run is past its deadline")
        return
    try:
        with timed(script.removesuffix(".py")):
            subprocess.run([sys.executable, str(root / "scripts" / script)], cwd=root, check=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError) as exc:     # incomplete data is refused by the script itself; the next run tries again
        print(f"{script} did not log: {exc}")


def check_sources() -> None:
    """Before the forecast reads them: a damaged file is set aside and its last good copy restored."""
    try:
        for line in hold_aside(datetime.now(IST).date(), DATA_PROCESSED_DIR / "source_copies"):
            print(line)
            failed.append(f"data contract: {line}")
    except Exception as exc:  # noqa: BLE001  a broken check must not stop the forecast
        print(f"source check failed: {exc}")


def backup() -> None:
    destination = DATA_PROCESSED_DIR / "backup_dir.txt"   # one line: a folder outside the project
    if destination.exists():
        try:
            run("backup_ledgers.py", destination.read_text().strip())
        except subprocess.CalledProcessError as exc:
            print(f"ledger backup failed: {exc}")


def retry_failed() -> None:
    """Failed script steps get one more try, later; the ledgers refuse duplicates, so a second forecast run adds nothing (T-246).
    A script run with several argument sets (the three minute-bar fetches) repeats only the last one that failed."""
    if not failed_calls or time.time() - started_at + RETRY_WAIT_S > DEADLINE_S:
        return
    print("retrying once, later:", ", ".join(failed_calls))
    time.sleep(RETRY_WAIT_S)
    wrote = False       # did a retry write to the forecast ledger? then it must reach the backup
    for script, (args, timeout, optional) in list(failed_calls.items()):
        del failed_calls[script]
        before = failed.count(script)
        wrote = wrote or script == "forecast_volatility.py"    # it may write the ledger and fail afterwards
        try:
            run(script, *args, timeout=timeout, optional=optional)
        except subprocess.CalledProcessError as exc:
            print(f"{script} failed again: {exc}")
            del failed[-1]              # already listed once
            continue
        if failed.count(script) == before:
            failed.remove(script)
            wrote = wrote or script == "backfill_bars.py"
            if script == "backfill_bars.py":   # fresher prices: forecast again, then back up
                try:
                    run("forecast_volatility.py", timeout=900)
                except subprocess.CalledProcessError as exc:
                    print(f"forecast step failed: {exc}")
    if wrote:
        backup()


def holidays(path: Path | None = None) -> frozenset:
    """Exchange holidays you keep in data/processed/holidays.txt, one YYYY-MM-DD a line; '#' starts a note. No file, no holidays."""
    try:
        lines = (path or DATA_PROCESSED_DIR / "holidays.txt").read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return frozenset()
    out = set()
    for line in lines:
        try:
            out.add(date.fromisoformat(line.split("#")[0].strip()))
        except ValueError:
            continue
    return frozenset(out)


def forecast_due(now: datetime, latest_forecast: str, closed: frozenset = frozenset()) -> bool:
    """True when the last closed weekday has no forecast and the next weekday has not opened yet (T-245). `now` is IST wall time.
    Exchange holidays are known only if you list them (`closed`); without that, one costs an extra run that adds nothing."""
    day = now.date()
    while day.weekday() > 4 or day in closed or (day == now.date() and now.hour < 16):
        day -= timedelta(days=1)
    following = day + timedelta(days=1)
    while following.weekday() > 4 or following in closed:
        following += timedelta(days=1)
    return latest_forecast < str(day) and now < datetime(following.year, following.month, following.day, 9, 15)


def latest_forecast_date() -> str:
    return max((e["payload"]["date"] for e in AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl").read() if e["kind"] == LEDGER_KIND), default="")


def main():
    # first only what the forecast reads (prices, macro, meeting dates, filings), then the forecast and its backup; everything else waits (T-247)
    for attempt in range(3):   # the vendor is sometimes late for a few stocks; the forecast waits for 95% of members
        try:
            run("backfill_bars.py", timeout=900)
            failed[:] = [f for f in failed if f != "backfill_bars.py"]     # an earlier attempt's failure is mended
            failed_calls.pop("backfill_bars.py", None)
        except subprocess.CalledProcessError as exc:   # keep going on cached prices; the run is logged as failed
            print(f"some prices were not refreshed: {exc}")
        if newest_day_coverage() >= 0.95 or attempt == 2 or time.time() - started_at > BARS_RETRY_S:
            break
        print("prices for the newest day are incomplete; trying again in 5 minutes")
        time.sleep(300)
    with timed("macro"):
        failed.extend(f"macro {name}" for name in refresh_macro(MACRO_SERIES, ingest_macro))     # keeps India VIX etc. in step with the bars
    try:
        run("backfill_board_meetings.py", timeout=300)                      # newly announced meeting dates
    except subprocess.CalledProcessError as exc:
        print(f"board-meeting refresh failed, keeping cache: {exc}")
    try:
        run("refresh_announcements.py", timeout=900)                        # filings are a forecast input (vol_forecast.load_inputs)
    except subprocess.CalledProcessError as exc:
        print(f"filings refresh failed, keeping cache: {exc}")
    try:
        check_sources()
        run("forecast_volatility.py", timeout=900)
    except subprocess.CalledProcessError as exc:   # records already written must still be backed up
        print(f"forecast step failed: {exc}")
    backup()
    # the 500-stock forecast and what it reads come next and are not optional: a slow or sleeping earlier step must not drop it (S8B-1)
    five_hundred((("backfill_bhav500.py", ["--start", str((datetime.now() - timedelta(days=14)).date())], 1200), ("fetch_index_lists.py", [], 300),
                  ("fetch_corporate_actions.py", [], 600),   # a split or bonus missing here shows as a false 50% crash on the page (B-81)
                  ("build_bars500.py", [], 900), ("backfill_meetings500.py", ["--members"], 900), ("forecast_500.py", [], 1500)), optional=False)
    for script, args, what in (("backfill_delivery.py", ["--recent"], "delivery refresh"), ("backfill_fii_dii.py", [], "FII/DII refresh"),
                                ("refresh_fundamentals.py", [], "quarterly results refresh")):
        optional_step(what, script, *args, timeout=1800)         # inputs of the direction study, not of the forecast
    optional_step("price cross-check", "check_nse_daily.py", timeout=300)
    optional_step("index refresh", "backfill_global.py", timeout=600)        # the Nifty series behind beta
    side_record("record_index_range.py", timeout=300)                        # F-308 forward record; after the index and VIX refreshes
    optional_step("quant values", "build_quant.py", timeout=600)
    optional_step("promise scoreboard", "kept_promises.py", timeout=600)
    try:   # paper trading is a side study
        dates = sorted(str(d.date()) for d in load_universe_bars().event_time.unique())
        bk = paper.books(AuditLog(DATA_PROCESSED_DIR / "paper_ledger.jsonl"))
        if not bk or paper.is_due(AuditLog(DATA_PROCESSED_DIR / "paper_ledger.jsonl"), dates[-1], dates):
            print("rebalance due -> rebuilding serving artifacts"); run("build_serving_artifacts.py", optional=True)
        else:                                                  # health is judged on the store's age, so refresh it daily
            run("build_serving_artifacts.py", "--features-only", optional=True)
        run("paper_trade.py", optional=True)
    except Exception as exc:  # noqa: BLE001
        if not isinstance(exc, subprocess.CalledProcessError):   # script failures are already listed
            failed.append("paper trading")
        print(f"paper trading failed: {exc}")
    backup()   # the paper ledger may have grown since the first backup
    # the rest of the 500-stock track; each step has its own time limit, and one failing never stops the next
    five_hundred((("build_quant.py", ["--500"], 120), ("check_thresholds.py", [], 60), ("refresh_filings500.py", [], 600), ("notify_results.py", [], 60),
                  ("build_m500.py", [], 600), ("refresh_forward500.py", [], 600),   # T-306: data/processed/forward500.md stays current
                  # minute bars from Yahoo (no 3-minute interval exists; 1m keeps only 7 sessions, so a missed day is the one that cannot be refilled)
                  ("fetch_intraday_yahoo.py", ["--interval", "1m", "--period", "7d"], 600), ("fetch_intraday_yahoo.py", ["--interval", "5m", "--period", "60d"], 600),
                  ("fetch_intraday_yahoo.py", ["--interval", "15m", "--period", "60d"], 600),
                  ("snapshot_states.py", [], 600),          # the table behind #/intraday; after the 5m bars, or the page stays on an old day
                  ("check_intraday_storage.py", [], 300)),  # report only: rotation deletes bars, so --apply stays the owner's
                 optional=True)


def five_hundred(steps, *, optional: bool) -> None:
    for script, args, limit in steps:
        try:
            run(script, *args, timeout=limit, optional=optional)
        except subprocess.CalledProcessError as exc:
            print(f"Nifty 500 step {script} failed: {exc}")


# --wait (used by the daily publish): queue behind a refresh that is already running instead of failing
def cli() -> None:
    pyversion.require()
    wall_from, awake_from = time.time(), time.monotonic()     # on a Mac the second stands still during sleep, as do the step time limits
    if "--catch-up" in sys.argv[1:] and not forecast_due(datetime.now(IST).replace(tzinfo=None), latest_forecast_date(), holidays()):
        print("catch-up: nothing is due")
        return
    log = DATA_PROCESSED_DIR / "refresh_runs.jsonl"
    with single_instance(DATA_PROCESSED_DIR / "refresh.lock", wait="--wait" in sys.argv[1:]) as mine:
        if not mine:
            sys.exit("another refresh is already running")
        started, ok = datetime.now().isoformat(timespec="seconds"), False
        problem = disk_problem(root)
        if problem:
            append_run(log, started, datetime.now().isoformat(timespec="seconds"), False, [problem])
            sys.exit(f"refresh not started, {problem}")
        keep_awake(os.getpid())       # asleep, this run took hours and its requests failed (T-211); this cannot wake a Mac that is already asleep
        try:
            main()
            retry_failed()
            ok = not failed
        except Exception as exc:     # a crash must be named in the log and the notification, not end silently
            failed.append(f"refresh crashed: {type(exc).__name__}: {str(exc)[:100]}")
            raise
        finally:
            took = time.time() - wall_from
            asleep = max(0.0, took - (time.monotonic() - awake_from))     # S8B-2
            slept = {"asleep_s": round(asleep)} if asleep >= ASLEEP_WORTH_SAYING_S else {}
            if slept:
                print(f"the Mac was asleep for {asleep / 60:.0f} of the {took / 60:.0f} minutes of this run; step times include that sleep. "
                      "A sleeping Mac runs the refresh only in short wakes: leave it open and on mains power at 19:00")
            try:
                append_run(log, started, datetime.now().isoformat(timespec="seconds"), ok, failed, seconds, **slept)
            except OSError as exc:       # a full disk must not also swallow the notification
                failed.append("run log not written")
                print(f"run log not written: {exc}")
            text = message(failed, forecast_due(datetime.now(IST).replace(tzinfo=None), latest_forecast_date(), holidays()))
            if text:
                notify(text + (f" The Mac slept {asleep / 60:.0f} min of the run." if slept else ""))
            print(budget_text(budget_report(log)))
        if text and "--status" in sys.argv[1:]:     # for the app's button: a run with failed steps must not read as done (S8B-3)
            sys.exit(text)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    cli()
