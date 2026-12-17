import numpy as np
import pandas as pd
import pytest

from nifty_analyser.features.daily_move import breadth, measures


def frame():
    days = pd.date_range("2025-01-01", periods=30, freq="B", tz="Asia/Kolkata")
    rows = []
    for sym, sector, base in (("A", "Power", 100.0), ("B", "Power", 50.0), ("C", "IT", 200.0)):
        close = base
        for i, d in enumerate(days):
            prev, close = close, close * (1.02 if (sym == "A" and i == 29) else 1.0 + 0.001 * (i % 3))
            rows.append(dict(symbol=sym, sector=sector, segment="large", event_time=d, in_universe=True, open=prev * 1.01, high=close * 1.02,
                             low=prev * 0.98, close=close, vwap=close * 0.99, volume=1000.0 * (3 if i == 29 else 1), trades=100.0 * (2 if i == 29 else 1),
                             delivery_pct=40.0 + (20 if i == 29 else 0)))
    return pd.DataFrame(rows)


def test_parts_add_to_the_return_and_match_a_hand_calculation():
    m = measures(frame())
    last = m[m.event_time == m.event_time.max()].set_index("symbol")
    assert (last.market_part + last.sector_part + last.own_part - last.ret).abs().max() < 1e-12
    r = last.ret
    assert last.market_part.iloc[0] == pytest.approx(r.mean())
    assert last.loc["C", "sector_part"] == pytest.approx(r["C"] - r.mean())          # alone in its sector
    assert last.loc["A", "sector_part"] == pytest.approx((r["A"] + r["B"]) / 2 - r.mean())


def test_measures_use_only_earlier_days_for_their_baselines():
    m = measures(frame())
    a = m[(m.symbol == "A") & (m.event_time == m.event_time.max())].iloc[0]
    assert a.rel_volume == pytest.approx(3.0) and a.rel_trades == pytest.approx(2.0)      # median of the 20 days before is 1000 and 100
    assert a.delivery_vs_usual == pytest.approx(20.0) and a.close_vs_vwap == pytest.approx(1 / 0.99 - 1)
    assert a.gap == pytest.approx(0.01)
    changed = frame()
    changed.loc[(changed.symbol == "A") & (changed.event_time == changed.event_time.max()), "volume"] = 10 ** 9
    assert measures(changed).query("symbol == 'A'").rel_volume.iloc[-2] == m.query("symbol == 'A'").rel_volume.iloc[-2]


def test_breadth_counts_match_a_recount():
    m = measures(frame())
    b = breadth(m)
    last = b[b.event_time == b.event_time.max()].iloc[0]
    day = m[m.event_time == m.event_time.max()]
    assert last.stocks == 3 and last.up == (day.ret > 0).sum() and last.down == (day.ret < 0).sum()
