"""F3: what the digest listed on past mornings, and whether those stocks then had a wide day. Recomputed from stored filings and prices."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import IST, NoData, Store, card, number, param, table
from nifty_analyser.desk.digest import previous_close, worth
from nifty_analyser.desk.news import ranked
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci

WIDE = 1.5
SINCE = "2026-11-14"          # the day after the study holdout ends


def widths(store: Store) -> pd.DataFrame:
    """day x symbol: the day's range over the median of the previous 60 (at least 20)."""
    path = store.processed / "m500_days.parquet"
    if not path.exists():
        raise NoData("No Nifty 500 daily prices are stored.")
    d = pd.read_parquet(path, columns=["symbol", "event_time", "open", "high", "low"])
    d["day"] = d.event_time.dt.strftime("%Y-%m-%d")
    w = d.assign(width=(d.high - d.low) / d.open).drop_duplicates(["day", "symbol"]).pivot(index="day", columns="symbol", values="width").sort_index()
    return w / w.shift().rolling(60, min_periods=20).median()


@card("trackrecord", "How the digest has done", "News", "Of the stocks listed before the open, how many then had a wide day.",
      "NSE announcements and daily prices (stored)", (param("sessions", "Sessions back", "20", "number"),))
def trackrecord(store: Store, sessions="20") -> dict:
    n = int(number(sessions, "Sessions back", 1, 60))
    x = widths(store)
    days = [d for d in x.index if SINCE < d < str(store.now.date())][-n:]
    docs = store.filings()
    rows, hits, listed, base = [], 0, 0, []
    gaps, gap_days = [], []
    for day in days:
        window = docs[(docs["at"] >= previous_close(store, day)) & (docs["at"] < pd.Timestamp(f"{day} 09:15", tz=IST))]
        if not len(window):
            continue          # nothing received that night: a gap in the feed is not an empty digest
        names = list(dict.fromkeys(e["symbol"] for e in worth(ranked(store, window))[:15]))
        got = x.loc[day].reindex(names).dropna()
        all_ = x.loc[day].dropna()
        if not len(got) or not len(all_):
            continue
        wide, share = int((got >= WIDE).sum()), float((all_ >= WIDE).mean())
        hits, listed = hits + wide, listed + len(got)
        base.append((share, len(got)))
        gaps += list((got >= WIDE).astype(float) - share)
        gap_days += [day] * len(got)
        rows.append([day, str(len(got)), str(wide), f"{wide / len(got):.0%}", f"{share:.0%}"])
    if not rows:
        raise NoData("No past session has both stored filings and prices for the listed stocks.")
    chance = sum(s * k for s, k in base) / listed
    gap, low, high = day_block_bootstrap_ci(gaps, gap_days)
    points = lambda v: f"{v * 100:+.0f}".replace("-", "−")
    spread = f"likely {points(low)} to {points(high)}, n={len(rows)} days" if len(rows) >= 10 else f"too few days (n={len(rows)}) for a range"
    return {"asof": days[-1], "tiles": [["Listed stocks with a wide day", f"{hits / listed:.0%}", f"{hits} of {listed}"],
                                       ["Any stock, same days", f"{chance:.0%}", "weighted the same way"], ["Listed minus any stock", f"{points(gap)} points", spread], ["Sessions", str(len(rows)), f"wide: {WIDE}× its usual range"]],
            "tables": [table(["Session", "Listed", "Wide", "Share", "All stocks"], rows[::-1])],
            "notes": ["Recomputed with today's rules and stored filings, so it is not a record of what you were shown and can flatter the rules.",
                      "A few weeks is a small sample. Wide means a big range in either direction."]}
