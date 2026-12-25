"""What could make the next open eventful, using only what is known before 09:00 IST: scheduled results, the last US session,
each stock's own record of large opening gaps after similar US sessions, and its next-day range band. Never a direction."""
import shutil
import subprocess
import time

import pandas as pd

IST = "Asia/Kolkata"
BIG_US_MOVE = 0.01
BIG_GAP = 0.01
OPEN_TIME = pd.Timedelta("09:00:00")


def retry(fetch, tries: int = 4, wait: int = 240, sleep=time.sleep):
    """The US download sometimes returns nothing for a while; four tries 4 minutes apart still finish before 09:00."""
    for attempt in range(tries):
        try:
            return fetch()
        except Exception:
            if attempt == tries - 1:
                raise
            sleep(wait)


def keep_awake(pid: int, which=shutil.which, run=subprocess.Popen):
    """A sleeping Mac pauses the retry waits, so a list could arrive after the open (B-69). Holds off idle sleep, and on mains power system sleep, until `pid` exits (D-029).
    Neither flag keeps a Mac awake with the lid closed."""
    tool = which("caffeinate")
    if tool:
        run([tool, "-is", "-w", str(pid)])


def us_state(spx: pd.DataFrame, as_of: pd.Timestamp) -> dict | None:
    """Last US close published before `as_of`; `spx` has available_time (IST) and close."""
    known = spx[spx.available_time <= as_of].sort_values("available_time")
    if len(known) < 2:
        return None
    return {"move": float(known.close.iloc[-1] / known.close.iloc[-2] - 1), "published": known.available_time.iloc[-1]}


def gap_history(bars: pd.DataFrame, spx: pd.DataFrame) -> pd.DataFrame:
    """Per stock and session: absolute opening gap, and the US move that was already known at that day's 09:00."""
    us = spx.sort_values("available_time")[["available_time", "close"]].copy()
    us["us_move"] = us.close.pct_change()
    frame = bars.sort_values(["instrument_id", "event_time"]).copy()
    frame["gap"] = (frame.open / frame.groupby("instrument_id").close.shift(1) - 1).abs()
    frame["decision"] = (frame.event_time.dt.normalize() + OPEN_TIME).astype("datetime64[ns, Asia/Kolkata]")
    us["available_time"] = us.available_time.astype("datetime64[ns, Asia/Kolkata]")
    merged = pd.merge_asof(frame.sort_values("decision"), us[["available_time", "us_move"]].rename(columns={"available_time": "us_time"}),
                           left_on="decision", right_on="us_time", direction="backward", tolerance=pd.Timedelta(days=4))
    return merged.dropna(subset=["gap", "us_move"])[["instrument_id", "event_time", "gap", "us_move"]]


def build(history: pd.DataFrame, spx: pd.DataFrame, meetings: pd.DataFrame | None, ranges: dict, members, as_of: pd.Timestamp,
          min_days: int = 40) -> dict | None:
    """The list for the session on `as_of`'s date. `history` comes from gap_history; only sessions before that date are used."""
    state = us_state(spx, as_of)
    if state is None:
        return None
    today = as_of.normalize()
    big = abs(state["move"]) >= BIG_US_MOVE
    past = history[(history.event_time < today) & ((history.us_move.abs() >= BIG_US_MOVE) == big)]
    odds = past.assign(hit=past.gap >= BIG_GAP).groupby("instrument_id").hit.agg(["mean", "size"])
    results = set()
    if meetings is not None:
        m = meetings[(meetings.available_time <= as_of) & meetings.is_results & (meetings.meeting_date == today)]
        results = set(m.instrument_id)
    rows = []
    for iid in sorted(members):
        have = iid in odds.index and odds.loc[iid, "size"] >= min_days
        band = ranges.get(iid)
        rows.append({"id": iid, "results_today": iid in results,
                     "big_gap_share": round(float(odds.loc[iid, "mean"]), 3) if have else None,
                     "days": int(odds.loc[iid, "size"]) if have else 0,
                     "range_low": band["low"] if band else None, "range_high": band["high"] if band else None})
    rows.sort(key=lambda r: (not r["results_today"], -(r["big_gap_share"] or 0)))
    return {"session": str(today.date()), "us_move": round(state["move"], 4), "us_published": str(state["published"]),
            "us_big": bool(big), "rows": rows}
