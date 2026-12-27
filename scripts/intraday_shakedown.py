"""Ten-session forward shakedown driver (T-203, KR8.2, KR8.3). Local only (D-014); descriptive context, not signals (D-013).
  tick 10:30|11:30|13:00   fetch today's 5m bars, wait until the snapshot's last bar is in for >=80% of names, then record into the ledger
  close                    fetch today's 5m bars, grade every recorded snapshot once the 15:25 bars exist, print status
  auto                     what is due now by the IST clock (launchd, weekdays: 10:33/10:43/10:53, 11:33/11:43/11:53, 13:03/13:13/13:23, 15:40/15:50/16:00; a retry costs nothing once the step is done)
  status                   sessions graded of 10, coverage per snapshot against the 75-85% target, chain check
A missed tick is never back-filled (the ledger refuses). A day with no bars (holiday, feed down) records nothing."""
from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intraday_ledger as cli
from fetch_intraday_yahoo import main as fetch_main
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.intraday_bars import IST, action_factors, share_basis_changed
from nifty_analyser.ops import intraday_ledger as il
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.preopen import keep_awake

TARGET_SESSIONS, MIN_FRAC, RETRIES, WAIT_S = 10, 0.8, 4, 60


def last_slot_ready(b: pd.DataFrame, day: str, cut: str) -> float:
    """Share of names whose last bar before `cut` (the bar starting 5 minutes earlier) has arrived, out of the names in the fullest of the last five stored sessions
    (a fetch that returns 3 names of 500 is 0.6% ready, not 100%)."""
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    days = t.dt.strftime("%Y-%m-%d")
    today = b[days == day]
    if today.empty:
        return 0.0
    before = days[days < day]
    recent = b[days.isin(sorted(before.unique())[-5:])]
    by_day = recent.symbol.groupby(days[recent.index]).agg(set)
    expected = max(by_day, key=len) if len(by_day) else set(today.symbol)
    want = pd.Timestamp(f"{day} {cut}", tz=IST) - pd.Timedelta(minutes=5)
    have = pd.to_datetime(today.event_time).dt.tz_convert(IST) == want
    return float(len(set(today[have].symbol) & expected) / len(expected))


def _payloads(led: AuditLog, kind: str) -> list[dict]:
    return [e for e in led.read() if e["kind"] == kind]


def status(led: AuditLog, days=None, now=None) -> dict:
    """The scorecard plus what a reader needs to judge it: snapshots never recorded on trading days since the first record (`days`: sessions seen in the
    stored bars) and the longest delay between a snapshot time and its record."""
    s = il.scorecard(led)
    s["target_sessions"] = TARGET_SESSIONS
    s["shakedown_complete"] = bool(s["chain_ok"] and s["sessions"] >= TARGET_SESSIONS)
    rec = {(e["payload"]["day"], e["payload"]["snapshot"]): e for e in _payloads(led, "intraday_projection")}
    late = [(pd.Timestamp(e["ts"]) - pd.Timestamp(e["payload"]["asof"])).total_seconds() / 60 for e in rec.values() if e.get("ts")]
    s["max_record_delay_min"] = round(max(late), 1) if late else None
    now = pd.Timestamp.now(tz=IST) if now is None else pd.Timestamp(now)
    first = min((d for d, _ in rec), default=None)
    s["missed"] = [f"{d} {snap}" for d in sorted(set([] if days is None else days)) if first and d >= first for snap in il.SNAPSHOTS
                   if (d, snap) not in rec and pd.Timestamp(f"{d} {snap}", tz=IST) + pd.Timedelta(minutes=30) < now]
    return s


def _days(b: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")


def tick(snap: str, led: AuditLog, fetch=lambda: fetch_main(["--interval", "5m", "--period", "1d"]), load=cli.bars, now=None, sleep=time.sleep, actions=None) -> str:
    """Only today's bars count: a holiday or a lagging feed leaves nothing for today and records nothing (never yesterday's session)."""
    day = (pd.Timestamp.now(tz=IST) if now is None else pd.Timestamp(now).tz_convert(IST)).strftime("%Y-%m-%d")
    for i in range(RETRIES):
        try:
            fetch()
        except Exception as exc:                       # network or rate limit: try again, and use what is stored
            print(f"fetch failed: {type(exc).__name__}: {str(exc)[:120]}")
        b = load()
        if last_slot_ready(b, day, snap) >= MIN_FRAC:
            proj = il.projections(b, day, snap)
            table = action_factors(DATA_RAW_DIR / "corporate_actions.json") if actions is None else actions
            if len(proj):                                  # a split or bonus name would be graded against volume on another share count
                proj = proj[~proj.symbol.isin(share_basis_changed(table, day))]
            if proj.empty:
                return f"{day} {snap}: too little stored history to project from, nothing recorded"
            e = il.record(led, day, snap, proj, now=now)
            return f"{day} {snap}: " + (f"recorded {e['payload']['n']} names, seq {e['seq']}" if e else "already recorded")
        if i < RETRIES - 1:
            sleep(WAIT_S)
    return f"{day} {snap}: bars not ready after {RETRIES} tries, nothing recorded"


def ungraded_days(led: AuditLog) -> list[str]:
    done = {(e["payload"]["day"], e["payload"]["snapshot"]) for e in _payloads(led, "intraday_grade")}
    return sorted({e["payload"]["day"] for e in _payloads(led, "intraday_projection") if (e["payload"]["day"], e["payload"]["snapshot"]) not in done})


def close(led: AuditLog, fetch=lambda: fetch_main(["--interval", "5m", "--period", "5d"]), load=cli.bars, now=None) -> dict:
    """Grade every recorded session that is still ungraded, not only today's: outcomes do not change, so a run missed while the Mac slept is caught up."""
    try:
        fetch()
    except Exception as exc:
        print(f"fetch failed: {type(exc).__name__}: {str(exc)[:120]}")
    b = load()
    for day in ungraded_days(led):
        il.grade(led, b, day, now=now)
    return status(led, days=_days(b).unique(), now=now)


def refresh_states(run=subprocess.run) -> None:
    """Rebuild the table behind #/intraday from the bars just fetched. A failure is printed and ignored: the ledger entry is already written."""
    try:
        run([sys.executable, str(Path(__file__).with_name("snapshot_states.py"))], check=True, timeout=600)
    except Exception as exc:
        print(f"state table not rebuilt: {type(exc).__name__}: {str(exc)[:120]}")


def which(now: pd.Timestamp) -> str | None:
    """What the scheduler should do at wall-clock `now` (IST): a tick for the latest snapshot at least 3 minutes old, `close` from 15:35, else nothing."""
    m = now.hour * 60 + now.minute
    if m >= 15 * 60 + 35:
        return "close"
    due = [s for s in il.SNAPSHOTS if m >= int(s[:2]) * 60 + int(s[3:]) + 3]
    return f"tick {due[-1]}" if due else None


def already_done(led: AuditLog, todo: str, day: str) -> bool:
    """True when this tick or close has nothing left to do today, so a retry run costs no fetch."""
    rec = [e["payload"]["snapshot"] for e in led.read() if e["kind"] == "intraday_projection" and e["payload"]["day"] == day]
    if todo.startswith("tick"):
        return todo.split()[1] in rec
    if ungraded_days(led):
        return False
    graded = {e["payload"]["snapshot"] for e in led.read() if e["kind"] == "intraday_grade" and e["payload"]["day"] == day}
    return set(rec) <= graded


def main(argv: list[str]) -> int:
    hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]      # launchd gives 256 open files; 500 downloads need more (names were lost to it)
    resource.setrlimit(resource.RLIMIT_NOFILE, (4096 if hard == resource.RLIM_INFINITY else min(4096, hard), hard))
    led = AuditLog(cli.LEDGER)
    cmd = argv[0] if argv else "status"
    if cmd != "status":
        keep_awake(os.getpid())          # a Mac that idles to sleep mid-run records late or not at all (T-211)
    if cmd == "tick" and len(argv) == 2 and argv[1] in il.SNAPSHOTS:
        print(tick(argv[1], led))
        refresh_states()
    elif cmd == "close":
        print(json.dumps(close(led), indent=1))
        refresh_states()
    elif cmd == "auto":
        now = pd.Timestamp.now(tz=IST)
        todo = which(now) if now.weekday() < 5 else None
        if todo and already_done(led, todo, now.strftime("%Y-%m-%d")):
            print(f"{now:%F %H:%M} auto: {todo} already done")
            return 0
        print(f"{now:%F %H:%M} auto: {todo or 'nothing due'}")
        return main(todo.split()) if todo else 0
    elif cmd == "status":
        print(json.dumps(status(led, days=_days(cli.bars()).unique()), indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main(sys.argv[1:]))
