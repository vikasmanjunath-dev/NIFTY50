import importlib.util
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

spec = importlib.util.spec_from_file_location("run_vol_unseen", Path(__file__).resolve().parents[1] / "scripts" / "run_vol_unseen.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_block_bootstrap_brackets_the_auc_and_pairs_identical_scores():
    rng = np.random.default_rng(1)
    dates = np.repeat(np.arange(200), 20)
    y = rng.integers(0, 2, len(dates))
    p = y * 0.5 + rng.random(len(dates))
    v = module.block_auc(dates, y, p, reps=100)
    assert np.percentile(v, 2.5) < roc_auc_score(y, p) < np.percentile(v, 97.5)
    assert (module.block_auc(dates, y, p, reps=20) - module.block_auc(dates, y, p, reps=20) == 0).all()


def test_no_nifty_50_stock_is_scored_as_unseen():
    names = module.n50_symbols()
    assert {"RELIANCE", "TCS", "HDFCBANK"} <= names and "DIXON" not in names
