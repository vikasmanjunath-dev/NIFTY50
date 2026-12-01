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


def add_missing_sessions(frame: pd.DataFrame, instrument_id: str, path=None) -> pd.DataFrame:
    """Insert exchange bars for days the vendor lacks, brought onto the vendor's adjusted basis through the close of a
    later day both have. Does nothing once the vendor has the day."""
    path = path or MISSING_PATH
    if not path.exists():
        return frame
    extra = pd.read_parquet(path)
    days = frame.event_time.dt.strftime("%Y-%m-%d")
    added = []
    for r in extra[extra.instrument_id == instrument_id].itertuples():
        anchor = frame.close[days == r.anchor_day]
        if r.day in set(days) or anchor.empty:
            continue
        factor = anchor.iloc[0] / r.anchor_close
        shares = factor if factor < 0.8 else 1.0                      # a split or bonus since; dividends leave volume alone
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
    return pd.concat([frame, new], ignore_index=True).sort_values("event_time").reset_index(drop=True)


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
