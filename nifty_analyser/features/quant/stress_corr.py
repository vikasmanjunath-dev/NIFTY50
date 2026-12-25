"""Do holdings fall together more on the market's worst days (T-274)?

Over the last three years, "stress" days are the worst tenth of index days and "calm" days are the rest. The figure is the
share of days on which two stocks both fell. A correlation computed only on the chosen days would mislead: picking days by
the market's fall removes most of the shared movement it is meant to show."""
from __future__ import annotations

import numpy as np
import pandas as pd

DAYS, WORST, MIN_STRESS = 750, 0.10, 40


def split_matrices(returns: pd.DataFrame, market: pd.Series) -> dict:
    """Pairwise correlations on calm and on stress days, with the number of days of each."""
    r, m = returns.tail(DAYS), market.tail(DAYS)
    r, m = r[m.notna().to_numpy()], m.dropna()
    stress = (m <= m.quantile(WORST)).to_numpy()
    out = {"names": list(r.columns)}
    for key, rows in (("calm", ~stress), ("stress", stress)):
        fell, seen = (r[rows] < 0).to_numpy(float), r[rows].notna().to_numpy(float)
        both, days = fell.T @ fell, seen.T @ seen
        need = min(MIN_STRESS, max(int(rows.sum()) // 2, 2))
        out[key] = [[round(float(both[i, j] / days[i, j]), 3) if days[i, j] >= need else None for j in range(len(days))] for i in range(len(days))]
        out[f"{key}_days"] = int(rows.sum())
    return out


def overlap(holdings: list[str], matrices: dict) -> dict | None:
    """Average correlation between the holdings in each state; None with fewer than two names that have figures."""
    at = {n: i for i, n in enumerate(matrices.get("names", []))}
    have = [h for h in holdings if h in at]
    out = {}
    for key in ("calm", "stress"):
        values = [matrices[key][at[a]][at[b]] for i, a in enumerate(have) for b in have[i + 1:] if matrices.get(key)]
        values = [v for v in values if v is not None]
        if not values:
            return None
        out[key], out[f"{key}_days"] = float(np.mean(values)), matrices[f"{key}_days"]
    return out
