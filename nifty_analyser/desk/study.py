"""C4 event study, C3 luck meter and C7 sessions like today. History to 2025-11-13 only: the holdout is never read."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.desk.bars import AT, DAY, clock, view
from nifty_analyser.desk.core import NoData, Store, card, number, param, symbol_of, table, times, day_text, stored

END = "2025-11-13"
CONDITIONS = {"gap wider than": "gap", "volume above (times usual)": "volume", "day range above (times usual)": "range", "close moved more than": "move"}


def daily_panel(store: Store) -> pd.DataFrame:
    """One row per stock-session of the Nifty 50 files up to END, with the condition columns and what came next."""
    if "panel" not in store._cache:
        frames = []
        for path in sorted(store.raw.glob("NSE_*.parquet")):
            if "INDEX" in path.name:
                continue
            d = pd.read_parquet(path, columns=["event_time", "open", "high", "low", "close", "volume"]).sort_values("event_time")
            d = d.assign(on=day_text(d.event_time))
            d = d[d.on <= END]
            prior = lambda s: s.rolling(60, min_periods=20).median().shift(1)  # noqa: E731
            rng = (d.high - d.low) / d.open
            usual = prior(rng)
            f = pd.DataFrame({"day": d.on, "gap": (d.open / d.close.shift() - 1).abs(), "volume": d.volume / prior(d.volume),
                              "range": rng / usual, "move": (d.close / d.close.shift() - 1).abs(), "next": rng.shift(-1) / usual,
                              "week": rng.rolling(5).mean().shift(-5) / usual})
            frames.append(f[(f.move < 0.25) | f.move.isna()])
        if not frames:
            raise NoData("No daily history is stored.")
        store._cache["panel"] = pd.concat(frames, ignore_index=True).dropna()
    return store._cache["panel"]


def luck(panel: pd.DataFrame, chosen: np.ndarray, column: str, draws: int = 1000) -> int:
    """How many of `draws` random picks were as wide as the chosen days, each keeping the chosen days' count on every date."""
    want = float(np.median(panel[column].to_numpy()[chosen]))
    days = panel.day.to_numpy()
    values = panel[column].to_numpy()
    picked = pd.Series(days[chosen]).value_counts()
    rows = panel.groupby("day", sort=False).indices           # one pass, not one comparison of the whole panel per date (B-301)
    pools = {d: values[rows[d]] for d in picked.index}
    rng = np.random.default_rng(0)
    sample = np.concatenate([rng.choice(pools[d], (draws, n)) for d, n in picked.items()], axis=1)
    return int((np.median(sample, axis=1) >= want).sum())


@card("eventstudy", "What followed, and was it luck?", "Research", "Pick a condition and see how wide the next day and week were, against random picks.",
      "Nifty 50 daily bars, 2021 to 2025-11-13",
      (param("when", "Sessions where the", "volume above (times usual)", "select", list(CONDITIONS)), param("than", "Value (2% is written 0.02)", "3", "number", lo=0, hi=1000)))
def event_study(store: Store, when: str = "volume above (times usual)", than="3") -> dict:
    if when not in CONDITIONS:
        raise NoData("Choose one of the conditions.")
    bar = number(than, "Value", 0, 1000)
    p = daily_panel(store)
    chosen = (p[CONDITIONS[when]] > bar).to_numpy()
    n, days = int(chosen.sum()), p.day[chosen].nunique()
    if n < 30 or days < 20:
        raise NoData(f"Only {n} cases on {days} dates: too few to say anything.")
    if n > len(p) / 2:
        raise NoData("That condition matches most sessions, so there is nothing to compare. Raise the value.")
    rows = []
    for column, name in (("next", "Next day"), ("week", "Next five days, average")):
        hit = luck(p, np.flatnonzero(chosen), column)
        q = p[column][chosen].quantile([0.25, 0.5, 0.75])
        rows.append([name, times(q[0.5]), f"{times(q[0.25])} to {times(q[0.75])}", times(p[column].median()), f"{hit} of 1,000"])
    return {"asof": END, "tiles": [["Cases", f"{n:,}", f"on {days:,} dates"]],
            "tables": [table(["After", "Median range vs usual", "Middle half", "All sessions", "Random picks at least as wide"], rows)],
            "notes": ["Range only: this tool does not report which way prices went.",
                      "Random picks use the same dates, so a wild market day cannot flatter the condition.",
                      "Trying many values and keeping the best one makes luck look like skill."]}


@card("analogs", "Sessions like today", "Research", "Past sessions of this stock that began most like today, and how wide the rest was.",
      "Today from stored bars; past from research bars to 2025-11-13 (58 large stocks)", (param("symbol", "Stock", "INFY"), DAY, AT))
def analogs(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s = symbol_of(symbol)
    v = view(store, day, at)
    j = v.idx(s)
    k = v.n
    if k < 6 or k > 69:
        raise NoData("Choose a time between 09:45 and 15:00.")
    if ("past", s) not in store._cache:
        files = sorted((store.raw / "intraday_research" / "interval=5m").glob("*.parquet"))
        files = [f for f in files if f.stem <= END[:7]]
        if not files:
            raise NoData("The research bars are not stored on this computer.")
        d = pd.concat([pd.read_parquet(f, columns=["symbol", "event_time", "open", "high", "low", "close"], filters=[("symbol", "in", [s, stored(s), f"NSE:{s}"])]) for f in files])
        d = d[day_text(d.event_time) <= END].sort_values("event_time")
        t = d.event_time.dt.tz_convert("Asia/Kolkata")
        d = d.assign(day=t.dt.strftime("%Y-%m-%d"), slot=(t.dt.hour * 60 + t.dt.minute - 555) // 5)
        d = d[d.slot.between(0, 74)].drop_duplicates(["day", "slot"])
        store._cache[("past", s)] = {c: d.pivot(index="day", columns="slot", values=c).reindex(columns=range(75)) for c in ("open", "high", "low", "close")}
    past = store._cache[("past", s)]
    if len(past["close"]) < 100:
        raise NoData(f"Too few past sessions are stored for {s}.")
    path = lambda closes, first: closes / first - 1  # noqa: E731
    mine = path(pd.Series(v.close[:k, j]).ffill().to_numpy(), float(v.day_open[j]))
    theirs = path(past["close"].iloc[:, :k].ffill(axis=1).to_numpy(), past["open"][0].to_numpy()[:, None])
    far = np.sqrt(np.nanmean((theirs - mine) ** 2, axis=1))
    near = np.argsort(np.where(np.isfinite(far), far, np.inf))[:50]
    hi, lo, op = past["high"].to_numpy(), past["low"].to_numpy(), past["open"][0].to_numpy()
    rest = (np.nanmax(hi[near, k:], axis=1) - np.nanmin(lo[near, k:], axis=1)) / op[near]
    every = (np.nanmax(hi[:, k:], axis=1) - np.nanmin(lo[:, k:], axis=1)) / op
    q = np.nanquantile(rest, [0.2, 0.5, 0.8])
    price = float(v.last[j])
    rows = [[past["close"].index[i], f"{rest[n] * 100:.2f}%"] for n, i in enumerate(near[:15])]
    return {"asof": v.asof, "tiles": [["Range that followed, median", f"{q[1] * 100:.2f}%", f"about ₹{q[1] * price:,.1f} at today's price"],
                                      ["Middle 6 in 10", f"{q[0] * 100:.2f}% to {q[2] * 100:.2f}%", "of the 50 nearest"],
                                      ["All sessions, median", f"{np.nanmedian(every) * 100:.2f}%", f"n={len(every)}"]],
            "tables": [table(["Nearest past sessions", f"Range after {clock(k)}"], rows)],
            "notes": ["Likeness is the shape of the price path so far. Only the width that followed is shown, not the direction.",
                      "If the median is close to the all-sessions figure, the likeness told you nothing."]}
