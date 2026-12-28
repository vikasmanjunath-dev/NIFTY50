import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import record_index_range as r
from nifty_analyser.ops.audit import AuditLog


def _data(n=400):
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2025-01-01", periods=n)
    close = 100 * np.exp(rng.normal(0, 0.01, n).cumsum())
    half = rng.uniform(0.002, 0.01, n)
