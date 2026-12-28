"""F-404: each limit shows its current value and whether it is crossed."""
import json

from nifty_analyser.ops import thresholds


def test_current_values(tmp_path):
    (tmp_path / "quant.json").write_text(json.dumps({"stocks": {"NSE:TCS": {"facts": {"vol_20d": {"value": 0.4, "as_of": "2026-01-09"}}}}}))
