"""A planted 2% error is listed by stock and date; rounding is not; absent names are said (T-250)."""
import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location("price_check", Path(__file__).resolve().parents[1] / "scripts" / "check_nse_daily.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def frame(closes):
    return pd.DataFrame({"instrument_id": list(closes), "close": list(closes.values())})


def test_a_planted_error_is_listed():
    out = p.compare(frame({"A": 102.0, "B": 100.05, "C": float("nan")}), frame({"A": 100.0, "B": 100.0, "C": 50.0}), {"A", "B", "C", "D"}, "2030-01-02")
    assert out["differs"] == [{"stock": "A", "date": "2030-01-02", "stored": 102.0, "nse": 100.0, "gap": 0.02}]
    assert out["compared"] == 2 and out["no_stored_price"] == ["C", "D"] and out["not_in_nse_file"] == ["D"]
