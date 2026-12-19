import pytest

from nifty_analyser.features import journal_pairs as jp

CSV = """symbol,trade_date,trade_type,quantity,price,order_execution_time
abc,2026-12-17,buy,100,100.0,2026-12-17T09:30:00
ABC,2026-12-17,sell,60,101.0,2026-12-17T10:00:00
ABC,2026-12-17,sell,40,99.0,2026-12-17T10:30:00
XYZ,2026-12-17,sell,10,200.0,2026-12-17T11:00:00
XYZ,2026-12-17,buy,10,198.0,2026-12-17T11:20:00
LMN,2026-12-17,buy,5,50.0,2026-12-17T12:00:00
"""


def test_fifo_pairs_partial_exits_shorts_and_leftovers():
    trips, left = jp.pair(jp.parse(CSV))
    abc = trips[trips.symbol == "ABC"].sort_values("exit_time")
    assert abc.qty.tolist() == [60, 40] and abc.gross.tolist() == [60.0, -40.0] and abc.hold_min.tolist() == [30.0, 60.0]
    xyz = trips[trips.symbol == "XYZ"].iloc[0]
    assert xyz.side == "short" and xyz.gross == 20.0 and xyz.net < xyz.gross and xyz.charges > 0
    assert left.to_dict("records") == [{"symbol": "LMN", "day": "2026-12-17", "open_qty": 5}]


@pytest.mark.parametrize("bad", ["a,b\n1,2\n", CSV.replace("buy,100", "hold,100", 1), CSV.replace("100.0,2026", "-1,2026", 1)])
def test_bad_files_are_rejected_with_a_reason(bad):
    with pytest.raises(ValueError):
        jp.parse(bad)


def test_hand_checked_totals_for_three_round_trips():
    # ABC long 100@100 -> 60@101 + 40@99: gross +60 and -40; XYZ short 10@200 -> 198: gross +20. Charges are the dated table's, so net = gross - charges.
    trips, _ = jp.pair(jp.parse(CSV))
    assert round(trips.gross.sum(), 2) == 40.0 and len(trips) == 3
    assert round(trips.net.sum(), 2) == round(40.0 - trips.charges.sum(), 2) and 0 < trips.charges.sum() < 40


def test_the_journal_makes_no_network_call():
    from pathlib import Path
    for name in ("journal_pairs.py", "journal_summary.py"):
        src = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "features" / name).read_text()
        assert not any(w in src for w in ("requests", "urllib", "http.client", "socket", "yfinance", "httpx", "fetch("))
