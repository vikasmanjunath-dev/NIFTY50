import pandas as pd

from nifty_analyser.data.universe500 import LISTS, limit_day, liquid_universe, members


def test_members_use_the_list_in_force_on_the_date(tmp_path):
    for day, symbol in (("2026-01-01", "OLD"), ("2026-06-01", "NEW")):
        (tmp_path / day).mkdir()
        for i, name in enumerate(LISTS):
            (tmp_path / day / f"{name}.csv").write_text(f"Company Name,Industry,Symbol,Series,ISIN Code\nX,Power,{symbol}{i},EQ,IN{i}\n")
    assert list(members(tmp_path, "2026-03-01").symbol) == ["OLD0", "OLD1", "OLD2"]
    assert list(members(tmp_path).segment) == ["large", "mid", "small"] and members(tmp_path).symbol.iloc[0] == "NEW0"


def test_a_name_that_later_vanishes_stays_in_its_past_universe():
    days = pd.date_range("2026-01-01", periods=10, freq="B")
    bars = pd.DataFrame([{"symbol": s, "event_time": d, "turnover_lacs": v}
                         for s, v, n in (("GONE", 300, 6), ("BIG", 200, 10), ("SMALL", 100, 10)) for d in days[:n]])
    u = liquid_universe(bars, top=2, window=3, min_days=2)
    assert u.loc[days[5], ["GONE", "BIG"]].all() and not u.loc[days[5], "SMALL"]
    assert u.loc[days[9], "SMALL"] and not u.loc[days[9], "GONE"]
    assert not u.iloc[0].any()   # nothing is known before the first sessions


def test_limit_days_need_both_the_band_and_a_pinned_close():
    bars = pd.DataFrame({"prev_close": [100, 100, 100], "close": [105, 105, 103], "high": [105, 107, 103], "low": [101, 101, 100]})
    assert limit_day(bars).tolist() == [True, False, False]
