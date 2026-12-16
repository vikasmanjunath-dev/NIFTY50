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
    assert out.suspect.tolist() == [False] * 4 and out.big_move.tolist() == [False, False, False, True]   # a real fall is kept


def test_renamed_companies_keep_one_history():
    bars = pd.DataFrame({"symbol": ["OLD", "MID", "NEW", "X"]})
    assert rename(bars, {"OLD": "MID", "MID": "NEW"}).symbol.tolist() == ["NEW", "NEW", "NEW", "X"]


def test_a_split_and_a_bonus_listed_separately_on_one_day_both_count():
    records = [{"symbol": "C", "exDate": "05-Mar-2024", "subject": s} for s in
               ("Face Value Split (Sub-Division) - From Rs 2/- Per Share To Re 1/- Per Share", "Bonus 1:1", "Bonus 1:1")]
    assert factors(records).factor.tolist() == [0.25]   # the repeated record counts once


def test_a_bonus_of_preference_shares_does_not_scale_the_share_price():
    assert factor("Scheme Of Arrangement - Bonus Ncrps 4:1") is None


def test_a_symbol_reused_after_a_rename_keeps_its_new_company():
    from nifty_analyser.data.adjust import rename_dated
    changes = pd.DataFrame({"old": ["OLD", "MID"], "new": ["MID", "NEW"], "effective": pd.to_datetime(["2021-01-01", "2023-01-01"])})
    bars = pd.DataFrame({"symbol": ["OLD", "OLD", "MID", "MID", "X"],
                         "event_time": pd.to_datetime(["2020-06-01", "2022-06-01", "2022-06-01", "2023-06-01", "2020-06-01"]).tz_localize("Asia/Kolkata")})
    out = rename_dated(bars, changes, "event_time")
    assert out.symbol.tolist() == ["NEW", "OLD", "NEW", "MID", "X"]   # OLD after 2021 is another company; MID after 2023 too


def test_real_crashes_are_kept_but_demergers_and_one_day_spikes_are_quarantined():
    from nifty_analyser.data.adjust import events
    days = pd.date_range("2024-01-01", periods=6, freq="B", tz="Asia/Kolkata")
    close = {"CRASH": [100, 100, 60, 61, 60, 62], "DEMERGER": [100, 100, 60, 61, 60, 62], "BADTICK": [100, 100, 160, 100, 101, 100]}
    bars = pd.concat([pd.DataFrame({"symbol": s, "event_time": days, "open": c, "high": c, "low": c, "close": c, "prev_close": c, "vwap": c,
                                    "volume": 1.0, "delivery_qty": 1.0}) for s, c in close.items()], ignore_index=True)
    marked = events([{"symbol": "DEMERGER", "exDate": days[2].strftime("%d-%b-%Y"), "subject": " Demerger"}])
    out = adjust(bars, pd.DataFrame(columns=["symbol", "ex_date", "factor"]), marked)
    flag = out.assign(day=out.event_time.dt.day).set_index(["symbol", "day"])
    assert not flag.loc[("CRASH", 3), "suspect"] and flag.loc[("CRASH", 3), "big_move"]
    assert flag.loc[("DEMERGER", 3), "suspect"] and flag.loc[("BADTICK", 3), "suspect"]


def test_funds_are_recognised_by_list_isin_or_name():
    from nifty_analyser.data.universe500 import is_fund
    assert is_fund("NIFTYBEES", {"NIFTYBEES"}, {}) and is_fund("SOMEFUND", set(), {"SOMEFUND": "INF123"})
    assert is_fund("ICICIGOLD", set(), {}) and not is_fund("FCONSUMER", set(), {}) and not is_fund("TCS", set(), {"TCS": "INE467B01029"})
    assert not is_fund("GOLDENTOBC", set(), {"GOLDENTOBC": "INE999"})   # a listed company, so the name is not judged
