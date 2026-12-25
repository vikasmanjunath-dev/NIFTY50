"""Year-on-year change table (T-291): same quarter a year earlier, restated quarters marked."""
import pandas as pd

from nifty_analyser.ops.company import quarter_history, results_table

IST = "Asia/Kolkata"


def filing(quarter, filed, revenue):
    return {"instrument_id": "NSE:A", "event_time": pd.Timestamp(quarter, tz=IST), "available_time": pd.Timestamp(filed, tz=IST),
            "revenue": revenue, "profit": 10.0, "eps_basic": 1.0, "consolidated": "Consolidated", "quality_flag": "PASS"}


FRAME = pd.DataFrame([filing("2025-09-30", "2025-10-20", 100.0), filing("2025-09-30", "2026-01-05", 90.0),
                      filing("2026-09-30", "2026-10-20", 120.0), filing("2026-09-30", "2026-10-21", 120.0)])


def test_first_filed_figures_are_compared_and_a_restatement_is_marked():
    row = quarter_history(results_table([(FRAME, 1.0)], pd.Timestamp("2026-12-01", tz=IST)), "NSE:A")[0]
    assert (row["revenue_year_ago"], row["revenue_yoy"]) == (100.0, 0.2)
    assert row["restated_year_ago"] is True and row["restated"] is False      # an identical refiling is not a restatement


def test_a_restatement_filed_later_than_now_is_not_known():
    table = results_table([(FRAME, 1.0)], pd.Timestamp("2025-12-01", tz=IST))
    assert quarter_history(table, "NSE:A")[0]["restated"] is False
