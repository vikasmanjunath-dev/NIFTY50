"""B-146: the holdings and trade-book readers refused tab and semicolon files."""
import pytest

from nifty_analyser.features.journal_pairs import parse as trades
from nifty_analyser.ops.holdings import parse as holdings

SYMBOLS = {"INFY": "NSE:INFY", "TCS": "NSE:TCS"}


@pytest.mark.parametrize("d", [",", "\t", ";"])
def test_holdings_and_trades_read_any_usual_separator(d):
    book = "\ufeffMy holdings\r\n" + d.join(["Instrument", "Qty.", "LTP"]) + "\r\n" + d.join(["INFY", "10", "1500.50"]) + "\r\n"
    assert holdings(book, SYMBOLS, {}) == {"holdings": {"NSE:INFY": 15005.0}, "unread": []}
    fills = trades(d.join(["symbol", "trade_date", "trade_type", "quantity", "price"]) + "\n" + d.join(["INFY", "2026-12-01", "buy", "10", "1500"]) + "\n")
    assert fills[["symbol", "qty", "price"]].values.tolist() == [["INFY", 10, 1500.0]]


def test_exchange_prefixes_and_suffixes_are_understood():
    out = holdings("Symbol,Qty,LTP\nNSE:INFY,1,10\nTCS.NS,2,10\nINFY-EQ,1,10\n", SYMBOLS, {})
    assert out == {"holdings": {"NSE:INFY": 20.0, "NSE:TCS": 20.0}, "unread": []}


def test_a_file_with_no_header_still_says_so():
    assert "no header" in holdings("a\tb\nc\td\n", SYMBOLS, {})["unread"][0]["why"]
