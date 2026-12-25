"""Three holdings against a hand calculation, and names without data are listed rather than guessed (T-234)."""
import numpy as np

from nifty_analyser.features.quant.mix_view import mix_risk

VALUES = {"as_of": "2030-01-01", "stocks": {n: {"sector": s, "beta": {"value": b}} for n, s, b in (("A", "IT", 1.0), ("B", "IT", 0.5), ("C", "Auto", 1.5))},
          "mix": {"names": ["A", "B", "C"], "correlation": [[1, 0.5, 0], [0.5, 1, 0], [0, 0, 1]], "level_multiplier": 1.0, "horizon_days": 252}}
VOLS = {"forecasts": {n: {"forecast_vol_annualised": v} for n, v in (("A", 0.2), ("B", 0.2), ("C", 0.4))}}


def test_hand_calculation():
    out = mix_risk({"A": 100.0, "B": 100.0, "C": 200.0}, VALUES, VOLS)
    variance = 0.25**2 * 0.04 * 2 + 2 * 0.25 * 0.25 * 0.04 * 0.5 + 0.5**2 * 0.16
    assert np.isclose(out["typical_move"], np.sqrt(variance)) and np.isclose(out["typical_move_rupees"], np.sqrt(variance) * 400)
    assert np.isclose(sum(out["risk_share"].values()), 1) and np.isclose(out["risk_share"]["C"], 0.04 / variance)
    assert out["closest_pairs"][0] == {"a": "A", "b": "B", "correlation": 0.5} and out["sector_weights"] == {"IT": 0.5, "Auto": 0.5}
    assert np.isclose(out["shocks"][0]["mix_move"], -0.03 * 1.125)


def test_a_name_without_data_is_left_out_and_said():
    out = mix_risk({"A": 100.0, "Z": 100.0}, VALUES, VOLS)
    assert out["left_out"] == ["Z"] and out["used"] == ["A"] and out["effective_bets"] == 1.0
    assert mix_risk({"Z": 1.0}, VALUES, VOLS) == {"as_of": "2030-01-01", "left_out": ["Z"], "used": []}
