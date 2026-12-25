"""A planted jump on event days is measured, thin kinds give a reason, and closed days roll forward (T-283)."""
import numpy as np
import pandas as pd

from nifty_analyser.features.event_moves import around, event_moves

DAYS = pd.bdate_range("2029-01-01", periods=400)


def closes(jumps):
    r = np.full(len(DAYS), 0.0)
    r[1::2], r[2::2] = 0.001, -0.001
    for i in jumps:
        r[i] += 0.05
    return pd.Series(100 * np.cumprod(1 + r), index=DAYS)


def test_a_planted_jump_is_measured_against_the_usual_move():
    at = [50, 110, 170, 230, 290]
    out = around(closes(at), DAYS[at])
    assert out["n"] == 5 and 0.045 < out["median"] < 0.055 and out["low"] <= out["median"] <= out["high"] and out["usual"] < 0.002


def test_under_four_events_says_why_and_weekends_roll_to_monday():
    out = around(closes([]), [DAYS[10], DAYS[20]])
    assert out["n"] == 2 and "4 are needed" in out["reason"] and "median" not in out
    saturday = DAYS[4] + pd.Timedelta(days=1)
    assert around(closes([]), [saturday])["n"] == 1
    assert around(closes([]), [pd.Timestamp("2040-01-01"), DAYS[0]])["n"] == 0
    assert set(event_moves(closes([]), {"results": [DAYS[10]], "none": []})) == {"results"}
