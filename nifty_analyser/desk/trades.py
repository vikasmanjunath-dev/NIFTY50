"""E4-E7 and D8 from your own trade book: read in memory, never written to disk."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.data.intraday_bars import action_factors
from nifty_analyser.desk.bars import cube
from nifty_analyser.desk.core import NoData, Store, card, money, param, pct, table
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci
from nifty_analyser.features import journal_pairs as jp
from nifty_analyser.features import journal_summary as js
from nifty_analyser.ops.renames import renames
from nifty_analyser.ops.tradebook import MAX_BYTES

BOOK = param("book", "Trade book CSV (symbol, trade_date, trade_type, quantity, price)", "", "file")


HELP = ("A CSV with the columns symbol, trade_date, trade_type (buy or sell), quantity and price. "
        "order_execution_time, if present, adds time-of-day figures.")
# made up, in the columns the reader accepts, so the upload can be tried
SAMPLE = """symbol,trade_date,trade_type,quantity,price,order_execution_time
INFY,2026-12-21,buy,10,1500.00,2026-12-21T09:32:00
INFY,2026-12-21,sell,10,1506.50,2026-12-21T10:05:00
TCS,2026-12-21,sell,5,3200.00,2026-12-21T11:10:00
TCS,2026-12-21,buy,5,3212.00,2026-12-21T13:40:00
INFY,2026-12-22,buy,20,1490.00,2026-12-22T09:20:00
INFY,2026-12-22,sell,20,1481.00,2026-12-22T09:48:00
"""


def read(book: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not str(book).strip():
        raise NoData("Choose your trade book file. It is read on this computer and not saved.")
    if len(book) > MAX_BYTES:
        raise NoData("The file is too large.")
    try:
        fills = jp.parse(book)
        trips, _ = jp.pair(fills)
    except (ValueError, KeyError) as exc:
        raise NoData(f"The file could not be read: {exc}") from None
    return fills, trips


def nth_of_day(trips: pd.DataFrame) -> pd.DataFrame:
    return trips.sort_values(["day", "entry_time"]).assign(nth=lambda t: t.groupby("day").cumcount() + 1)


def after(trips: pd.DataFrame) -> list[list]:
    """What the next trade looks like after a loss and after a gain, same day: its size and the pause before it."""
    t = trips.dropna(subset=["entry_time", "exit_time"]).sort_values(["day", "entry_time"]).copy()
    g = t.groupby("day")
    t["prev_net"], prev_exit = g.net.shift(), g.exit_time.shift()
    t["pause"] = (pd.to_datetime(t.entry_time) - pd.to_datetime(prev_exit)).dt.total_seconds() / 60
    t["value"] = t.qty * t.entry
    rows = []
    for name, part in (("after a loss", t[t.prev_net < 0]), ("after a gain", t[t.prev_net > 0])):
        rows.append([name, str(len(part)), "–" if not len(part) else money(part.value.median()),
                     "–" if not part.pause.notna().any() else f"{part.pause.clip(lower=0).median():.0f} min", money(part.net.mean()) if len(part) else "–"])
    return rows


@card("mytrades", "Your patterns", "Your trades", "Time of day, how many trades a day, and what you do after a loss.",
      "Your trade book; charges from features/intraday_costs.py", (BOOK,))
def mine(store: Store, book: str = "") -> dict:
    _, trips = read(book)
    if not len(trips):
        raise NoData("No intraday round trips are in the file.")
    total = js.summary(trips)
    buckets = js.by_bucket(trips)
    hours = [[r.bucket, str(r.n), money(r.mean_net), "–" if r.low is None else f"{money(r.low)} to {money(r.high)}", pct(r.win_share, 0), "too few to judge" if r.thin else ""]
             for r in buckets.itertuples()]
    t = nth_of_day(trips)
    order = []
    for name, part in (("1st to 3rd", t[t.nth <= 3]), ("4th to 8th", t[t.nth.between(4, 8)]), ("9th onwards", t[t.nth >= 9])):
        if len(part):
            by_day = part.groupby("day").net.sum()
            order.append([name, str(len(part)), money(part.net.sum()), f"{int((by_day < 0).sum())} of {len(by_day)} days"])
    over = js.overtrading(trips)
    gross_wins = trips.gross.clip(lower=0).sum()
    facts = [f"Charges took {money(total['charges'])}" + (f", {total['charges'] / gross_wins:.0%} of what winning trades made." if gross_wins > 0 else "."),
             f"{over['quick_reentries_after_loss']} times you re-entered the same stock within 15 minutes of a loss."]
    # trying several windows finds a bad one by luck, so each needs a range as much stricter as the number tried (Bonferroni)
    named = trips.assign(bucket=trips.entry_time.map(js.bucket_of))
    solid = [r for r in buckets[~buckets.thin].itertuples()
             if day_block_bootstrap_ci(named[named.bucket == r.bucket].net, named[named.bucket == r.bucket].day, alpha=0.05 / len(buckets))[2] < 0]
    if solid:
        worst = min(solid, key=lambda r: r.mean_net)
        facts.append(f"The {worst.bucket} window averaged {money(worst.mean_net)} a trade over {worst.n} trades, below zero even after allowing for "
                     f"{len(buckets)} windows being tried. See whether it repeats in your next file.")
    else:
        facts.append("No time of day is clearly worse than chance in this file.")
    return {"asof": str(trips.day.max())[:10], "tiles": [["Round trips", str(total["n"]), f"{total['days']} days"], ["After charges", money(total["net"]), f"before: {money(total['gross'])}"],
                      ["Mean per trade", money(total["mean_net"]), "too few to judge" if total["thin"] else f"{money(total['low'])} to {money(total['high'])}"]],
            "tables": [table(["Entry window", "Trades", "Mean after charges", "Likely range of the mean", "Winners", "Note"], hours, "By time of day"),
                       table(["Trade of the day", "Trades", "After charges", "Losing days"], order, "First trades against later ones"),
                       table(["Next trade", "Cases", "Median size", "Median pause", "Mean after charges"], after(trips), "What follows a loss or a gain")],
            "notes": facts + ["A range that includes zero means the difference could be luck."]}


@card("execution", "Execution report card", "Your trades", "Your fill prices against the day's average price for the same stock.",
      "Your trade book and stored 5-minute bars", (BOOK,))
def execution(store: Store, book: str = "") -> dict:
    fills, _ = read(book)
    c = cube(store)
    path = store.raw / "corporate_actions.json"
    splits = action_factors(path) if path.exists() else None
    rows, cost, value, restated = [], 0.0, 0.0, 0
    moved, left = renames(store.raw), []
    for (sym, day, side), g in fills.groupby(["symbol", "day", "side"]):
        # a trade made before a rename is under the old symbol; the bars may be stored under either
        names = [sym] + ([moved[sym][0]] if sym in moved and day < moved[sym][1] else [])
        found = None
        if day in c.days:
            for name in (n for n in names if n in c.names):
                h, low, cl, vol = (x[c.days.index(day), :, c.names.index(name)] for x in (c.high, c.low, c.close, c.volume))
                if (vol > 0).sum() >= 30:
                    found = vol > 0
                    break
        if found is None:
            left.append(f"{sym} {day}")
            continue
        ok = found
        vwap = float(((h + low + cl)[ok] / 3 * vol[ok]).sum() / vol[ok].sum())
        mine = float((g.qty * g.price).sum() / g.qty.sum())
        if splits is not None:      # bars fetched after a split are restated: use whichever basis matches them
            later = splits[(splits.symbol.astype(str).str.split(":").str[-1].isin(names)) & (pd.to_datetime(splits.ex_date).dt.strftime("%Y-%m-%d") > str(day)[:10])]
            f = float(later.factor.prod())
            if abs(mine * f / vwap - 1) < abs(mine / vwap - 1):
                mine, restated = mine * f, restated + 1
        worse = (mine / vwap - 1) * side          # paying more, or receiving less, than the day's average
        amount = float((g.qty * g.price).sum())
        cost, value = cost + worse * amount, value + amount
        rows.append([day, sym, "bought" if side > 0 else "sold", f"{mine:,.2f}", f"{vwap:,.2f}", f"{worse * 1e4:+.1f} bps".replace("-", "−")])
    if not rows:
        raise NoData(f"None of the fills fall on a stored session ({c.days[0]} to {c.days[-1]}).")
    avg = cost / value * 1e4
    return {"asof": str(fills.day.max())[:10], "tiles": [["Against the day's average", f"{avg:+.1f} bps".replace("-", "−"), "positive is a worse price"], ["Fills compared", str(len(rows)), "stock-days and sides"]],
            "tables": [table(["Day", "Stock", "Side", "Your average", "Day's average", "Worse by"], rows[-100:])],
            "notes": ["The day's average is estimated from 5-minute bars, without the opening bar (the feed gives it no volume).",
                      "Beating or missing it once means little; look for a steady gap."]
            + ([f"{restated} averages of yours are restated for a later split or bonus, to match the stored bars."] if restated else [])
            + ([f"Left out, no stored bars for that stock and day ({len(left)}): {', '.join(left[:5])}{' and more' if len(left) > 5 else ''}."] if left else [])}
