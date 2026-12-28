"""No forward verdict on the 500 track until there are enough dates (T-306, docs/FORWARD500_RULE.md)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "study"))
import report_forward500 as report


def rows(dates, skill=True):
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, dates * 30)
    prob = y * 0.3 * skill + rng.uniform(0, 0.7, len(y))
    return pd.DataFrame({"date": np.repeat([f"d{i:03d}" for i in range(dates)], 30), "y": y, "prob": prob})


def test_too_few_dates_show_no_figure():
    a = report.assess(rows(19))
    assert a["auc"] is None and a["verdict"] == "not yet" and a["n"] == 570


def test_between_twenty_and_sixty_dates_the_figure_is_not_judged():
    a = report.assess(rows(20))
    assert a["auc"] > 0.55 and a["verdict"] == "not judged"


def test_sixty_dates_are_judged_and_no_skill_triggers_k5():
    assert report.assess(rows(60))["verdict"] == "keep (KR7.1 met)"
    assert report.assess(rows(60, skill=False))["verdict"].startswith("K-5")


def test_an_empty_record_is_reported_with_zero_counts():
    assert report.assess(rows(0))["dates"] == 0


def test_the_daily_refresh_rewrites_the_report():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert '("refresh_forward500.py", [], 600)' in (root / "scripts" / "daily_refresh.py").read_text()
    assert (root / "scripts" / "refresh_forward500.py").exists()
