import pytest

from nifty_analyser.features import intraday_costs as ic
import numpy as np

from nifty_analyser.features import intraday_costs as c


def test_round_trip_one_matches_a_hand_calculation():
    # buy 100 @ 500 = 50,000; sell 100 @ 505 = 50,500
    r = c.round_trip(500, 505, 100)
    assert (r["brokerage"], r["stt"], r["exchange"], r["sebi"], r["stamp"], r["gst"]) == (30.15, 12.63, 3.09, 0.10, 1.50, 6.00)
    assert r["total"] == 53.47 and r["gross"] == 500.0 and r["net"] == 446.53


def test_round_trip_two_hits_the_brokerage_cap():
    # buy and sell 1,000 @ 1,000 = 1,000,000 each: 0.03% would be 300, capped at 20 per order
    r = c.round_trip(1000, 1000, 1000)
    assert (r["brokerage"], r["stt"], r["exchange"], r["sebi"], r["stamp"], r["gst"]) == (40.0, 250.0, 61.40, 2.0, 30.0, 18.61)
    assert r["total"] == 402.01 and r["net"] == -402.01


def test_round_trip_three_small_losing_trade_rounds_to_the_paisa():
    # buy 10 @ 100 = 1,000; sell 10 @ 99 = 990
    r = c.round_trip(100, 99, 10)
    assert (r["brokerage"], r["stt"], r["exchange"], r["sebi"], r["stamp"], r["gst"]) == (0.60, 0.25, 0.06, 0.0, 0.03, 0.12)
    assert r["total"] == 1.06 and r["net"] == -11.06


def test_short_pays_stt_on_the_entry_leg_and_stamp_on_the_exit_leg():
    long_ = c.round_trip(500, 495, 100, "long")
    short = c.round_trip(500, 495, 100, "short")
    assert short["gross"] == 500.0 and long_["gross"] == -500.0
    assert short["stt"] == c.charges(49500, 50000)["stt"] and short["stamp"] == c.charges(49500, 50000)["stamp"]


def test_breakeven_move_is_where_net_crosses_zero():
    p = c.breakeven_pct(500, 100)
    assert 0 < p < 0.002                                                # about 0.1% on this size
    assert c.round_trip(500, 500 * (1 + p), 100)["net"] >= 0 > c.round_trip(500, 500 * (1 + p * 0.9), 100)["net"]


def test_table_carries_its_source_and_date():
    assert c.CHARGES[-1]["as_of"] == "2026-12-20" and c.CHARGES[-1]["source"].startswith("https://")


def test_corwin_schultz_is_zero_for_flat_bars_and_grows_with_range():
    assert c.corwin_schultz([100, 100, 100], [100, 100, 100]) == 0.0
    narrow = c.corwin_schultz([100.2, 100.3, 100.2], [99.9, 100.0, 99.9])
    wide = c.corwin_schultz([101.5, 101.8, 101.5], [98.9, 99.2, 98.9])
    assert wide > narrow >= 0


def test_impact_grows_with_the_square_root_of_size():
    one = c.impact_bps(0.02, 1e6, 1e9)
    assert np.isclose(c.impact_bps(0.02, 4e6, 1e9), 2 * one) and np.isclose(one, 0.5 * 0.02 * np.sqrt(1e6 / 1e9) * 1e4)


def test_the_rate_in_force_on_the_trade_day_is_used():
    old, new = dict(ic.CHARGES[-1], **{"from": "2020-01-01", "stt_sell_pct": "0.001"}), dict(ic.CHARGES[-1], **{"from": "2026-01-01"})
    a = ic.round_trip(100, 101, 100, table=[old, new], day="2024-06-03")
    b = ic.round_trip(100, 101, 100, table=[old, new], day="2026-06-03")
    assert a["stt"] == 10.1 and b["stt"] == 2.53 and a["net"] < b["net"]
    assert ic.table_for([old, new], "2019-01-01") is old and ic.table_for([old, new]) is new
    assert ic.rates_assumed("2019-01-01", [old, new]) and not ic.rates_assumed("2024-06-03", [old, new]) and ic.rates_assumed("2024-06-03")


def test_one_order_split_in_two_pays_one_capped_brokerage():
    whole = ic.round_trip(1000, 1000, 200)                                     # Rs 2 lakh per leg: capped at Rs 20 each
    halves = [ic.round_trip(1000, 1000, 100, entry_order_value=200000, exit_order_value=200000) for _ in range(2)]
    assert whole["brokerage"] == 40.0 and sum(h["brokerage"] for h in halves) == 40.0


@pytest.mark.parametrize("kw", [dict(entry=100, exit_=101, qty=1, side="Long"), dict(entry=100, exit_=101, qty=0), dict(entry=-1, exit_=101, qty=1),
                                dict(entry=100, exit_=float("inf"), qty=1)])
def test_bad_round_trips_are_refused(kw):
    with pytest.raises(ValueError):
        ic.round_trip(**kw)


def test_estimates_refuse_or_return_nan_instead_of_dividing_by_zero():
    assert ic.corwin_schultz([101], [99]) != ic.corwin_schultz([101], [99])    # NaN
    for bad in (lambda: ic.corwin_schultz([101, 101], [99, 0]), lambda: ic.impact_bps(0.02, 1e5, 0), lambda: ic.charges(-1, 1)):
        with pytest.raises(ValueError):
            bad()
