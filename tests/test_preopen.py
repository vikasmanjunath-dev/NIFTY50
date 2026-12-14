import json

import pandas as pd
import pytest

from nifty_analyser.ops.preopen import build, gap_history, keep_awake, retry

ist = lambda s: pd.Timestamp(s, tz="Asia/Kolkata")


def data():
    days = pd.date_range("2026-01-01", periods=80, freq="B", tz="Asia/Kolkata")
    spx = pd.DataFrame({"available_time": days + pd.Timedelta("1 day 02:30:00"), "close": [100.0, 102.0] * 40})  # next morning IST
    opens = [100.0, 103.0] * 40  # gaps of 3% every other day against a flat 100 close
    bars = pd.DataFrame({"instrument_id": "NSE:INFY", "event_time": days, "open": opens, "close": 100.0})
    return days, spx, bars


def test_only_us_sessions_published_before_the_open_are_used():
    days, spx, bars = data()
    history = gap_history(bars, spx)
    row = history[history.event_time == days[10]].iloc[0]
    expected = spx.close.iloc[9] / spx.close.iloc[8] - 1  # the US session published the morning of day 10
    assert row.us_move == expected


def test_list_flags_results_and_past_gaps_and_ignores_the_future():
    days, spx, bars = data()
    day = days[60]
    meetings = pd.DataFrame({"instrument_id": ["NSE:TCS", "NSE:INFY"], "meeting_date": [day, day], "is_results": True,
                             "available_time": [day - pd.Timedelta("5 days"), day + pd.Timedelta("12 hours")]})  # INFY's not yet published
    as_of = day + pd.Timedelta("08:30:00")
    out = build(gap_history(bars, spx), spx, meetings, {"NSE:INFY": {"low": 0.01, "high": 0.03}}, ["NSE:INFY", "NSE:TCS"], as_of, min_days=10)
    assert out["us_big"] and [r["id"] for r in out["rows"]] == ["NSE:TCS", "NSE:INFY"] and out["rows"][0]["results_today"]
    infy = out["rows"][1]
    assert not infy["results_today"] and infy["range_high"] == 0.03 and infy["days"] < 61 and 0 < infy["big_gap_share"] < 1
    changed = bars.copy()
    changed.loc[changed.event_time >= day, "open"] = 500.0  # today and later must not matter
    again = build(gap_history(changed, spx), spx, meetings, {"NSE:INFY": {"low": 0.01, "high": 0.03}}, ["NSE:INFY", "NSE:TCS"], as_of, min_days=10)
    assert again == out
    assert build(gap_history(bars, spx), spx.iloc[:0], meetings, {}, ["NSE:INFY"], as_of) is None


def test_a_failed_us_download_is_retried():
    calls, waits = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("no data")
        return "ok"

    assert retry(flaky, sleep=waits.append) == "ok" and waits == [240, 240]
    with pytest.raises(RuntimeError):
        retry(lambda: (_ for _ in ()).throw(RuntimeError("down")), sleep=waits.append)


def test_the_mac_is_kept_awake_while_the_pre_open_list_is_built():
    calls = []
    keep_awake(1234, which=lambda name: "/usr/bin/caffeinate", run=calls.append)
    assert calls == [["/usr/bin/caffeinate", "-i", "-w", "1234"]]
    keep_awake(1234, which=lambda name: None, run=calls.append)   # not a Mac: nothing to do
    assert len(calls) == 1
