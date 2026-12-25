"""A planted slope is recovered, the band reflects what is left over, and names without data are listed (T-273)."""
import numpy as np
import pandas as pd

from nifty_analyser.features.quant.shocks import sector_shock, sector_slopes

SECTORS = {"A": "IT", "B": "IT", "C": "Auto"}


def slopes():
    rng = np.random.default_rng(1)
    it = rng.normal(0, 0.01, 250)
    r = pd.DataFrame({"A": it, "B": it, "C": 0.5 * it + rng.normal(0, 0.002, 250)})
    return sector_slopes(r, SECTORS)


def test_known_slopes_and_band():
    s = slopes()
    assert np.isclose(s["IT"]["A"][0], 1.0) and abs(s["IT"]["C"][0] - 0.5) < 0.05 and "Auto" in s and "C" not in s["Auto"]
    out = sector_shock({"A": 100.0, "C": 100.0, "Z": 100.0}, s, "IT", -0.05)
    assert abs(out["move"] + 0.0375) < 0.002 and out["low"] < out["move"] < out["high"] and out["without"] == ["Z"]
    assert abs(out["rupees"] + 7.5) < 0.4 and out["covers"] == 2 / 3


def test_nothing_to_go_on():
    assert sector_shock({"Z": 1.0}, slopes(), "IT", -0.05) is None and sector_shock({"A": 1.0}, slopes(), "Nope", -0.05) is None
