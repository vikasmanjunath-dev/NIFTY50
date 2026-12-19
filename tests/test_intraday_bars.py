import pandas as pd

from nifty_analyser.data import intraday_bars as ib


def test_full_day_has_the_planned_bar_counts():
    assert [ib.expected_bars(i) for i in ("1m", "3m", "5m", "15m")] == [375, 125, 75, 25]
    assert ib.slots("5m")[0] == "09:15" and ib.slots("5m")[-1] == "15:25" and ib.slots("15m")[-1] == "15:15"


def test_a_special_session_changes_the_expected_count():
    special = {"2026-11-08": ("18:15", "19:15")}   # Muhurat style hour
    assert ib.session_hours("2026-11-08", special) == ("18:15", "19:15") and ib.session_hours("2026-11-09", special) == ("09:15", "15:30")
    assert ib.expected_bars("5m", "18:15", "19:15") == 12


def _minute_bars():
    t = pd.date_range("2026-12-01 09:15", periods=375, freq="min", tz=ib.IST)
    return pd.DataFrame({"symbol": "AAA", "event_time": t, "open": range(375), "high": [i + 2 for i in range(375)],
                         "low": [i - 1 for i in range(375)], "close": [i + 1 for i in range(375)], "volume": 10})


def test_three_minute_bars_come_from_one_minute_bars():
    m1 = _minute_bars()
    m3 = ib.resample(m1, "3m")
    assert len(m3) == 125 and m3.event_time.iloc[1].strftime("%H:%M") == "09:18"
    first = m3.iloc[0]
    assert (first.open, first.close, first.high, first.low, first.volume) == (0, 3, 4, -1, 30)
    assert len(ib.resample(m1, "15m")) == 25 and ib.resample(m1, "5m").volume.sum() == m1.volume.sum()


def test_missing_minutes_are_not_invented_and_completeness_counts_them():
    m1 = _minute_bars().drop(range(3, 6))   # the whole 09:18 bucket is absent
    m3 = ib.resample(m1, "3m")
    assert len(m3) == 124 and "09:18" not in set(ib.slot_of(m3.event_time))
    c = ib.completeness(m3, "3m")
    assert c.bars.iloc[0] == 124 and round(c.share.iloc[0], 3) == round(124 / 125, 3)


def test_slot_presence_shows_thin_closing_slots():
    a, b = _minute_bars(), _minute_bars().assign(symbol="BBB")
    b = b[b.event_time.dt.strftime("%H:%M") != "15:29"]
    p = ib.slot_presence(pd.concat([a, b]))
    assert p["09:15"] == 1.0 and p["15:29"] == 0.5


def test_closing_complete_flags_days_with_a_missing_closing_slot():
    full = _minute_bars()
    five = ib.resample(full, "5m")
    gap = five[five.event_time.dt.strftime("%H:%M") != "15:20"].assign(symbol="BBB")
    flags = ib.closing_complete(pd.concat([five, gap])).set_index("symbol").closing_complete
    assert bool(flags["AAA"]) is True and bool(flags["BBB"]) is False


def _min_bars(symbol, day, start, n, price=100.0, volume=10):
    t = pd.date_range(f"{day} {start}", periods=n, freq="min", tz="Asia/Kolkata")
    return pd.DataFrame({"symbol": symbol, "event_time": t, "open": price, "high": price + 1, "low": price - 1, "close": price + 0.5, "volume": volume})


def test_an_open_bar_never_appears():
    from nifty_analyser.data.intraday_bars import aggregate
    bars = _min_bars("AAA", "2026-12-14", "09:15", 12)            # 09:15 to 09:26
    now = pd.Timestamp("2026-12-14 09:26:30", tz="Asia/Kolkata")  # the 09:25 five-minute bar is still open
    out = aggregate(bars, "5m", now=now)
    assert [t.strftime("%H:%M") for t in out.event_time] == ["09:15", "09:20"]
    out3 = aggregate(bars, "3m", now=now)   # the 09:24 bar ends 09:27, after now, so it is open
    assert [t.strftime("%H:%M") for t in out3.event_time] == ["09:15", "09:18", "09:21"]


def test_aggregate_values_match_a_hand_calculation():
    from nifty_analyser.data.intraday_bars import aggregate
    t = pd.date_range("2026-12-14 09:15", periods=5, freq="min", tz="Asia/Kolkata")
    bars = pd.DataFrame({"symbol": "AAA", "event_time": t, "open": [10, 11, 12, 11, 13], "high": [11, 12, 14, 12, 15],
                         "low": [9, 10, 11, 10, 12], "close": [11, 12, 11, 13, 14], "volume": [1, 2, 3, 4, 5]})
    row = aggregate(bars, "5m").iloc[0]
    assert (row.open, row.high, row.low, row.close, row.volume) == (10, 15, 9, 14, 15)


def test_split_adjustment_scales_earlier_days_only_and_keeps_traded_value():
    from nifty_analyser.data.intraday_bars import aggregate
    before = _min_bars("AAA", "2026-12-10", "09:15", 5, price=200.0, volume=10)
    after = _min_bars("AAA", "2026-12-14", "09:15", 5, price=100.0, volume=20)
    other = _min_bars("BBB", "2026-12-10", "09:15", 5, price=50.0, volume=7)
    table = pd.DataFrame({"symbol": ["AAA"], "ex_date": [pd.Timestamp("2026-12-14")], "factor": [0.5]})   # 1:2 split
    out = aggregate(pd.concat([before, after, other]), "5m", table=table)
    a = out[out.symbol == "AAA"].sort_values("event_time")
    assert list(a.open) == [100.0, 100.0] and list(a.volume) == [100.0, 100.0]   # 200*0.5, 50/0.5 ; the ex-date bar is untouched
    assert out[out.symbol == "BBB"].iloc[0].open == 50.0
    assert a.iloc[0].close * a.iloc[0].volume == 200.5 * 50   # value traded before the split is unchanged


def test_two_later_actions_multiply():
    from nifty_analyser.data.intraday_bars import adjust_for_actions
    bars = _min_bars("AAA", "2026-12-01", "09:15", 1, price=400.0, volume=10)
    table = pd.DataFrame({"symbol": ["AAA", "AAA"], "ex_date": pd.to_datetime(["2026-12-05", "2026-12-09"]), "factor": [0.5, 0.5]})
    out = adjust_for_actions(bars, table)
    assert out.open.iloc[0] == 100.0 and out.volume.iloc[0] == 40.0
