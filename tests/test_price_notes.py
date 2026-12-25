"""A split inside the plotted period is labelled; other companies, other actions and other years are not (T-285)."""
from pathlib import Path

from nifty_analyser.ops.web import price_notes


def action(symbol, day, subject):
    return {"symbol": symbol, "exDate": day, "subject": subject}


def test_fixture_split_is_labelled():
    actions = [action("X", "10-Mar-2030", "Face Value Split (Sub-Division) - From Rs 10 Per Share To Rs 2 Per Share"),
               action("X", "05-May-2030", "Interim Dividend - Rs 3 Per Share"), action("X", "05-May-2030", "Interim  Dividend - Rs 3 Per Share"),
               action("X", "01-Jun-2030", "Annual General Meeting"), action("Y", "01-Jun-2030", "Bonus 1:1"),
               action("X", "01-Jan-2029", "Bonus 1:1"), action("X", "-", "Bonus 1:1")]
    out = price_notes(actions, ("X",), "2030-01-01", "2030-12-31")
    assert [n["date"] for n in out] == ["2030-05-05", "2030-03-10"] and "Split" in out[1]["note"]
    assert price_notes(None, ("X",), "2030-01-01", "2030-12-31") == []


def test_the_chart_is_given_the_notes():
    assert "priceCard(d.prices, d.price_notes)" in (Path(__file__).resolve().parents[1] / "nifty_analyser/web/app.js").read_text()
