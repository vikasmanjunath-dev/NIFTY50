import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location("build_bars500", Path(__file__).resolve().parents[1] / "scripts" / "build_bars500.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_coverage_counts_members_missing_on_the_latest_date():
    bars = pd.DataFrame({"symbol": ["A", "B", "A"], "event_time": pd.to_datetime(["2026-12-11", "2026-12-11", "2026-12-14"])})
    share, missing = module.coverage(bars, ["A", "B"])
    assert share == 0.5 and missing == ["B"] and share < module.NEEDED
