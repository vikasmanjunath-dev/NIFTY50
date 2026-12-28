"""Figures shown about a company: growth is by date, losses give no percentage, unpublished rows are invisible."""
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from nifty_analyser.ops.company import delivery_summary, flow_summary, quarter_history, reported_recently, results_summary, results_table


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


def test_no_growth_across_bases_no_empty_templates_and_stale_data_is_named():
    from nifty_analyser.ops.company import behind_on_results
    group = _results(("2025-09-30", "2025-10-10", 100.0, 5.0), ("2026-09-30", "2026-10-15", 150.0, 9.0))
    group["consolidated"] = ["Non-Consolidated", "Consolidated"]
    empty = _results(("2026-06-30", "2026-07-10", 0.0, 0.0))
    table = results_table([(group, 1.0), (empty, 1.0)], NOW)
    newest = quarter_history(table, "NSE:TCS")[0]
    assert newest["revenue_yoy"] is None and newest["basis"] == "Consolidated" and len(table) == 2
    assert behind_on_results(table, NOW) == {}
    assert behind_on_results(table, ist("2027-03-01")) == {"NSE:TCS": "2026-09-30"}
    old_flows = pd.DataFrame({"event_time": [ist("2026-09-01")], "available_time": [ist("2026-09-02")],
                              "quality_flag": ["PASS"], "net_investment_cr": [1.0]})
    assert flow_summary({"Foreign": old_flows}, NOW) == []


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_money_and_percentages_read_correctly_when_negative_or_zero():
    source = (Path(__file__).resolve().parents[1] / "nifty_analyser/web/company.js").read_text()
    body = source[source.index("const sign ="): source.index("const basisText")].replace("export ", "")
    script = 'const pct = (v) => `${(v * 100).toFixed(1)}%`;\n' + body + (
        "console.log([crore(-1.2e9), crore(-1), signed(-0.019), signed(0.05), signed(0), perShare(-3.2), flowText(-0.2), flowText(12.4)].join('|'))")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "−₹120 cr|₹0 cr|−1.9%|+5.0%|0.0%|−₹3.2|₹0 cr|+₹12 cr"


def test_delivery_share_is_hidden_once_it_is_old():
    from nifty_analyser.ops.company import delivery_summary
    days = pd.bdate_range("2026-08-01", periods=30, tz="Asia/Kolkata")
    frame = pd.DataFrame({"instrument_id": "NSE:TCS", "event_time": days, "available_time": days,
                          "quality_flag": "PASS", "delivery_pct": 50.0})
    assert delivery_summary(frame, "NSE:TCS", days[-1] + pd.Timedelta(days=3))["latest"] == 0.5
    assert delivery_summary(frame, "NSE:TCS", days[-1] + pd.Timedelta(days=11)) is None


def test_summary_numbers_equal_the_source_rows_and_say_what_is_missing():
    table = results_table([(_results(("2025-09-30", "2025-10-10", 100.0, -5.0), ("2026-09-30", "2026-10-15", 120.0, 8.0)), 1e7)], NOW)
    text = results_summary(quarter_history(table, "NSE:TCS"))
    assert "Revenue for the quarter to 2026-09-30 was ₹120 cr, up 20.0% from ₹100 cr for the quarter to 2025-09-30." in text
    assert "no percentage is given" in text and "−₹5 cr" in text
    alone = results_table([(_results(("2026-09-30", "2026-10-15", 120.0, 8.0)), 1e7)], NOW)
    assert "no comparable figure for the quarter to 2025-09-30" in results_summary(quarter_history(alone, "NSE:TCS"))
    assert results_summary([]) is None


def test_index_history_is_dated_past_only_and_empty_for_a_stock_that_never_changed():
    from nifty_analyser.data.index_membership import history
    got = history("TRENT", ist("2026-10-20"))
    assert got == [{"effective": "2024-09-30", "action": "added", "announced": "2024-08-23", "announced_is_estimate": False}]
    assert history("TRENT", ist("2024-09-29")) == [] and history("INFY", ist("2026-10-20")) == []


def test_a_later_different_filing_is_listed_and_an_identical_one_is_not():
    table = results_table([(_results(("2026-06-30", "2026-07-10", 100.0, 5.0), ("2026-06-30", "2026-08-01", 100.0, 5.0),
                                     ("2026-06-30", "2026-09-01", 90.0, 4.0), ("2026-09-30", "2026-10-15", 1.0, 1.0),
                                     ("2026-09-30", "2026-10-16", 1.0, 1.0)), 1.0)], NOW)
    newest, older = quarter_history(table, "NSE:TCS")
    assert newest["restatements"] == [] and older["restatements"] == [{"filed": "2026-09-01", "revenue": 90.0, "profit": 4.0}]


def test_limit_days_are_counted_over_the_stored_window():
    from nifty_analyser.ops.company import limit_count
    days = pd.bdate_range("2026-10-01", periods=5, tz="Asia/Kolkata")
    frame = pd.DataFrame({"symbol": "TCS", "event_time": days, "limit_day": [True, False, False, True, False]})
    assert limit_count(frame, "TCS", NOW) == {"days": 2, "sessions": 5, "from": "2026-10-01", "to": "2026-10-07"}
    assert limit_count(frame, "INFY", NOW) is None and limit_count(None, "TCS", NOW) is None
