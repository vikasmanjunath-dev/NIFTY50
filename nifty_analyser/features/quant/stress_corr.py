"""How much more holdings move together on the market's worst days (T-274).

Over the last three years, "stress" days are the worst tenth of index days and "calm" days are the rest. A correlation
measured only on chosen days is not comparable in level with one on all days; the two here are chosen the same way for
every pair, so read the gap between mixes, not the number alone."""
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
        c = r[rows].corr(min_periods=min(MIN_STRESS, max(int(rows.sum()) // 2, 2)))
        out[key] = [[None if np.isnan(v) else round(float(v), 3) for v in row] for row in c.to_numpy()]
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
