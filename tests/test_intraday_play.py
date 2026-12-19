import numpy as np
import pandas as pd

from nifty_analyser.features import intraday_play as pl


def _snap():
    rows = [("A", "Banks", 0.010), ("B", "Banks", 0.012), ("C", "Banks", 0.011), ("D", "IT", -0.010), ("E", "IT", -0.012), ("F", "IT", -0.011),
            ("G", "Solo", 0.050), ("H", "Metals", 0.000), ("I", "Metals", 0.001), ("J", "Metals", -0.001)]
    return pd.DataFrame(rows, columns=["symbol", "sector", "ret"])


def test_the_parts_add_up_to_the_return_for_every_stock():
    d = pl.decompose(_snap())
    assert np.allclose(d.ret, d.market + d.sector_part + d.own, atol=1e-12)
    assert d.market.nunique() == 1 and abs(d.market.iloc[0] - 0.0005) < 1e-12   # median of the ten returns


def test_hand_checked_sector_part_and_tiny_sector_rule():
    d = pl.decompose(_snap()).set_index("symbol")
    assert abs(d.loc["A", "sector_part"] - (0.011 - 0.0005)) < 1e-12 and abs(d.loc["A", "own"] - (0.010 - 0.0005 - 0.0105)) < 1e-12
    assert d.loc["G", "sector_part"] == 0.0 and abs(d.loc["G", "own"] - (0.05 - 0.0005)) < 1e-12   # one-name sector gets no sector part


def test_leaders_laggards_and_in_play_use_the_own_move_and_volume():
    s = _snap().assign(volume_z=[0, 0, 0, 0, 0, 0, 0, 5.0, 0, 0])
    r = pl.in_play(s, top=2)
    assert r["leaders"][0]["symbol"] == "G" and len(r["leaders"]) == 2 and r["laggards"][0]["own"] <= r["laggards"][1]["own"]
    assert {x["symbol"] for x in r["in_play"]} >= {"G", "H"}   # G by its move, H by volume
