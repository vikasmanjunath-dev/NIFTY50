import pandas as pd

from nifty_analyser.features import intraday_spikes as sp

T = lambda hm: pd.Timestamp(f"2026-12-17 {hm}", tz="Asia/Kolkata")  # noqa: E731


def _bars():
    rows = [("A", "10:00", 100, 101, 100, 100.5, 5000), ("A", "10:05", 100.5, 103, 100, 102, 400), ("B", "10:00", 50, 50.2, 49.8, 50, 9000), ("A", "09:15", 100, 100, 99, 99, 90000)]
    return pd.DataFrame([dict(symbol=s, event_time=T(t), open=o, high=h, low=l, close=c, volume=v) for s, t, o, h, l, c, v in rows])


def _prof():
    return pd.DataFrame({"symbol": ["A", "A", "A", "B"], "slot": ["10:00", "10:05", "09:15", "10:00"], "median_volume": [1000, 1000, 1000, 1000],
                         "mad_volume": [500, 500, 500, 500], "usable": [True, True, False, True]})


def test_spike_needs_three_robust_deviations_and_a_usable_slot():
    f = sp.flags(_bars(), _prof()).set_index(["symbol", "event_time"])
    assert f.loc[("A", T("10:00")), "spike"] and abs(f.loc[("A", T("10:00")), "volume_z"] - 8.0) < 1e-9
    assert not f.loc[("A", T("10:05")), "spike"] and not f.loc[("A", T("09:15")), "spike"] and pd.isna(f.loc[("A", T("09:15")), "volume_z"])
    assert f.loc[("B", T("10:00")), "spike"]


def test_absorption_is_a_spike_with_a_small_range():
    rm = pd.DataFrame({"symbol": ["A", "B"], "slot": ["10:00", "10:00"], "median_range": [1.5, 0.1]})
    f = sp.flags(_bars(), _prof(), rm).set_index(["symbol", "event_time"])
    assert f.loc[("A", T("10:00")), "absorption"] and not f.loc[("B", T("10:00")), "absorption"]   # B's 0.4 range exceeds its 0.1 median


def test_next_bar_range_expansion_is_the_ratio_of_ranges():
    b = _bars()
    f = sp.flags(b, _prof())
    out = sp.next_bar_expansion(b, f)
    assert len(out) == 1 and abs(out.ratio.iloc[0] - 3.0) < 1e-9   # A 10:00 range 1 -> 10:05 range 3


def test_median_range_uses_only_earlier_sessions():
    b = _bars()
    old = b.assign(event_time=b.event_time - pd.Timedelta(days=1), high=b.high + 1)
    r = sp.median_range(pd.concat([old, b]), "2026-12-17")
    assert r[(r.symbol == "A") & (r.slot == "10:00")].median_range.iloc[0] == 2.0
