import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import intraday_shakedown as sd
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.ops.audit import AuditLog
from tests.test_intraday_ledger import DAY, world


def upto(b, hhmm):
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    today = t.dt.strftime("%Y-%m-%d") == DAY
    return b[~today | (t.dt.strftime("%H:%M") <= hhmm)]


def test_schedule_by_the_ist_clock():
    f = lambda hm: sd.which(pd.Timestamp(f"{DAY} {hm}", tz=IST))
    assert [f(x) for x in ("10:32", "10:33", "11:32", "11:33", "13:02", "13:03", "15:34", "15:35", "20:00")] == \
        [None, "tick 10:30", "tick 10:30", "tick 11:30", "tick 11:30", "tick 13:00", "tick 13:00", "close", "close"]


def test_ready_counts_only_the_bar_before_the_cut():
    b = world()
    assert sd.last_slot_ready(upto(b, "10:25"), DAY, "10:30") == 1.0
    assert sd.last_slot_ready(upto(b, "10:20"), DAY, "10:30") == 0.0
    assert sd.last_slot_ready(upto(b, "10:25"), DAY, "11:30") == 0.0


def test_tick_retries_then_records_once_and_never_on_missing_bars(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    sleeps, calls = [], []
    now = pd.Timestamp(f"{DAY} 10:33", tz=IST)
    out = sd.tick("10:30", led, fetch=lambda: calls.append(1), load=lambda: upto(b, "10:20"), now=now, sleep=sleeps.append)
    assert "not ready" in out and len(calls) == sd.RETRIES and len(sleeps) == sd.RETRIES - 1 and not led.read()
    assert "recorded 30 names" in sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(b, "10:25"), now=now)
    assert "already recorded" in sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(b, "10:25"), now=now)
    assert len(led.read()) == 1 and led.verify()[0]


def test_close_grades_once_and_status_counts_sessions(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    for s, t in (("10:30", "10:25"), ("11:30", "11:25"), ("13:00", "12:55")):
        sd.tick(s, led, fetch=lambda: None, load=lambda t=t: upto(b, t), now=pd.Timestamp(f"{DAY} {s}", tz=IST) + pd.Timedelta(minutes=3))
    early = sd.close(led, fetch=lambda: None, load=lambda: upto(b, "13:00"), now=pd.Timestamp(f"{DAY} 15:40", tz=IST))
    assert early["graded"] == 0
    st = sd.close(led, fetch=lambda: None, load=lambda: b, now=pd.Timestamp(f"{DAY} 15:40", tz=IST))
    assert (st["sessions"], st["graded"], st["chain_ok"], st["shakedown_complete"]) == (1, 3, True, False)
    assert sd.close(led, fetch=lambda: None, load=lambda: b, now=pd.Timestamp(f"{DAY} 15:41", tz=IST))["graded"] == 3


def test_retry_runs_do_nothing_once_the_step_is_done(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    assert not sd.already_done(led, "tick 10:30", DAY) and sd.already_done(led, "close", DAY)   # nothing recorded: nothing to grade
    sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(b, "10:25"), now=pd.Timestamp(f"{DAY} 10:33", tz=IST))
    assert sd.already_done(led, "tick 10:30", DAY) and not sd.already_done(led, "tick 11:30", DAY) and not sd.already_done(led, "close", DAY)
    sd.close(led, fetch=lambda: None, load=lambda: b, now=pd.Timestamp(f"{DAY} 15:40", tz=IST))
    assert sd.already_done(led, "close", DAY) and not sd.already_done(led, "tick 10:30", "2099-01-01")
