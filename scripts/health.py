"""One command for the state of the daily system: data age, last run, ledger chains, free disk, scheduled jobs, wake time.
Exit code 1 if any check fails. Reads only (T-253, T-244).  Run: python3 scripts/health.py"""
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.ops import disk
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.refresh import disk_problem
from nifty_analyser.ops.runlog import recent_runs

JOBS = ("com.stm.daily-refresh", "com.stm.preopen")
LEDGERS = ("vol_ledger.jsonl", "range_ledger.jsonl", "paper_ledger.jsonl")
MAX_DATA_AGE_DAYS = 4      # a long weekend with a holiday
MAX_RUN_MINUTES = 45       # KR10.3
MAX_ACTIONS_AGE_DAYS = 7   # splits and bonuses file; the refresh rewrites it every run


def data_check(newest: date, today: date):
    age = (today - newest).days
    return "data age", age <= MAX_DATA_AGE_DAYS, f"newest bar {newest}, {age} days old"


def run_check(runs: list[dict]):
    if not runs:
        return "last run", False, "no run recorded"
    last = runs[0]
    return "last run", bool(last["ok"]), f"started {last['started']}" + ("" if last["ok"] else f", failed: {', '.join(last['failed'])}")


def ledger_checks(folder: Path):
    out = []
    for name in LEDGERS:
        if (folder / name).exists():
            ok, at = AuditLog(folder / name).verify()
            out.append((f"chain {name}", ok, "intact" if ok else f"broken at entry {at}"))
        else:
            out.append((f"chain {name}", False, "file is missing"))
    return out


def jobs_check(listing: str):
    missing = [j for j in JOBS if j not in listing]
    return "scheduled jobs", not missing, "loaded" if not missing else f"not loaded: {', '.join(missing)}"


def wake_check(schedule: str):
    """`pmset -g sched` must show a repeating wake before the 19:00 run (see scripts/launchd/README.md)."""
    found = re.search(r"(wakeorpoweron|wake) at (\d{1,2}):(\d{2})(AM|PM)? (weekdays|every day)", schedule)
    return "wake schedule", bool(found), found.group(0) if found else "no repeating wake set"


def power_check(batt: str):
    on_battery = "Battery Power" in batt
    return "power", not on_battery, "on battery: the run may stall if the Mac sleeps" if on_battery else "mains or unknown"


def duration_check(runs: list[dict]):
    if not runs:
        return "run time", True, "no run recorded"
    took = (datetime.fromisoformat(runs[0]["finished"]) - datetime.fromisoformat(runs[0]["started"])).total_seconds() / 60
    slow = took > MAX_RUN_MINUTES
    asleep = runs[0].get("asleep_s")
    why = f"the Mac slept {asleep / 60:.0f} of them" if asleep else "the Mac was probably asleep"
    return "run time", not slow, f"last run {took:.0f} min" + (f" (limit 45; {why})" if slow else "")


def contract_check(problems: dict[str, list[str]]):
    return "data contracts", not problems, "; ".join(f"{f}: {p[0]}" for f, p in problems.items()) or "all sources as expected"


def actions_check(path: Path, today: date):
    """Without this file, splits and bonuses are not applied to prices."""
    if not path.exists():
        return "corporate actions", False, f"{path.name} is missing; run: python3 scripts/fetch_corporate_actions.py"
    age = (today - date.fromtimestamp(path.stat().st_mtime)).days
    return "corporate actions", age <= MAX_ACTIONS_AGE_DAYS, f"file written {age} days ago (limit {MAX_ACTIONS_AGE_DAYS})"


def disk_check(problem: str | None, low: str | None):
    """A refusal fails; less than the warning level is a warning (ok is None) that does not change the exit code."""
    if problem:
        return "disk", False, problem
    return ("disk", None, low) if low else ("disk", True, "enough free space")


def command(*args) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def main() -> int:
    from nifty_analyser.data.store import load_universe_bars

    from nifty_analyser.data.contracts import check_all
    from nifty_analyser.monitoring.live_drift import health_line, levels
    from nifty_analyser.ops.audit import AuditLog
    from nifty_analyser.ops.vol_forecast import graded_rows

    problem = disk_problem(ROOT)
    bars = load_universe_bars()
    checks = [data_check(bars.event_time.max().date(), date.today()),
              run_check(recent_runs(DATA_PROCESSED_DIR / "refresh_runs.jsonl", 1)),
              *ledger_checks(DATA_PROCESSED_DIR), disk_check(problem, disk.warning(ROOT)),
              jobs_check(command("launchctl", "list")), wake_check(command("pmset", "-g", "sched")),
              power_check(command("pmset", "-g", "batt")), duration_check(recent_runs(DATA_PROCESSED_DIR / "refresh_runs.jsonl", 1)),
              contract_check(check_all(date.today())),
              actions_check(DATA_RAW_DIR / "corporate_actions.json", date.today()),
              health_line(levels(graded_rows(AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl"), bars)))]
    for name, ok, detail in checks:
        print(f"{'warn' if ok is None else 'ok  ' if ok else 'FAIL'} {name}: {detail}")
    return 1 if any(ok is False for _, ok, _ in checks) else 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
