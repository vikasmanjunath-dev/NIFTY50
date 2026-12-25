"""A hand-worked delivery round trip, the yearly figure, bad input, and the table date on screen (T-275)."""
from pathlib import Path

import pytest

from nifty_analyser.features.quant.charges import round_trip, yearly


def test_one_lakh_by_hand():
    out = round_trip(100000)
    assert out["lines"] == {"brokerage": 0.0, "securities transaction tax": 200.0, "exchange charge": 6.14, "SEBI fee": 0.2, "GST": 1.14,
                            "stamp duty": 15.0, "depository charge on the sale": 15.34}
    assert out["total"] == 237.82


def test_a_year_of_turnover_and_bad_input():
    out = yearly(100000, 12)
    assert out["per_year"] == 2853.84 and abs(out["share_of_amount"] - 0.0285384) < 1e-9 and out["as_of"] == "2026-12-25"
    assert yearly(100000, 0)["per_year"] == 0
    for amount, trips in ((0, 1), (-5, 1), (float("nan"), 1), (100, -1), (100, 1e9)):
        with pytest.raises(ValueError):
            yearly(amount, trips)


def test_the_table_date_is_shown():
    source = (Path(__file__).resolve().parents[1] / "nifty_analyser/web/quant.js").read_text()
    assert "c.as_of" in source and "c.source" in source
