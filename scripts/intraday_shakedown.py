"""Ten-session forward shakedown driver (T-203, KR8.2, KR8.3). Local only (D-014); descriptive context, not signals (D-013).
  tick 10:30|11:30|13:00   fetch today's 5m bars, wait until the snapshot's last bar is in for >=80% of names, then record into the ledger
  close                    fetch today's 5m bars, grade every recorded snapshot once the 15:25 bars exist, print status
  auto                     what is due now by the IST clock (used by launchd on weekdays 10:33, 11:33, 13:03, 15:40)
  status                   sessions graded of 10, coverage per snapshot against the 75-85% target, chain check
A missed tick is never back-filled (the ledger refuses). A day with no bars (holiday, feed down) records nothing."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intraday_ledger as cli
from fetch_intraday_yahoo import main as fetch_main
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.ops import intraday_ledger as il
from nifty_analyser.ops.audit import AuditLog

TARGET_SESSIONS, MIN_FRAC, RETRIES, WAIT_S = 10, 0.8, 4, 60


def last_slot_ready(b: pd.DataFrame, day: str, cut: str) -> float:
    """Share of today's names whose last bar before `cut` (the bar starting 5 minutes earlier) has arrived."""
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    today = b[t.dt.strftime("%Y-%m-%d") == day]
    if today.empty:
        return 0.0
    want = (pd.Timestamp(f"{day} {cut}", tz=IST) - pd.Timedelta(minutes=5))
    have = pd.to_datetime(today.event_time).dt.tz_convert(IST) == want
    return float(today[have].symbol.nunique() / max(today.symbol.nunique(), 1))


def status(led: AuditLog) -> dict:
    s = il.scorecard(led)
    s["target_sessions"] = TARGET_SESSIONS
    s["shakedown_complete"] = bool(s["chain_ok"] and s["sessions"] >= TARGET_SESSIONS)
    return s


def tick(snap: str, led: AuditLog, fetch=lambda: fetch_main(["--interval", "5m", "--period", "1d"]), load=cli.bars, now=None, sleep=time.sleep) -> str:
    for i in range(RETRIES):
        fetch()
        b = load()
        day = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").max()
        if last_slot_ready(b, day, snap) >= MIN_FRAC:
            e = il.record(led, day, snap, il.projections(b, day, snap), now=now)
            return f"{day} {snap}: " + (f"recorded {e['payload']['n']} names, seq {e['seq']}" if e else "already recorded")
        if i < RETRIES - 1:
            sleep(WAIT_S)
    return f"{day} {snap}: bars not ready after {RETRIES} tries, nothing recorded"


def close(led: AuditLog, fetch=lambda: fetch_main(["--interval", "5m", "--period", "1d"]), load=cli.bars, now=None) -> dict:
    fetch()
    b = load()
    day = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").max()
    il.grade(led, b, day, now=now)
    return status(led)


def which(now: pd.Timestamp) -> str | None:
    """What the scheduler should do at wall-clock `now` (IST): a tick for the latest snapshot at least 3 minutes old, `close` from 15:35, else nothing."""
    m = now.hour * 60 + now.minute
    if m >= 15 * 60 + 35:
        return "close"
    due = [s for s in il.SNAPSHOTS if m >= int(s[:2]) * 60 + int(s[3:]) + 3]
    return f"tick {due[-1]}" if due else None


def main(argv: list[str]) -> int:
    led = AuditLog(cli.LEDGER)
    cmd = argv[0] if argv else "status"
    if cmd == "tick" and len(argv) == 2 and argv[1] in il.SNAPSHOTS:
        print(tick(argv[1], led))
    elif cmd == "close":
        print(json.dumps(close(led), indent=1))
    elif cmd == "auto":
        now = pd.Timestamp.now(tz=IST)
        todo = which(now) if now.weekday() < 5 else None
        print(f"{now:%F %H:%M} auto: {todo or 'nothing due'}")
        return main(todo.split()) if todo else 0
    elif cmd == "status":
        print(json.dumps(status(led), indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
