import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_pattern_research as r


def test_windows_follow_the_rule_and_drop_the_last_five_sessions_before_each_boundary():
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2024-12-01", "2025-12-05")]
    w = r.window_days(days)
    assert max(w["fit"]) == "2024-12-24" and min(w["confirm"]) == "2025-01-02" and max(w["confirm"]) == "2025-11-06" and min(w["holdout"]) == "2025-11-14"   # five sessions dropped before each boundary
    assert not (w["fit"] & w["confirm"]) and not (w["confirm"] & w["holdout"])


def test_a_split_day_and_the_day_after_are_dropped_with_a_count():
    rows = []
    for s, split in (("AAA", True), ("BBB", False)):
        px = 100.0
        for d in pd.bdate_range("2026-03-02", periods=4):
            if split and d == pd.Timestamp("2026-03-04"):
                px = 20.0                                     # 5:1 split seen as an 80% overnight drop
            t = pd.Timestamp(f"{d:%Y-%m-%d} 09:15", tz="Asia/Kolkata")
            rows.append((s, t, px, px * 1.001, px * 0.999, px, 10))
    b = pd.DataFrame(rows, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"])
    kept, info = r.drop_split_days(b)
    assert info["gap_days"] == 1 and info["stock_days_dropped"] == 2 and info["symbols"] == ["AAA"]
    assert len(kept[kept.symbol == "AAA"]) == 2 and len(kept[kept.symbol == "BBB"]) == 4


def test_holm_stops_at_the_first_failure():
    assert list(r.holm([0.001, 0.02, 0.2])) == [True, True, False]        # 0.001 <= 0.05/3, then 0.02 <= 0.05/2, then 0.2 > 0.05
    assert list(r.holm([0.001, 0.03, 0.04])) == [True, False, False]
    assert r.holm([]).size == 0


def _frame(n_days=120, stocks=35, seed=0, edge=0.0):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(stocks):
        for d in range(n_days):
            rows.append((f"S{s}", f"d{d:03d}", d, 0, "nifty50", rng.normal(edge, 0.004)))
    prep = pd.DataFrame(rows, columns=["symbol", "day", "dcode", "bucket", "segment", "r"])
    prep["usable"] = True
    flags = pd.DataFrame({"doji": True}, index=prep.index)
    return prep, flags


def test_net_test_finds_a_planted_edge_and_not_a_null():
    cost = pd.Series(0.0005, index=[f"S{s}" for s in range(35)])
    cell = {"bucket": "09:15-10:00", "segment": "nifty50", "pattern": "doji", "favoured": "long"}
    prep, flags = _frame(edge=0.003)
    days = set(prep.day)
    good = r.net_test(prep, flags, cost, cell, days, n_boot=200)
    assert good["eligible"] and good["ci95_bps"][0] > 0 and good["p_one_sided"] < 1e-6
    prep, flags = _frame(edge=0.0, seed=3)
    null = r.net_test(prep, flags, cost, cell, set(prep.day), n_boot=200)
    assert null["net_mean_bps"] < 0 and null["ci95_bps"][1] < 0 + 1 and null["p_one_sided"] > 0.5      # a null loses the cost
    short = r.net_test(prep, flags, cost, {**cell, "favoured": "short"}, set(prep.day), n_boot=200)
    assert short["eligible"]


def test_a_cell_with_too_few_stocks_is_not_eligible():
    prep, flags = _frame(stocks=10)
    cost = pd.Series(0.0005, index=[f"S{s}" for s in range(10)])
    out = r.net_test(prep, flags, cost, {"bucket": "09:15-10:00", "segment": "nifty50", "pattern": "doji", "favoured": "long"}, set(prep.day), n_boot=100)
    assert out["n"] >= 100 and out["stocks"] == 10 and not out["eligible"]
