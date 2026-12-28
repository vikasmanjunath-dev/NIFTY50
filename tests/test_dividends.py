"""F-407: dividend cash on holdings."""
from nifty_analyser.ops.dividends import estimate, per_share


def test_amounts_read_or_left():
    assert per_share(" Interim Dividend - Re 0.25 Per Share") == 0.25
    assert per_share("Final Dividend-Rs 5 Per Share And Special Dividend - Rs 3.50 Per Share") == 8.5
    assert per_share("Dividend 250%") is None


def test_estimate_names_what_it_cannot_count():
    row = lambda iid, detail: {"id": iid, "symbol": iid[4:], "date": "2026-01-09", "kind": "ex_date", "detail": detail}
    events = [row("NSE:A", "Dividend - Rs 3 Per Share"), row("NSE:B", "Dividend 40%"), row("NSE:C", "Dividend - Rs 1 Per Share"),
              row("NSE:A", "Bonus 1:1"), row("NSE:D", "Dividend - Rs 9 Per Share")]
    assert estimate(events, {"NSE:A": 100.0, "NSE:B": 5.0, "NSE:C": None}) == {"total": 300, "counted": 1, "not_counted": ["B (2026-01-09)", "C (2026-01-09)"]}

