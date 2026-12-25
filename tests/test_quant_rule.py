"""The study rule exists with its windows, adoption tests and prior use of data, before any study runs (T-220)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_rule_states_windows_adoption_and_prior_use():
    text = (ROOT / "docs" / "QUANT_RULE.md").read_text()
    for needed in ("2025-12-16", "2025-01-01", "run_portfolio_backtest.py", "Adopt only if", "block 20", "seed 0"):
        assert needed in text, needed

