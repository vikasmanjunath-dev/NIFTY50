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
