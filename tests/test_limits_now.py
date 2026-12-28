"""F-404: each limit shows its current value and whether it is crossed."""
import json

from nifty_analyser.ops import thresholds


def test_current_values(tmp_path):
    (tmp_path / "quant.json").write_text(json.dumps({"stocks": {"NSE:TCS": {"facts": {"vol_20d": {"value": 0.4, "as_of": "2026-01-09"}}}}}))
    rules = [{"id": "NSE:TCS", "measure": "vol_20d", "above": 0.35}, {"id": "NSE:TCS", "measure": "vol_20d", "below": 0.2},
             {"id": "NSE:TCS", "measure": "traded_value", "above": 1}]
    (tmp_path / "thresholds.json").write_text(json.dumps(rules))
    got = [(r["value"], r["as_of"], r["crossed"]) for r in thresholds.load(tmp_path)["now"]]
    assert got == [(0.4, "2026-01-09", True), (0.4, "2026-01-09", False), (None, None, None)]
