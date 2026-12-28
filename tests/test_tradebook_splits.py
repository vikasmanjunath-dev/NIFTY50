"""B-304: a split or bonus between a purchase and its sale restates the purchase, so no false gain or loss appears."""
from pathlib import Path

from nifty_analyser.ops import tradebook

BOOK = "symbol,trade_date,trade_type,quantity,price\nABC,2025-01-10,buy,10,1000\nABC,2025-03-10,sell,50,200\n"
SPLIT = [{"symbol": "ABC", "exDate": "01-Mar-2025", "subject": "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"}]


def test_split_between_buy_and_sell():
    out = tradebook.report(BOOK, SPLIT)
    assert out["gross_realised"] == 0.0
    assert out["delivery"] == {"shares_closed": 50, "avg_hold_days": 59, "shares_still_held": 0, "shares_sold_without_purchase": 0}
    assert out["actions_missing"] is False


def test_still_held_counts_the_new_shares_and_purchases_on_the_ex_date_are_left_alone():
    book = BOOK.replace("sell,50,200", "sell,5,200") + "ABC,2025-03-01,buy,3,200\n"
    assert tradebook.report(book, SPLIT)["delivery"]["shares_still_held"] == 48


def test_without_the_actions_file_it_says_so():
    assert tradebook.report(BOOK, None)["actions_missing"] is True


def bonus(ratio, ex="01-Mar-2025"):
    return [{"symbol": "ABC", "exDate": ex, "subject": f"Bonus {ratio}"}]


