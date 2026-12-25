"""Did each kind of claim the app makes hold up on forward records (T-255, D-022, D-028)?
A claim is judged against the spread its own dates allow: kept when the promised rate lies inside the 90% date-block
interval of what happened. With too few dates it is "not yet", never kept."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.eval.var_backtest import block_interval

MIN_BLOCKS = 6      # fewer independent stretches than this cannot break or keep a claim


def judge(claim: str, by_date: pd.Series, promised: float, horizon: int = 1) -> dict:
    """`by_date`: for each data date, the share (or mean gap) observed across names."""
    x = by_date.dropna().sort_index().to_numpy(float)
    out = {"claim": claim, "promised": promised, "n_dates": int(x.size), "dates_needed": MIN_BLOCKS * horizon}
    if x.size < MIN_BLOCKS * horizon:
        return {**out, "observed": None, "low": None, "high": None, "state": "not_yet"}
    low, high = block_interval(x, block=horizon, level=0.90)
    kept = low - 1e-12 <= promised <= high + 1e-12
    return {**out, "observed": round(float(x.mean()), 4), "low": round(low, 4), "high": round(high, 4), "state": "kept" if kept else "broken"}


def volatility_claims(graded: pd.DataFrame) -> list[dict]:
    """Two promises per horizon from `ops.vol_forecast.graded_rows`, forecasts saved in time only:
    the 90% range holds 90% of outcomes, and probabilities are level with what happened (mean gap 0)."""
    rows = graded[~graded.late.astype(bool)]
    out = []
    for h in sorted(graded.horizon.unique()):
        g = rows[rows.horizon == h]
        out.append(judge(f"{h}-day 90% range", g.groupby("date").inside.mean(), 0.90, int(h)))
        out.append(judge(f"{h}-day probability level", (g.y - g.prob).groupby(g.date).mean(), 0.0, int(h)))
    return out


def rate(claims: list[dict]) -> float | None:
    """Kept share of the claims that could be judged."""
    judged = [c for c in claims if c["state"] != "not_yet"]
    return round(sum(c["state"] == "kept" for c in judged) / len(judged), 3) if judged else None
