"""F-407: dividend cash on holdings."""
from nifty_analyser.ops.dividends import estimate, per_share


def test_amounts_read_or_left():
    assert per_share(" Interim Dividend - Re 0.25 Per Share") == 0.25
    assert per_share("Final Dividend-Rs 5 Per Share And Special Dividend - Rs 3.50 Per Share") == 8.5
    assert per_share("Dividend 250%") is None


def test_estimate_names_what_it_cannot_count():
