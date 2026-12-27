"""B6 move split into market, sector and own parts; B7 sector tape by half hour; G5 why did this stock move."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.desk.bars import AT, DAY, View, link, mean, quiet_median, view
from nifty_analyser.desk.core import NoData, Store, card, param, signed, symbol_of, table, times
from nifty_analyser.desk.news import COLUMNS, ranked, row


def sectors(store: Store, names: list[str]) -> list[str]:
    path = store.processed / "i500_states.parquet"
    if not path.exists():
        raise NoData("Sector names need the intraday state file (scripts/snapshot_states.py).")
    s = pd.read_parquet(path, columns=["symbol", "sector"]).set_index("symbol").sector
    return [str(s.get(n, "") or "") for n in names]


def split(store: Store, v: View):
    """Return since the previous close, the median stock's (market), the sector's median less the market, and what is left."""
    with np.errstate(invalid="ignore"):
        ret = v.last / v.prev_close - 1
    ret = np.where(np.abs(ret) < 0.25, ret, np.nan)          # a split or bonus is not a move
    market = float(quiet_median(ret, axis=None))
    of = np.array(sectors(store, v.names))
    sector = np.zeros(len(ret))
    for name in set(of) - {""}:
        members = of == name
        if np.isfinite(ret[members]).sum() >= 5:
            sector[members] = quiet_median(ret[members], axis=None) - market
    return ret, market, sector, ret - market - sector, of


@card("why", "Why did this stock move?", "Replay", "Its move split into market, sector and its own part, with what was filed.",
      "Stored 5-minute bars and NSE announcements", (param("symbol", "Stock", "INFY"), DAY, AT))
def why(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s = symbol_of(symbol)
    v = view(store, day, at)
    j = v.idx(s)
    ret, market, sector, own, of = split(store, v)
    if not np.isfinite(ret[j]):
        raise NoData(f"No comparable move is stored for {s}.")
    docs = store.filings()
    docs = docs[(docs.symbol == s) & (docs["at"].dt.strftime("%Y-%m-%d") >= v.cube.days[v.i - 1]) & (docs["at"].dt.strftime("%Y-%m-%d %H:%M") <= v.asof[:16])]
    found = ranked(store, docs) if len(docs) else []
    tiles = [["Since previous close", signed(float(ret[j])), s], ["Market part", signed(market), "median stock"],
             ["Sector part", signed(float(sector[j])), str(of[j]) or "no sector"], ["Own part", signed(float(own[j])), "what is left"],
             ["Range vs usual", times(float(mean(v.range_x[:, [j]], axis=None))), "this session"]]
    return {"asof": v.asof, "tiles": tiles, "tables": [table(COLUMNS, [row(store, x) for x in found], "Filed since the previous session")],
            "notes": ["The split is arithmetic, not a cause. A filing near a move did not necessarily make it."]}


@card("tape", "Sector tape by half hour", "Replay", "Which sectors moved against the market, half hour by half hour.",
      "Stored 5-minute bars", (DAY, AT))
def tape(store: Store, day: str = "", at: str = "") -> dict:
    v = view(store, day, at)
    ends = list(range(6, v.n + 1, 6))
    if not ends:
        raise NoData("Half an hour of bars is needed.")
    of = np.array(sectors(store, v.names))
    groups = [g for g in sorted(set(of) - {""}) if (of == g).sum() >= 5]
    marks = [v.prev_close] + [pd.DataFrame(v.close[:e]).ffill().iloc[-1].to_numpy() for e in ends]
    moves = []
    for a, b in zip(marks, marks[1:]):
        with np.errstate(invalid="ignore"):
            r = b / a - 1
        r = np.where(np.abs(r) < 0.25, r, np.nan)
        moves.append({g: float(quiet_median(r[of == g], axis=None) - quiet_median(r, axis=None)) for g in groups})
    heads = [f"to {(555 + 5 * e) // 60:02d}:{(555 + 5 * e) % 60:02d}" for e in ends]
    order = sorted(groups, key=lambda g: -moves[-1][g])
    return {"asof": v.asof, "tables": [table(["Sector", *heads], [[g, *(signed(m[g]) for m in moves)] for g in order])],
            "notes": ["Median stock of the sector less the median stock of all, within each half hour. The first includes the opening gap.",
                      "Sectors with fewer than 5 names are left out. Past half hours say nothing about the next."]}
