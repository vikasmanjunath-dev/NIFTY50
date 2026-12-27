"""Replay of a past session, bar by bar (T-193, KR8.5): the same state tables the live panels read, as they stood after each completed 5-minute bar.

`store_day` writes every bar's snapshot of one session to <folder>/YYYY-MM-DD.parquet (long format, one row per name per bar end).
`frame` reads one bar back. `verify_day` recomputes every snapshot from data cut at that bar and compares it with the stored one: a stored value
that used a later bar, or a code change that moved a number, shows up as a mismatch. Read-only and local (D-014)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST, slots
from nifty_analyser.data.timestamps import write_parquet_atomic
from nifty_analyser.features import intraday_state as st

ENDS = [f"{(int(s[:2]) * 60 + int(s[3:]) + 5) // 60:02d}:{(int(s[:2]) * 60 + int(s[3:]) + 5) % 60:02d}" for s in slots("5m")]   # 09:20 ... 15:30


def _path(folder: Path, day: str) -> Path:
    if len(day) != 10 or day[4] != "-" or day[7] != "-" or not day.replace("-", "").isdigit():
        raise ValueError("day must look like 2026-12-18")
    return Path(folder) / f"{day}.parquet"


def _asof(day: str, end: str) -> pd.Timestamp:
    return pd.Timestamp(f"{day} {end}", tz=IST)


def store_day(ctx: st.Context, today: pd.DataFrame, folder: Path) -> int:
    """Snapshot after every bar of the session; returns rows written."""
    frames = []
    for end in ENDS:
        snap = st.snapshot(ctx, today, _asof(ctx.day, end))
        if len(snap):
            frames.append(snap.assign(replay_end=end))
    if not frames:
        return 0
    Path(folder).mkdir(parents=True, exist_ok=True)
    out = pd.concat(frames, ignore_index=True)
    write_parquet_atomic(out, _path(folder, ctx.day))     # the server may be reading this day
    return len(out)


def bar_ends(folder: Path, day: str) -> list[str]:
    f = _path(folder, day)
    return sorted(pd.read_parquet(f, columns=["replay_end"]).replay_end.unique()) if f.exists() else []


def frame(folder: Path, day: str, end: str) -> pd.DataFrame:
    """The stored state table after the bar that completed at `end` (HH:MM); empty when that day or bar is not stored."""
    f = _path(folder, day)
    if not f.exists():
        return pd.DataFrame()
    return pd.read_parquet(f, filters=[("replay_end", "==", end)]).drop(columns="replay_end").reset_index(drop=True)


def verify_day(ctx: st.Context, today: pd.DataFrame, folder: Path, rtol: float = 1e-9) -> dict:
    """Recompute each stored bar's snapshot from data cut at that bar and compare every cell."""
    compared = wrong = bars = 0
    first = None
    for end in bar_ends(folder, ctx.day):
        asof = _asof(ctx.day, end)
        stored = frame(folder, ctx.day, end).set_index("symbol").sort_index()
        cut = today[pd.to_datetime(today.event_time).dt.tz_convert(IST) + st.STEP <= asof]
        again = st.snapshot(ctx, cut, asof).set_index("symbol").sort_index()
        bars += 1
        if list(stored.index) != list(again.index) or list(stored.columns) != list(again.columns):
            wrong += max(len(stored), len(again), 1)
            first = first or {"bar": end, "problem": "rows or columns differ"}
            continue
        for col in stored.columns:
            a, b = stored[col].to_numpy(), again[col].to_numpy()
            if a.dtype.kind in "fc" or b.dtype.kind in "fc":
                same = np.isclose(a.astype(float), b.astype(float), rtol=rtol, atol=1e-12, equal_nan=True)
            else:
                same = (a == b) | (pd.isna(a) & pd.isna(b))
            compared += len(same)
            if (~same).any():
                wrong += int((~same).sum())
                first = first or {"bar": end, "column": col, "symbol": str(stored.index[int(np.flatnonzero(~same)[0])])}
    return {"day": ctx.day, "bars": bars, "cells_compared": compared, "mismatches": wrong, "first_mismatch": first, "ok": wrong == 0 and bars > 0}
