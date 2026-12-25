"""The second-provider comparison."""
import importlib.util
from pathlib import Path

import pandas as pd

SPEC = importlib.util.spec_from_file_location("cross_check", Path(__file__).resolve().parents[1] / "scripts" / "oneoff" / "cross_check_results.py")
cross_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cross_check)


def test_either_profit_line_may_match_and_unknown_quarters_are_left_out():
    mine = pd.DataFrame({"event_time": pd.to_datetime(["2026-06-30", "2026-09-30"]).tz_localize("Asia/Kolkata"),
                         "profit": [100e7, 200e7]})
    theirs = pd.DataFrame({pd.Timestamp("2026-09-30"): [200.5e7, 150e7], pd.Timestamp("2026-06-30"): [130e7, 140e7],
                           pd.Timestamp("2025-03-31"): [1.0, 1.0]}, index=list(cross_check.ROWS))
    compared, differences = cross_check.compare(mine, theirs)
    assert compared == 2 and len(differences) == 1 and differences[0].startswith("2026-06-30")
