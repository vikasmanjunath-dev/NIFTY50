"""Stocks in play, leaders and laggards with the market/sector split for one snapshot (T-188, KR8.3). Descriptive, not a signal (R-18).

Return since the previous close splits exactly into market + sector + own: market = median return of all names; sector = median of the sector's
names minus market (sectors with fewer than `MIN_SECTOR` names get 0 so a tiny group cannot make its own member look sector-driven); own = the rest.
In play = own move beyond `Z` robust deviations of the snapshot's own moves, or volume_z at least `VZ` (when given)."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_SECTOR = 3
Z = 2.0
VZ = 3.0


def decompose(snap: pd.DataFrame) -> pd.DataFrame:
    """snap: symbol, sector, ret (decimal). Returns symbol, sector, ret, market, sector_part, own with ret == market + sector_part + own."""
    x = snap.dropna(subset=["ret"]).copy()
    market = float(x.ret.median()) if len(x) else 0.0
    x["market"] = market
    med = x.groupby("sector").ret.transform("median")
    size = x.groupby("sector").ret.transform("size")
    x["sector_part"] = np.where(size >= MIN_SECTOR, med - market, 0.0)
    x["own"] = x.ret - x.market - x.sector_part
    return x[["symbol", "sector", "ret", "market", "sector_part", "own"]].reset_index(drop=True)


def in_play(snap: pd.DataFrame, top: int = 10) -> dict:
    """-> {'leaders': [...], 'laggards': [...], 'in_play': [...]} by own move. `snap` may carry volume_z."""
    d = decompose(snap)
    if "volume_z" in snap.columns:
        d = d.merge(snap[["symbol", "volume_z"]], on="symbol", how="left")
    else:
        d["volume_z"] = np.nan
    mad = (d.own - d.own.median()).abs().median() * 1.4826
    d["own_z"] = (d.own - d.own.median()) / mad if mad > 0 else 0.0
    play = d[(d.own_z.abs() >= Z) | (d.volume_z >= VZ)]
    cols = ["symbol", "sector", "ret", "own", "own_z", "volume_z"]
    rec = lambda f: f[cols].astype(object).where(f[cols].notna(), None).to_dict("records")  # noqa: E731
    return {"leaders": rec(d.nlargest(top, "own")), "laggards": rec(d.nsmallest(top, "own")), "in_play": rec(play.reindex(play.own_z.abs().sort_values(ascending=False).index))}
