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

