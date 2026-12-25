"""Is the live model still doing on recent records what it claims (T-323)? Levels: not_yet, ok, watch, alert.
watch: the promised figure is outside the 90% interval of the recent dates. alert: it is also off by more than the margin."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.eval.promises import volatility_claims

RECENT_DATES = 60
MARGIN = 0.10      # ten points of range coverage or of probability level


def recent(graded: pd.DataFrame, dates: int = RECENT_DATES) -> pd.DataFrame:
    """The graded rows of the newest `dates` saved dates, per horizon."""
    keep = [g[g.date.isin(sorted(g.date.unique())[-dates:])] for _, g in graded.groupby("horizon")]
    return pd.concat(keep) if keep else graded


def levels(graded: pd.DataFrame) -> list[dict]:
    out = []
    for c in volatility_claims(recent(graded)):
        if c["state"] == "broken":
            level = "alert" if abs(c["observed"] - c["promised"]) > MARGIN else "watch"
        else:
            level = "ok" if c["state"] == "kept" else "not_yet"
        out.append(c | {"level": level})
    return out


def health_line(found: list[dict]) -> tuple[str, bool, str]:
    """For scripts/health.py: fails only on an alert."""
    bad = [f"{c['claim']} {c['level']}: {c['observed']} against {c['promised']}" for c in found if c["level"] in ("watch", "alert")]
    waiting = sum(c["level"] == "not_yet" for c in found)
    return "model drift", not any(c["level"] == "alert" for c in found), "; ".join(bad) or (f"{waiting} claim(s) not judgeable yet" if waiting else "as claimed")
