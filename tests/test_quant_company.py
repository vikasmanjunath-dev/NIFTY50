"""A bonus leaves P/E unchanged, gaps and structure changes are refused with a reason (T-224)."""
import pandas as pd
import pytest

from nifty_analyser.features.quant.company import Actions, company_facts, dividends


def quarters(ends, eps, revenue=100.0, profit=10.0):
    t = pd.DatetimeIndex(ends).tz_localize("Asia/Kolkata")
    return pd.DataFrame({"event_time": t, "available_time": t + pd.Timedelta(days=20), "revenue": revenue, "profit": profit, "eps_basic": eps})


ENDS = ["2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30"]


def action(subject, day):
    return {"symbol": "X", "exDate": day, "subject": subject}


def test_a_bonus_leaves_pe_unchanged():
    plain, _ = company_facts(quarters(ENDS, [5.0] * 5), Actions([]), ("X",), 200.0, "2025-11-30")
    bonus = Actions([action("Bonus 1:1", "26-Aug-2025")])
    split, _ = company_facts(quarters(ENDS, [10.0, 10.0, 10.0, 10.0, 5.0]), bonus, ("X",), 200.0, "2025-11-30")   # one filed after it
    assert plain["pe"] == split["pe"] == 10.0
    assert split["revenue_ttm"] == 400.0 and split["margin"] == 0.1 and split["revenue_yoy"] == 0.0


def test_missing_values_say_why():
    q = quarters(ENDS, [5.0] * 5)
    _, gap = company_facts(q.drop(index=3), Actions([]), ("X",), 200.0, "2025-11-30")
    assert "consecutive" in gap["pe"]
    _, old = company_facts(q, Actions([]), ("X",), 200.0, "2026-09-30")
    assert "latest filed quarter" in old["pe"]
    _, demerged = company_facts(q, Actions([action("Demerger", "02-Jan-2025")]), ("X",), 200.0, "2025-11-30")
    assert "cannot be restated" in demerged["pe"]
    _, loss = company_facts(quarters(ENDS, [-5.0] * 5), Actions([]), ("X",), 200.0, "2025-11-30")
    assert "no profit" in loss["pe"]
    _, thin = company_facts(quarters(ENDS, [0.1] * 5), Actions([]), ("X",), 200.0, "2025-11-30")
    assert "too small" in thin["pe"]
    early, _ = company_facts(q, Actions([]), ("X",), 200.0, "2025-10-01")
    assert early["revenue_ttm"] == 400.0      # the September quarter was not filed yet


def test_dividends_add_up_are_restated_and_refuse_blank_amounts():
    assert dividends([action("Interim Dividend - Rs 4 Per Share And Special Dividend - Re 1.50 Per Share", "01-Jul-2025")]).rupees.iloc[0] == 5.5
    a = Actions([action("Dividend - Rs 10 Per Share", "01-Jul-2025"), action("Bonus 1:1", "26-Aug-2025")])
    v, _ = company_facts(quarters(ENDS, [5.0] * 5), a, ("X",), 100.0, "2025-11-30")
    assert v["dividend_yield"] == pytest.approx(0.05)
    _, why = company_facts(quarters(ENDS, [5.0] * 5), Actions([action("Interim Dividend", "01-Jul-2025")]), ("X",), 100.0, "2025-11-30")
    assert "no amount" in why["dividend_yield"]
