import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from recompute_quant import differences


def test_a_tenth_of_a_percent_is_reported_and_noise_is_not():
    assert differences({"a": 100.1, "b": 1.0}, {"a": 100.0, "b": 1.0 + 1e-12}) == ["a: stored 100.1, recomputed 100.0"]
    assert differences({"a": None}, {"a": 1.0})
