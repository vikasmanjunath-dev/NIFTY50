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


def test_a_holiday_or_lagging_feed_records_nothing_and_does_not_crash(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    later = pd.Timestamp(f"{DAY} 10:33", tz=IST) + pd.Timedelta(days=1)         # the newest stored session is yesterday's
    out = sd.tick("10:30", led, fetch=lambda: None, load=lambda: b, now=later, sleep=lambda s: None)
    assert "nothing recorded" in out and out.startswith(later.strftime("%Y-%m-%d")) and not led.read()


def test_a_failed_fetch_is_retried_not_raised(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()

    def boom():
        raise OSError("unable to open database file")
    now = pd.Timestamp(f"{DAY} 10:33", tz=IST)
    assert "recorded 30 names" in sd.tick("10:30", led, fetch=boom, load=lambda: upto(b, "10:25"), now=now, sleep=lambda s: None)
    assert sd.close(led, fetch=boom, load=lambda: b, now=pd.Timestamp(f"{DAY} 15:40", tz=IST))["graded"] == 1


def test_a_close_missed_while_asleep_is_caught_up_on_a_later_day(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(b, "10:25"), now=pd.Timestamp(f"{DAY} 10:33", tz=IST))
    later = pd.Timestamp(f"{DAY} 15:40", tz=IST) + pd.Timedelta(days=1)
    assert not sd.already_done(led, "close", later.strftime("%Y-%m-%d"))          # yesterday is still ungraded
    st = sd.close(led, fetch=lambda: None, load=lambda: b, now=later)
    assert st["graded"] == 1 and sd.ungraded_days(led) == []


def test_status_names_the_snapshots_that_were_never_recorded(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    sd.tick("11:30", led, fetch=lambda: None, load=lambda: upto(b, "11:25"), now=pd.Timestamp(f"{DAY} 11:33", tz=IST))
    st = sd.status(led, days=[DAY], now=pd.Timestamp(f"{DAY} 16:00", tz=IST))
    assert st["missed"] == [f"{DAY} 10:30", f"{DAY} 13:00"] and st["max_record_delay_min"] is not None
    assert sd.status(led, days=[DAY], now=pd.Timestamp(f"{DAY} 11:40", tz=IST))["missed"] == [f"{DAY} 10:30"]   # 13:00 is not due yet


def test_a_partial_download_is_not_counted_as_ready(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    today = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d") == DAY
    few = b[~today | b.symbol.isin(sorted(b.symbol.unique())[:3])]
    assert sd.last_slot_ready(upto(few, "10:25"), DAY, "10:30") < 0.2
    out = sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(few, "10:25"), now=pd.Timestamp(f"{DAY} 10:33", tz=IST), sleep=lambda s: None)
    assert "not ready" in out and not led.read()


def test_the_state_table_is_rebuilt_after_a_tick_and_a_failure_never_raises(tmp_path, monkeypatch):
    calls = []
    sd.refresh_states(run=lambda cmd, **kw: calls.append(cmd))
    assert calls[0][1].endswith("snapshot_states.py")

    def boom(*a, **kw):
        raise OSError("no space")
    sd.refresh_states(run=boom)                     # printed, not raised
    monkeypatch.setattr(sd.cli, "LEDGER", tmp_path / "l.jsonl")
    order = []
    monkeypatch.setattr(sd, "tick", lambda s, led: order.append("tick") or "ok")
    monkeypatch.setattr(sd, "refresh_states", lambda: order.append("states"))
    monkeypatch.setattr(sd, "keep_awake", lambda pid: None)
    monkeypatch.setattr(sd.resource, "setrlimit", lambda *a: None)
    assert sd.main(["tick", "10:30"]) == 0 and order == ["tick", "states"]


def test_a_split_name_is_left_out_of_the_recorded_projections(tmp_path):
    led, b = AuditLog(tmp_path / "l.jsonl"), world()
    name = sorted(b.symbol.unique())[0]
    split = pd.DataFrame({"symbol": [name], "ex_date": [pd.Timestamp(DAY)], "factor": [0.5]})
    out = sd.tick("10:30", led, fetch=lambda: None, load=lambda: upto(b, "10:25"), now=pd.Timestamp(f"{DAY} 10:33", tz=IST), actions=split)
    assert "recorded 29 names" in out and name not in [r[0] for r in led.read()[0]["payload"]["rows"]]


def test_readiness_is_not_measured_against_a_partial_previous_day():
    b = world()
    day = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    few, prev = sorted(b.symbol.unique())[:3], day[day < DAY].max()
    partial = b[~((day == prev) | (day == DAY)) | b.symbol.isin(few)].reset_index(drop=True)     # yesterday and today both carry 3 of 30 names
    assert sd.last_slot_ready(upto(partial, "10:25"), DAY, "10:30") < 0.2
