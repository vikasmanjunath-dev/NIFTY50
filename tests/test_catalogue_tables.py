"""The catalogue tables' helpers: no look-ahead in "usual", group order, and nothing from the holdout in the committed tables."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / "study")]
from run_catalogue_tables import GROUPS, group_rank, trailing_median  # noqa: E402


def test_usual_uses_only_earlier_sessions():
    cube = np.arange(1, 41, dtype=float).reshape(40, 1, 1)
    u = trailing_median(cube)
    assert np.isnan(u[:20]).all() and u[20, 0, 0] == np.median(np.arange(1, 21))
    later = cube.copy()
    later[30:] = 1e9
    assert np.array_equal(u[:31], trailing_median(later)[:31], equal_nan=True)


def test_group_order():
    names = [g for g, _ in GROUPS] + ["other"]
    ranks = group_rank(pd.Series(["Outcome of Board Meeting", "Loss of Share Certificates", "Updates", None]))
    assert [names[r] for r in ranks] == ["results / board outcome", "routine paperwork", "other", "other"]


def test_committed_tables_stop_before_the_holdout():
    for name in ("catalogue_tables.json", "catalogue_tables2.json"):
        w = json.loads((ROOT / "reports" / name).read_text())["window"]
        assert max(w["end"] if "end" in w else w["check"][1], "") <= "2025-11-13"
