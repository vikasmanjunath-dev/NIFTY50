"""The three parts add to the total, for a stock and for a mix (T-278)."""
import numpy as np

from nifty_analyser.features.quant.attribution import PARTS, mix_parts, stock_parts

PARTS_OF = stock_parts({"A": 0.03, "B": 0.01, "C": -0.02, "D": 0.01}, {"A": 1.0, "B": 0.5, "C": 1.5}, {"A": "IT", "B": "IT", "C": "Auto"}, 0.01)


def test_by_hand():
    a = PARTS_OF["A"]
    assert np.isclose(a["market"], 0.01) and np.isclose(a["sector"], 0.005) and np.isclose(a["own"], 0.015)
    assert PARTS_OF["C"]["sector"] == 0.0 and "D" not in PARTS_OF          # alone in its sector; no beta


def test_parts_add_up():
    for p in PARTS_OF.values():
        assert np.isclose(sum(p[k] for k in PARTS), p["total"])
    m = mix_parts({"A": 300.0, "C": 100.0, "D": 100.0}, PARTS_OF)
    assert np.isclose(sum(m[k] for k in PARTS), m["total"]) and np.isclose(m["total"], (300 * 0.03 - 100 * 0.02) / 400)
    assert np.isclose(m["rupees"]["total"], 7.0) and m["covers"] == 0.8 and mix_parts({"D": 1.0}, PARTS_OF) is None
