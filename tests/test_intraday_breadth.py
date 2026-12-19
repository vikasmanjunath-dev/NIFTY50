import pandas as pd
import pytest

from nifty_analyser.features import intraday_breadth as br


def _snap():
    rows = [("A", "large", 102, 100, 101, 102, 99, 102, 101), ("B", "large", 98, 100, 99, 103, 98, 99, 98), ("C", "mid", 100, 100, 101, 101, 99, 100, 99.5),
            ("D", "mid", None, 50, None, 51, 49, None, None), ("E", "small", 55, 50, 54, 55, 49, 55, 54)]
    return pd.DataFrame(rows, columns=br.NEED)


def test_manual_count_on_one_snapshot():
    b = br.breadth(_snap())
    assert b["all"] == {"names": 5, "missing": 1, "advancers": 2, "decliners": 1, "unchanged": 1, "above_vwap_share": 0.5, "new_day_highs": 2, "new_day_lows": 1,
                        "dispersion_pct": b["all"]["dispersion_pct"], "median_return_pct": 1.0}
    assert abs(b["all"]["dispersion_pct"] - 5.26) < 0.01 and b["large"]["advancers"] == 1 and b["mid"]["missing"] == 1 and b["small"]["advancers"] == 1


def test_missing_columns_are_rejected():
    with pytest.raises(ValueError):
        br.breadth(_snap().drop(columns=["vwap"]))


def test_two_more_hand_counted_snapshots():
    a = pd.DataFrame([("A", "large", 101, 100, 100, 101, 100, 101, 100.5)], columns=br.NEED)   # one name up 1%, above VWAP, at its day high
    r = br.breadth(a)["all"]
    assert (r["advancers"], r["above_vwap_share"], r["new_day_highs"], r["new_day_lows"], r["dispersion_pct"]) == (1, 1.0, 1, 0, None)
    b = pd.DataFrame([("A", "mid", 99, 100, 100, 101, 99, 100, 99), ("B", "mid", 99, 100, 100, 101, 98, 100, 98)], columns=br.NEED)   # both down 1%
    r = br.breadth(b)["all"]
    assert (r["decliners"], r["advancers"], r["above_vwap_share"], r["new_day_lows"], r["dispersion_pct"]) == (2, 0, 0.0, 2, 0.0)
