import pandas as pd
import pytest

from nifty_analyser.data.adjust import adjust, factor, factors, rename


@pytest.mark.parametrize("subject, expected", [
    ("Bonus 1:1", 0.5), ("Bonus 1:2", 2 / 3),
    ("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share", 0.1),
    ("Bonus 4:1/Face Value Split From Rs 2/- To Re 1/-", 0.1),
    ("Face Value Split From Rs.10/- To Rs.2/-", 0.2),
    ("Consolidation Of Shares From Re 1 To Rs 10", 10.0),
    ("Interim Dividend - Rs 5 Per Share", None), ("Demerger", None), ("Bonus Debentures 1:1", None)])
def test_factor(subject, expected):
    assert factor(subject) == (None if expected is None else pytest.approx(expected))


def test_history_before_a_bonus_is_scaled_and_unexplained_jumps_are_flagged():
    days = pd.date_range("2024-10-24", periods=4, freq="B", tz="Asia/Kolkata")
    bars = pd.DataFrame({"symbol": "R", "event_time": days, "open": 0.0, "high": 0.0, "low": 0.0,
                         "close": [2600, 2656, 1334, 800], "prev_close": [2590, 2600, 2656, 1334], "vwap": 0.0,
                         "volume": [10, 10, 20, 20], "delivery_qty": [5, 5, 10, 10]})
    table = factors([{"symbol": "R", "subject": "Bonus 1:1", "exDate": "28-Oct-2024"}])
    out = adjust(bars, table)
    assert out.close.tolist() == [1300, 1328, 1334, 800] and out.volume.tolist() == [20, 20, 20, 20]
    assert out.ret.iloc[2] == pytest.approx(1334 / 1328 - 1) and out.prev_close.iloc[2] == 1328
    assert out.suspect.tolist() == [False, False, False, True]


def test_renamed_companies_keep_one_history():
    bars = pd.DataFrame({"symbol": ["OLD", "MID", "NEW", "X"]})
    assert rename(bars, {"OLD": "MID", "MID": "NEW"}).symbol.tolist() == ["NEW", "NEW", "NEW", "X"]


def test_a_split_and_a_bonus_listed_separately_on_one_day_both_count():
    records = [{"symbol": "C", "exDate": "05-Mar-2024", "subject": s} for s in
               ("Face Value Split (Sub-Division) - From Rs 2/- Per Share To Re 1/- Per Share", "Bonus 1:1", "Bonus 1:1")]
    assert factors(records).factor.tolist() == [0.25]   # the repeated record counts once


def test_a_bonus_of_preference_shares_does_not_scale_the_share_price():
    assert factor("Scheme Of Arrangement - Bonus Ncrps 4:1") is None
