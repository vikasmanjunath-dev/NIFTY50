"""Known corporate-action breaks that the price vendor leaves in its adjusted series (B-43).

Each entry: the first day on the new basis, and the factor that brings earlier prices onto it. A correction applies only
while the break is actually there, so it switches itself off if the vendor repairs its data."""
from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)
# TRENT: bonus (ex-date June 2026) applied by the vendor only from 1 January 2026.
# TATAMOTORS: demerger of the commercial-vehicle business; the fall is not a market loss. Factor = the opening gap.
BREAKS = {"NSE:TRENT": ("2026-01-01", 1 / 1.5, True), "NSE:TATAMOTORS": ("2025-10-14", 0.605373, False)}
UNEXPLAINED_GAP = 0.25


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
