"""B-304: a split or bonus between a purchase and its sale restates the purchase, so no false gain or loss appears."""
from pathlib import Path

from nifty_analyser.ops import tradebook

BOOK = "symbol,trade_date,trade_type,quantity,price\nABC,2025-01-10,buy,10,1000\nABC,2025-03-10,sell,50,200\n"
SPLIT = [{"symbol": "ABC", "exDate": "01-Mar-2025", "subject": "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"}]


def test_split_between_buy_and_sell():
    out = tradebook.report(BOOK, SPLIT)
