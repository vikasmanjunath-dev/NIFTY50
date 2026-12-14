"""Figures shown about a company: growth is by date, losses give no percentage, unpublished rows are invisible."""
import pandas as pd
import pytest

from nifty_analyser.ops.company import delivery_summary, flow_summary, quarter_history, reported_recently, results_table


def ist(day):
    return pd.Timestamp(day, tz="Asia/Kolkata")


NOW = ist("2026-10-20")


def _results(*rows):
    return pd.DataFrame([{"instrument_id": "NSE:TCS", "event_time": ist(q), "available_time": ist(f), "quality_flag": "PASS",
                          "revenue": r, "profit": p, "eps_basic": 1.0} for q, f, r, p in rows])


def test_growth_matches_the_quarter_a_year_earlier_even_with_gaps():
    table = results_table([(_results(("2025-09-30", "2025-10-10", 100.0, -5.0), ("2026-09-30", "2026-10-15", 120.0, 8.0),
                                     ("2027-03-31", "2027-04-10", 999.0, 9.0)), 1e5)], NOW)
    newest, older = quarter_history(table, "NSE:TCS")
    assert newest["quarter"] == "2026-09-30" and newest["revenue_yoy"] == pytest.approx(0.2)
    assert newest["revenue"] == pytest.approx(120e5) and newest["profit_yoy"] is None and older["revenue_yoy"] is None
    assert [r["id"] for r in reported_recently(table, {"NSE:TCS"}, NOW)] == ["NSE:TCS"]


def test_delivery_and_flows_use_only_published_rows():
    days = pd.bdate_range("2026-09-01", periods=30, tz="Asia/Kolkata")
    frame = pd.DataFrame({"instrument_id": "NSE:TCS", "event_time": days, "available_time": days, "quality_flag": "PASS",
                          "delivery_pct": [40.0] * 29 + [60.0]})
    got = delivery_summary(frame, "NSE:TCS", NOW)
    assert got["latest"] == 0.6 and got["days"] == 30 and got["avg20"] == pytest.approx(0.41)
    flows = pd.DataFrame({"event_time": days, "available_time": days, "quality_flag": "PASS", "net_investment_cr": 2.0})
    assert flow_summary({"Foreign": flows, "Domestic": None}, NOW) == [
        {"who": "Foreign", "date": str(days[-1].date()), "latest": 2.0, "sum": 40.0, "days": 20}]
