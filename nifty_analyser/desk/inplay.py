"""B1 stocks in play at 09:30 and B9 the surprise board, B10 unusual quiet."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.desk.bars import DAY, AT, View, clock, link, mean, view
from nifty_analyser.desk.core import IST, NoData, Store, card, signed, table, times
from nifty_analyser.desk.news import ranked
from nifty_analyser.desk.session import regime


def first_quarter(v: View):
    """Multiples of usual over 09:15-09:30. The 09:15 bar carries no volume in this feed, so volume uses the next two bars."""
    if v.n < 3:
        raise NoData("The board appears once the 09:30 bar is complete.")
    xr, xv = mean(v.range_x[:3]), mean(v.volume_x[1:3])
    return xr, xv, np.sqrt(xr * xv)


def news_today(store: Store, v: View) -> dict[str, str]:
    try:
        docs = store.filings()
    except NoData:
        return {}
    close = f"{v.cube.days[v.i - 1]} {regime(v.cube.days[v.i - 1])['close']}"
    start, end = pd.Timestamp(close, tz=IST), pd.Timestamp(f"{v.day} {clock(v.n)}", tz=IST) + pd.Timedelta(minutes=1)
    docs = docs[(docs["at"] >= start) & (docs["at"] < end)]          # since the last close, and only what was out by then
    return {x["symbol"]: x["group"] for x in reversed(ranked(store, docs))} if len(docs) else {}


@card("inplay", "Stocks in play at 09:30", "Replay", "The names with the most unusual first 15 minutes, which tend to stay busy.",
      "Stored 5-minute bars; reports/catalogue_tables.json", (DAY,))
def inplay(store: Store, day: str = "") -> dict:
    v = view(store, day, "09:30")
    xr, xv, both = first_quarter(v)
    order = [j for j in np.argsort(-np.nan_to_num(both, nan=-1)) if np.isfinite(both[j])][:10]
    news = news_today(store, v)
    rows = [[str(k + 1), link(v, j), times(float(xr[j])), times(float(xv[j])), signed(float(v.last[j] / v.prev_close[j] - 1)),
             news.get(v.names[j], "none stored")] for k, j in enumerate(order)]
    t = store.tables.get("in_play", {}).get("volume 09:20-09:30", {}).get("check")
    notes = [f"{int(np.isnan(both).sum())} of {len(v.names)} names are left out for want of {20} earlier sessions of the same slot.",
             "Busy means a wide range. It says nothing about direction."]
    if t:
        notes.insert(0, f"Measured on 58 large stocks in 2025: {t['picked_stayed_busy']:.0%} of the five picks stayed in the day's busiest fifth, "
                        f"against {t['all_names']:.0%} by chance (n={t['days']} days). This board covers about 500 names, where it is untested.")
    return {"asof": v.asof, "tables": [table(["Rank", "Stock", "Range vs usual", "Volume vs usual", "Since previous close", "Filed since last close"], rows)], "notes": notes}


@card("surprise", "Surprise board", "Replay", "Ordered by how unusual the session is for each stock, not by percentage change.",
      "Stored 5-minute bars", (DAY, AT))
def surprise(store: Store, day: str = "", at: str = "") -> dict:
    v = view(store, day, at)
    if v.n < 2:
        raise NoData("Two completed bars are needed.")
    xr, xv = mean(v.range_x[1:]), mean(v.volume_x[1:])
    score = np.sqrt(xr * xv)
    order = [j for j in np.argsort(-np.nan_to_num(score, nan=-1)) if np.isfinite(score[j])][:30]
    rows = [[link(v, j), times(float(score[j])), times(float(xr[j])), times(float(xv[j])), signed(float(v.last[j] / v.prev_close[j] - 1))] for j in order]
    return {"asof": v.asof, "tables": [table(["Stock", "Surprise", "Range vs usual", "Volume vs usual", "Since previous close"], rows)],
            "notes": ["Surprise is the geometric mean of range and volume against the usual for the same minutes. 1.0× is an ordinary session."]}


@card("quiet", "Unusual quiet", "Replay", "Stocks whose range has shrunk far below their usual, some with results meetings ahead.",
      "Stored 5-minute bars and board-meeting notices", (DAY, AT))
def quiet(store: Store, day: str = "", at: str = "") -> dict:
    from nifty_analyser.desk.meetings import announced

    v = view(store, day, at)
    if v.n < 6:
        raise NoData("Half an hour of bars is needed.")
    xr = mean(v.range_x[-12:])
    soon: dict[str, str] = {}
    for k in range(6, -1, -1):
        d = str((np.datetime64(v.day) + k))
        try:
            soon |= dict.fromkeys(announced(store, d, pd.Timestamp(f"{v.day} {clock(v.n)}", tz=IST)), d)
        except NoData:
            break
    order = [j for j in np.argsort(np.nan_to_num(xr, nan=np.inf)) if np.isfinite(xr[j]) and xr[j] <= 0.5]
    rows = [[link(v, j), times(float(xr[j])), soon.get(v.names[j], "none in 7 days")] for j in sorted(order, key=lambda j: v.names[j] not in soon)][:40]
    if not rows:
        raise NoData("No stock is trading at half its usual range or less.")
    return {"asof": v.asof, "tiles": [["At half usual or less", str(len(order)), "over the last hour of bars"]],
            "tables": [table(["Stock", "Range vs usual", "Results meeting"], rows)],
            "notes": ["Names with a results meeting within a week are listed first. Quiet can stay quiet; no break is implied."]}
