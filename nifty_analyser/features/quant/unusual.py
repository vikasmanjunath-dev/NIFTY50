"""How unusual today's move and volume are, for each name in the price store (T-305). A percentile against the name's own earlier
sessions and, for the move, against the other names that day. It says how rare, not what to do. Only rows up to `as_of` are read."""
from __future__ import annotations

import pandas as pd

LOOKBACK = 250
MIN_HISTORY = 60


def _rank(history: pd.Series, today: float) -> float:
    """Share of earlier values below today's, ties counted half."""
    return float(((history < today).sum() + 0.5 * (history == today).sum()) / len(history))


def unusual(bars: pd.DataFrame, as_of=None) -> pd.DataFrame:
    """`bars`: bars500 rows (symbol, event_time, ret, volume, suspect, segment). One row per index member priced on `as_of` (default: newest day):
    move_pct / volume_pct against its last LOOKBACK sessions since any unpriced action, move_rank across the names listed."""
    columns = ["symbol", "as_of", "move", "move_pct", "volume_pct", "n", "move_rank"]
    if as_of is not None:
        bars = bars[bars.event_time <= pd.Timestamp(as_of, tz=bars.event_time.dt.tz)]
    if bars.empty:
        return pd.DataFrame(columns=columns)
    day = bars.event_time.max()
    out = []
    for symbol, g in bars.sort_values("event_time").groupby("symbol"):
        last = g.iloc[-1]
        bad = g.suspect.fillna(False).astype(bool)
        if last.event_time != day or pd.isna(last.segment) or bad.iloc[-1] or pd.isna(last.ret):
            continue
        if bad.any():   # prices and volumes before an unpriced action are on another basis
            g = g[g.event_time > g.event_time[bad].max()]
        past = g.iloc[:-1].tail(LOOKBACK)
        moves, volumes = past.ret.dropna().abs(), past.volume.dropna()
        if len(moves) < MIN_HISTORY or len(volumes) < MIN_HISTORY:
            continue
        out.append(dict(symbol=symbol, as_of=day.strftime("%Y-%m-%d"), move=float(last.ret), move_pct=_rank(moves, abs(last.ret)),
                        volume_pct=None if pd.isna(last.volume) else _rank(volumes, last.volume), n=len(moves)))
    table = pd.DataFrame(out, columns=columns)
    table["move_rank"] = table.move.abs().rank(pct=True)
    return table
