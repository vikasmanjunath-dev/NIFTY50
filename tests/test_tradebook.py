import pytest

from nifty_analyser.ops import tradebook as tb

HEAD = "symbol,trade_date,trade_type,quantity,price,order_execution_time\n"


def test_delivery_totals_match_by_hand():
    out = tb.report(HEAD + "AAA,2027-01-04,buy,100,100,\nAAA,2027-01-14,sell,100,110,\n")
    # buy 10000: STT 10 + exchange 0.31 + SEBI 0.01 + GST 0.06 + stamp 1.50 = 11.88; sell 11000: 11 + 0.34 + 0.01 + 0.06 + depository 15.34 = 26.75
    assert out["turnover"] == 21000 and out["charges"] == 38.63 and out["gross_realised"] == 1000 and out["net_realised"] == 961.37
    assert out["delivery"] == {"shares_closed": 100, "avg_hold_days": 10, "shares_still_held": 0, "shares_sold_without_purchase": 0}
    assert out["charges_share_of_turnover"] == pytest.approx(38.63 / 21000) and out["intraday"]["round_trips"] == 0 and not out["rates_assumed"]


def test_same_day_and_carried_parts_are_split():
    out = tb.report(HEAD + "AAA,2027-01-04,buy,100,100,09:30:00\nAAA,2027-01-04,sell,60,101,10:00:00\n"
                           "AAA,2027-01-06,sell,50,102,10:00:00\n")
    assert out["turnover"] == 10000 + 6060 + 5100 and out["intraday"] == {"round_trips": 1, "avg_hold_min": 30}
    assert out["delivery"] == {"shares_closed": 40, "avg_hold_days": 2, "shares_still_held": 0, "shares_sold_without_purchase": 10}
    assert out["gross_realised"] == 60 + 40 * 2


def test_months_add_up_to_the_totals():
    out = tb.report(HEAD + "AAA,2027-01-04,buy,100,100,\nAAA,2027-02-14,sell,100,110,\nBBB,2027-02-15,buy,10,50,09:30:00\nBBB,2027-02-15,sell,10,51,10:00:00\n")
    assert [m["month"] for m in out["months"]] == ["2027-01", "2027-02"] and [m["turnover"] for m in out["months"]] == [10000, 12010]
    assert sum(m["charges"] for m in out["months"]) == pytest.approx(out["charges"], abs=0.02)


def test_gains_are_split_by_financial_year_and_twelve_months():
    from nifty_analyser.ops.tradebook import financial_year, report

    out = report("symbol,trade_date,trade_type,quantity,price\n"
                 "AAA,2024-03-01,buy,10,100\nAAA,2024-06-03,buy,10,200\nAAA,2025-03-03,sell,10,150\nAAA,2025-06-03,sell,5,260\n"
                 "AAA,2025-06-04,sell,2,210\nBBB,2025-06-04,sell,3,10\nCCC,2024-02-29,buy,1,10\n")
    y = {row["year"]: row for row in out["years"]}
    assert y["2024-25"]["over_12_months"] == 500 and y["2024-25"]["upto_12_months"] == 0      # 10 x (150-100), held a year and 2 days
    assert y["2025-26"]["upto_12_months"] == 300 and y["2025-26"]["over_12_months"] == 20     # exactly 12 months is not over; a day later is
    assert out["unmatched_sales"] == [{"symbol": "BBB", "date": "2025-06-04", "qty": 3}]
    assert [(l["symbol"], l["qty"], l["over_12_months_from"]) for l in out["open_lots"]] == [("AAA", 3, "2025-06-04"), ("CCC", 1, "2025-03-01")]
    assert sum(r["charges"] for r in out["years"]) == pytest.approx(out["charges"], abs=0.02)
    assert financial_year("2026-03-31") == "2025-26" and financial_year("2026-04-01") == "2026-27"


def test_several_files_are_read_as_one():
    bought = "symbol,trade_date,trade_type,quantity,price,trade_id\nAAA,2025-03-03,buy,10,100,1\n"
    sold = "trade_id;price;quantity;trade_type;trade_date;symbol\n1;100;10;buy;03-03-2025;AAA\n2;150;10;sell;05-05-2026;AAA\n"
    out = tb.report([bought, sold])
    assert out["files"] == 2 and out["fills"] == 2 and out["gross_realised"] == 500 and not out["unmatched_sales"] and not out["overlap_unchecked"]
    plain = HEAD + "AAA,2027-01-04,buy,10,100,\n"
    assert tb.report([plain, plain])["overlap_unchecked"] and tb.report([plain, plain])["fills"] == 2
    assert not tb.report([plain, HEAD + "AAA,2027-02-04,sell,10,110,\n"])["overlap_unchecked"]
    with pytest.raises(ValueError, match="file 2"):
        tb.report([plain, "a,b\n1,2\n"])


def test_a_file_with_only_its_header_row_is_read_as_no_trades():
    """B-328: a period with no trades ended in a server error instead of an empty answer."""
    header = "symbol,trade_date,trade_type,quantity,price,trade_id\n"
    assert tb.report([header])["fills"] == 0
    assert tb.report([header, header + "INFY,2026-01-01,buy,1,10,a\n"])["fills"] == 1
