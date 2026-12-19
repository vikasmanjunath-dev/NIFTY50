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
