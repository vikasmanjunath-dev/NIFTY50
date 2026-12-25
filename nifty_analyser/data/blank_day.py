"""Repair a newest session the price vendor serves blank (volume but no prices), from the NSE daily file (T-349, B-101).

A repair is taken only when the two sources agree on the previous close, so a split, bonus or other adjustment that would
put NSE's raw prices on a different basis is refused, and when the day's move is plausible. A refused name stays blank."""
from __future__ import annotations

import logging

import pandas as pd

from nifty_analyser.data import corrections
from nifty_analyser.data.timestamps import write_parquet_atomic

logger = logging.getLogger(__name__)
SAME_BASIS = 0.002     # vendor and NSE previous close must agree this closely
MAX_MOVE = 0.20        # a larger one-day move in an index member needs a person


def blank_names(frames: dict[str, pd.DataFrame]) -> tuple[str | None, dict[str, tuple[str, float]]]:
    """The newest date across `frames` and, for each name blank on it, its previous (date, close)."""
    last = {i: f.event_time.iloc[-1].strftime("%Y-%m-%d") for i, f in frames.items() if len(f) and "close" in f}
    if not last:
        return None, {}
    day, out = max(last.values()), {}
    for iid, d in last.items():
        f = frames[iid]
        if d == day and pd.isna(f.close.iloc[-1]):
            seen = f[f.close.notna()]
            if len(seen):
                out[iid] = (seen.event_time.iloc[-1].strftime("%Y-%m-%d"), float(seen.close.iloc[-1]))
    return day, out


def safe_rows(day: str, blank: dict[str, tuple[str, float]], nse) -> tuple[pd.DataFrame, dict[str, str]]:
    """Rows to store, and why each other name was refused. `nse(date)` gives that day's exchange rows."""
    today = nse(day).set_index("instrument_id")
    kept, refused, files = [], {}, {}
    for iid, (prev, vendor_close) in blank.items():
        if prev not in files:
            files[prev] = nse(prev).set_index("instrument_id")
        if iid not in today.index or iid not in files[prev].index:
            refused[iid] = "not in the NSE file"
            continue
        anchor = float(files[prev].close[iid])
        if abs(vendor_close / anchor - 1) > SAME_BASIS:
            refused[iid] = f"previous close differs: vendor {vendor_close:g}, NSE {anchor:g}"
        elif abs(float(today.close[iid]) / anchor - 1) > MAX_MOVE:
            refused[iid] = f"move over {MAX_MOVE:.0%}"
        else:
            kept.append({"instrument_id": iid, **today.loc[iid, ["open", "high", "low", "close", "volume"]].to_dict(),
                         "anchor_close": anchor, "day": day, "anchor_day": prev})
    return pd.DataFrame(kept), refused


def repair(frames: dict[str, pd.DataFrame], nse, path=None) -> list[str]:
    """Store exchange bars for the newest day's blank names. Returns the names to ingest again."""
    day, blank = blank_names(frames)
    if not blank:
        return []
    rows, refused = safe_rows(day, blank, nse)
    for iid, why in refused.items():
        logger.warning("%s: %s left blank: %s", day, iid, why)
    if rows.empty:
        return []
    path = path or corrections.MISSING_PATH
    if path.exists():
        old = pd.read_parquet(path)
        rows_all = pd.concat([old[~((old.day == day) & old.instrument_id.isin(rows.instrument_id))], rows], ignore_index=True)
    else:
        rows_all = rows
    write_parquet_atomic(rows_all, path)
    return list(rows.instrument_id)
