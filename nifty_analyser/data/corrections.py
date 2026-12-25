"""Known corporate-action breaks that the price vendor leaves in its adjusted series (B-43).

Each entry: the first day on the new basis, and the factor that brings earlier prices onto it. A correction applies only
while the break is actually there, so it switches itself off if the vendor repairs its data."""
from __future__ import annotations

import logging

import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.timestamps import eod_bar_available_time, to_ist

logger = logging.getLogger(__name__)
# TRENT: bonus (ex-date June 2026) applied by the vendor only from 1 January 2026.
# TATAMOTORS: demerger of the commercial-vehicle business; the fall is not a market loss. Factor = the opening gap.
BREAKS = {"NSE:TRENT": ("2026-01-01", 1 / 1.5, True), "NSE:TATAMOTORS": ("2025-10-14", 0.605373, False)}
UNEXPLAINED_GAP = 0.25
MISSING_PATH = DATA_RAW_DIR / "missing_sessions.parquet"   # scripts/backfill_missing_session.py (B-44)


def placeholder_bars(frame: pd.DataFrame) -> pd.Series:
    """The vendor's stand-in for a day it has no trades for: one price for open, high, low and close, and no volume (B-104)."""
    return (frame.open == frame.high) & (frame.high == frame.low) & (frame.low == frame.close) & (frame.volume == 0)


def add_missing_sessions(frame: pd.DataFrame, instrument_id: str, path=None) -> pd.DataFrame:
    """Insert exchange bars for days the vendor lacks or serves as a placeholder, brought onto the vendor's adjusted basis
    through the close of a later day both have. Does nothing once the vendor has a real bar for the day."""
    path = path or MISSING_PATH
    if not path.exists():
        return frame
    extra = pd.read_parquet(path)
    days = frame.event_time.dt.strftime("%Y-%m-%d")
    real = frame.close.notna() & ~placeholder_bars(frame)
    added = []
    for r in extra[extra.instrument_id == instrument_id].itertuples():
        anchor = frame.close[real & (days == r.anchor_day)]
        if r.day in set(days[real]) or anchor.empty:
            continue
        factor = anchor.iloc[0] / r.anchor_close
        basis = factor
        change_day, price_factor, shares_changed = BREAKS.get(instrument_id, (None, 1.0, True))
        if not shares_changed and r.day < change_day:
            basis /= price_factor                                     # a demerger moved earlier prices, not the share count
        shares = basis if basis < 0.8 else 1.0                        # a split or bonus since; dividends leave volume alone
        added.append({"instrument_id": instrument_id, "event_time": to_ist(pd.Timestamp(r.day)),
                      "available_time": eod_bar_available_time(r.day), "source_id": "nse_sec_bhavdata_full", "revision_id": "v1",
                      "quality_flag": "PASS", "missing_reason": None, "volume": r.volume / shares,
                      **{c: getattr(r, c) * factor for c in ("open", "high", "low", "close")}})
    if not added:
        return frame
    new = pd.DataFrame(added)
    for c in ("event_time", "available_time"):
        if c in frame:   # match the zone type, or the joined column stops being datetimes
            new[c] = pd.to_datetime(new[c], utc=True).astype(pd.DatetimeTZDtype("ns", frame.event_time.dt.tz))
        else:
            new = new.drop(columns=c)
    new = new.reindex(columns=frame.columns)
    frame = frame[~days.isin(new.event_time.dt.strftime("%Y-%m-%d"))]          # its blank bar, if it served one
    return pd.concat([frame, new], ignore_index=True).sort_values("event_time").reset_index(drop=True)


def keep_dropped_sessions(new: pd.DataFrame, path, window_days: int = 20) -> pd.DataFrame:
    """The vendor sometimes drops a recent session it served before (B-47). Carry those bars over from the saved file,
    on the new download's adjusted basis. Only recent dates: a truncated download must still fail the length check."""
    if not path.exists() or new.empty:
        return new
    old = pd.read_parquet(path)
    day = lambda f: pd.to_datetime(f.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    old_days, new_days = day(old), day(new)
    served = new.close.notna()
    floor = str((pd.Timestamp(new_days.max()) - pd.Timedelta(days=window_days)).date())
    lost = old[(old_days >= floor) & ~old_days.isin(set(new_days[served])) & (old.quality_flag == "PASS")]
    rows = []
    for i, row in lost.iterrows():
        before = new_days[served & (new_days < old_days[i]) & new_days.isin(set(old_days[old.close.notna()]))]
        if before.empty:
            continue
        factor = new.close[new_days == before.max()].iloc[0] / old.close[old_days == before.max()].iloc[0]
        row = row.copy()
        row[["open", "high", "low", "close"]] *= factor
        rows.append(row)
    if not rows:
        return new
    logger.warning("%s: vendor no longer serves %s; kept the saved bars", path.name, ", ".join(old_days[lost.index]))
    back = pd.DataFrame(rows).reindex(columns=new.columns)
    for c in ("event_time", "available_time"):
        if c in new:
            back[c] = pd.to_datetime(back[c], utc=True).astype(pd.DatetimeTZDtype("ns", new.event_time.dt.tz))
    new = new[~new_days.isin(set(old_days[lost.index]))]
    return pd.concat([new, back.astype({c: new[c].dtype for c in ("open", "high", "low", "close")})],
                     ignore_index=True).sort_values("event_time").reset_index(drop=True)


def correct_breaks(frame: pd.DataFrame, instrument_id: str) -> pd.DataFrame:
    """`frame` is one instrument's bars sorted by event_time."""
    out = frame.copy()
    if instrument_id in BREAKS:
        day, factor, shares_changed = BREAKS[instrument_id]
        at = out.index[out.event_time.dt.strftime("%Y-%m-%d") == day]
        if len(at) and (i := out.index.get_loc(at[0])) > 0:
            gap = out.open.iloc[i] / out.close.iloc[i - 1]
            if abs(gap / factor - 1) < 0.02:
                before = out.index[:i]
                out.loc[before, ["open", "high", "low", "close"]] *= factor
                if shares_changed:
                    out["volume"] = out.volume.astype(float)
                    out.loc[before, "volume"] /= factor
    gaps = out.open / out.close.shift() - 1
    for day in out.event_time[gaps.abs() > UNEXPLAINED_GAP]:
        logger.warning("%s: opening gap over %d%% on %s; check for a corporate action", instrument_id, UNEXPLAINED_GAP * 100, day.date())
    return out
