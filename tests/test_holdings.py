"""Both broker layouts are read, bad lines are reported with their number, and nothing is written (T-269)."""
import pytest

from nifty_analyser.ops.holdings import lookup_tables, parse

SYMBOLS = {"INFY": "NSE:INFY", "TMPV": "NSE:TATAMOTORS", "TATAMOTORS": "NSE:TATAMOTORS"}
ISINS = {"INE009A01021": "NSE:INFY"}

BY_SYMBOL = '''"Instrument","Qty.","Avg. cost","LTP","Cur. val","P&L"
"INFY",10,1400.5,1500,"15,000.00",995
"TMPV-EQ",4,300,350,,200
"SMALLCO",1,10,11,11,1
"INFY",2,1400,1500,3000,0
'''
BY_ISIN = '''Name,Someone
Holdings statement as on 24-12-2026

Stock Name,ISIN,Quantity,Average buy price,Buy value,Closing price,Closing value,Unrealised P&L
Infosys Ltd,INE009A01021,10,1400,14000,1500,15000,1000
Unknown Ltd,INE000000000,1,1,1,1,1,0
Infosys Ltd,INE009A01021,0,1400,0,1500,,0
'''


def test_the_symbol_layout():
    out = parse(BY_SYMBOL, SYMBOLS, ISINS)
    assert out["holdings"] == {"NSE:INFY": 18000.0, "NSE:TATAMOTORS": 1400.0}
    assert [(u["line"], u["why"]) for u in out["unread"]] == [(4, "not a stock this app covers")]


def test_the_isin_layout_with_lines_above_the_header():
    out = parse(BY_ISIN, SYMBOLS, ISINS)
    assert out["holdings"] == {"NSE:INFY": 15000.0}
    assert [u["why"] for u in out["unread"]] == ["not a stock this app covers", "no amount"]


def test_something_else_entirely_says_why(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert "no header" in parse("a,b\n1,2", SYMBOLS, ISINS)["unread"][0]["why"]
    assert parse("", SYMBOLS, ISINS)["holdings"] == {} and list(tmp_path.iterdir()) == []


def test_isins_come_from_the_exchange_records():
    class Stock:
        symbol, aliases = "TMPV", ("TATAMOTORS",)
    by_symbol, by_isin = lookup_tables({"NSE:TATAMOTORS": Stock()}, [{"symbol": "TATAMOTORS", "isin": "INE155A01022"}, {"symbol": "X", "isin": "Y"}])
    assert by_isin == {"INE155A01022": "NSE:TATAMOTORS"} and by_symbol["TMPV"] == "NSE:TATAMOTORS"


def test_awkward_files_are_read_or_refused_never_crash():
    by, parsed = {"INFY": "NSE:INFY"}, parse
    assert parsed("symbol,qty,ltp\rINFY,2,5", by, {})["holdings"] == {"NSE:INFY": 10.0}       # bare carriage returns
    assert "readable CSV" in parsed('symbol,qty,ltp\n"' + "x" * 150_000, by, {})["unread"][0]["why"]
    huge = parsed("symbol,qty,ltp\nINFY,1e12,1e12", by, {})
    assert huge["holdings"] == {} and huge["unread"][0]["why"] == "no amount"


@pytest.mark.parametrize("text", [
    "Symbol,Quantity Available,Previous Closing Price\nINFY,10,1500",                        # console statement
    'Symbol,Quantity,Current Value (₹)\nINFY,10,"15,000.00"',                                 # units in the header
    "SYMBOL,QTY.,LTP (Rs.)\nINFY,10,1500",
    "\ufeffTrading Symbol,Qty,Last Price\r\nINFY-EQ,10,1500\r\nTotal,,\r\n",                  # BOM, series suffix, footer
])
def test_more_broker_layouts(text):
    assert parse(text, {"INFY": "NSE:INFY"}, {})["holdings"] == {"NSE:INFY": 15000.0}


def test_etf_rows_are_named_as_etfs_and_a_missing_list_changes_nothing(tmp_path):
    from nifty_analyser.ops.holdings import etf_codes, parse

    text = "Instrument,ISIN,Cur. val\nNIFTYBEES,,100\nX,INF204KB14I2,100\nNOPE,,100\n"
    (tmp_path / "etf_list.csv").write_text("Symbol,Underlying Asset, ISINNumber\nNIFTYBEES,Nifty 50,INF204KB14I2\n")
    why = [u["why"] for u in parse(text, {}, {}, etf_codes(tmp_path / "etf_list.csv"))["unread"]]
    assert why == ["ETF: not covered", "ETF: not covered", "not a stock this app covers"]
    assert etf_codes(tmp_path / "absent.csv") == frozenset()
    assert {u["why"] for u in parse(text, {}, {})["unread"]} == {"not a stock this app covers"}
