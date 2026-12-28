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


def test_bonus_shares_are_held_from_the_ex_date_at_nil_cost():
    """B-309: bonus shares took the original purchase date, so a sale counted them as held over 12 months."""
    book = "symbol,trade_date,trade_type,quantity,price\nABC,2024-01-10,buy,10,1000\nABC,2025-04-10,sell,20,500\n"
    out = tradebook.report(book, bonus("1:1"))
    year = out["years"][-1]
    assert (year["over_12_months"], year["upto_12_months"]) == (-5000.0, 5000.0)
    assert out["gross_realised"] == 0.0


def test_a_fraction_of_a_bonus_share_is_not_a_share():
    """B-309: 5 shares with a 1:2 bonus became 8; the exchange gives 2 and pays cash for the half."""
    book = "symbol,trade_date,trade_type,quantity,price\nABC,2025-01-10,buy,5,900\n"
    lots = tradebook.report(book, bonus("1:2"), today="2025-06-01")["open_lots"]
    assert [(x["bought"], x["qty"], x["price"]) for x in lots] == [("2025-01-10", 5, 900.0), ("2025-03-01", 2, 0.0)]


def test_a_split_after_the_last_trade_restates_the_open_lots():
    """B-310: shares still held kept their old count and price when the split came after the file's last trade."""
    book = "symbol,trade_date,trade_type,quantity,price\nABC,2025-01-10,buy,10,1000\n"
    lot = tradebook.report(book, SPLIT, today="2025-06-01")["open_lots"][0]
    assert (lot["qty"], lot["price"]) == (50, 200.0)
    assert tradebook.report(book, SPLIT, today="2025-02-01")["open_lots"][0]["qty"] == 10   # an announced split not yet in effect


def test_bought_under_the_old_symbol_and_sold_under_the_new_one():
    """B-311: a renamed company's sale showed as unbought and the purchase as still held."""
    book = "symbol,trade_date,trade_type,quantity,price\nOLD,2025-01-10,buy,10,1000\nNEW,2025-04-10,sell,50,220\n"
    split = [{**SPLIT[0], "symbol": "OLD"}]
    out = tradebook.report(book, split, renames={"OLD": ["NEW", "2025-03-20"]})
    assert out["gross_realised"] == 1000.0 and out["open_lots"] == [] and out["unmatched_sales"] == []


def test_the_page_does_not_deny_what_the_report_applies():
    """B-312: under the yearly table the page still said splits and bonuses are not applied."""
    page = (Path(__file__).resolve().parents[1] / "nifty_analyser/web/local.js").read_text()
    assert "Splits, bonuses, mergers and renames are not applied" not in page
