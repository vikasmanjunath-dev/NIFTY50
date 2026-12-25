"""The review works with no records, part of a week and a full one, and counts only forecasts saved in time (T-260)."""
import pandas as pd

from nifty_analyser.ops.web import week_review

SESSIONS = [str(d.date()) for d in pd.bdate_range("2030-01-07", periods=15)]


def rows(dates, horizon=5, late=False):
    return pd.DataFrame({"date": dates, "horizon": horizon, "y": 1, "prob": 0.6, "inside": 1.0, "late": late})


def test_nothing_yet():
    assert week_review(pd.DataFrame(), SESSIONS)["groups"] == [] and week_review(pd.DataFrame(), []) == {"groups": []}


def test_only_forecasts_due_in_the_last_week_count():
    out = week_review(rows([SESSIONS[0], SESSIONS[5], SESSIONS[9], SESSIONS[12]]), SESSIONS)
    [g] = out["groups"]
    assert out["to"] == SESSIONS[-1] and g["n"] == 2 and g["dates"] == 2      # 5 and 9 end inside the week; 0 ended earlier, 12 is not due
    full = week_review(rows([SESSIONS[i] for i in range(5, 10)]), SESSIONS)["groups"][0]
    assert full["n"] == 5 and full["happened"] == 1.0 and abs(full["said"] - 0.6) < 1e-9


def test_late_records_are_left_out():
    assert week_review(rows([SESSIONS[9]], late=True), SESSIONS)["groups"] == []
