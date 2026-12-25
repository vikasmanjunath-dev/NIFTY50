"""What if one sector moved by a chosen amount (T-273)? From each stock's past slope on that sector's average move.

A holding inside the sector moves with its slope on the other members; one outside moves with its slope on the sector.
The band is what the sector's move has not explained in the past. It describes co-movement, not cause."""
from __future__ import annotations

import numpy as np
import pandas as pd

DAYS = 250


def sector_slopes(returns: pd.DataFrame, sectors: dict[str, str]) -> dict:
    """{sector: {stock: [slope, leftover standard deviation per day]}} over the last year."""
    r = returns.tail(DAYS)
    out: dict = {}
    for sector in sorted({sectors[c] for c in r.columns if c in sectors}):
        members = [c for c in r.columns if sectors.get(c) == sector]
        out[sector] = {}
        for stock in r.columns:
            others = [c for c in members if c != stock]
            if not others:
                continue
            x = r[others].mean(axis=1)
            both = r[stock].notna() & x.notna()
            if both.sum() < 200:
                continue
            a, b = r[stock][both] - r[stock][both].mean(), x[both] - x[both].mean()
            slope = float((a @ b) / (b @ b))
            out[sector][stock] = [round(slope, 4), round(float((a - slope * b).std()), 5)]
    return out


def sector_shock(holdings: dict[str, float], slopes: dict, sector: str, move: float) -> dict | None:
    """The mix's expected move when `sector` moves by `move`, with a 9-in-10 band for the unexplained part (taken as independent)."""
    table = slopes.get(sector, {})
    had = {i: v for i, v in holdings.items() if i in table and v > 0}
    money = sum(had.values())
    if not money:
        return None
    w = np.array([had[i] / money for i in had])
    expected = float(sum(wi * table[i][0] * move for wi, i in zip(w, had)))
    band = float(1.645 * np.sqrt(sum((wi * table[i][1]) ** 2 for wi, i in zip(w, had))))
    return {"move": expected, "low": expected - band, "high": expected + band, "rupees": expected * money,
            "without": sorted(set(holdings) - set(had)), "covers": money / sum(holdings.values())}
