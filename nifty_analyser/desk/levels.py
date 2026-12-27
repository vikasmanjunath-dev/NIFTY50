"""C5 gap card, C6 level-touch odds, B4 range cone, D6 quiet half hours, B3 volume clock."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.desk.bars import AT, DAY, View, clock, view
from nifty_analyser.desk.core import NoData, Store, card, money, param, pct, signed, symbol_of, table, times, stored
from nifty_analyser.desk.session import regime

SYMBOL = param("symbol", "Stock", "INFY")


def stock(store: Store, symbol: str, day: str, at: str) -> tuple[str, View, int]:
    s = symbol_of(symbol)
    v = view(store, day, at)
    j = v.idx(s)
    if not np.isfinite(v.last[j]):
        raise NoData(f"{s} has no bar on {v.day} by {clock(v.n)}.")
    return s, v, j


def day_ranges(v: View, j: int) -> np.ndarray:
    c, past = v.cube, slice(max(v.i - 60, 0), v.i)
    hi, lo = c.high[past, :, j], c.low[past, :, j]
    ok = (~np.isnan(hi)).sum(axis=1) > 50
    return (np.nanmax(hi[ok], axis=1) - np.nanmin(lo[ok], axis=1)) / pd.DataFrame(c.open[past, :, j][ok].T).bfill().iloc[0].to_numpy() if ok.any() else np.array([])


@card("gap", "Gap card", "Replay", "Today's opening gap and how often such gaps were revisited the same day.",
      "Stored 5-minute bars; reports/catalogue_tables.json", (SYMBOL, DAY, AT))
def gap(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s, v, j = stock(store, symbol, day, at)
    prev = float(v.prev_close[j])          # already restated for a split, bonus or dividend
    size = float(v.day_open[j]) / prev - 1
    if not np.isfinite(size):
        raise NoData(f"No comparable previous close for {s}.")
    side = "up" if size > 0 else "down"
    reached = np.flatnonzero(v.low[:, j] <= prev) if size > 0 else np.flatnonzero(v.high[:, j] >= prev)
    state = f"yes, in the bar ending {clock(int(reached[0]) + 1)}" if len(reached) else f"not by {clock(v.n)}"
    tiles = [["Gap at open", signed(size), f"against {money(prev)}" if prev >= 100 else f"against ₹{prev:.2f}"], ["Returned to yesterday's close", state, "this session"]]
    cell = next((c for c in store.tables.get("gap_fill", []) if c["side"] == side and c["from"] <= abs(size) < c["to"]), None)
    rows, notes = [], ["Returned to is not the same as profitable. Days with a filing since the last close are not in these figures."]
    if cell is None:
        notes.insert(0, "Gaps under 0.25% or over 5% have no measured figure.")
    else:
        rows = [[name, "too few" if cell[k]["filled"] is None else pct(cell[k]["filled"], 0), f"{cell[k]['n']:,}"] for name, k in (("2022-24", "fit"), ("2025", "check"))]
        if cell["unstable"]:
            notes.insert(0, "The two periods differ by more than 10 points, so treat neither as reliable.")
    return {"asof": v.asof, "tiles": tiles, "notes": notes,
            "tables": [table(["Period (58 large stocks)", f"Gaps of {cell['from']:.2%} to {cell['to']:.2%} {side} revisited same day", "Gaps counted"], rows)] if rows else []}


@card("touch", "Chance of touching the day's high or low again", "Replay", "From where the price stands, how often a new high or low followed.",
      "Stored 5-minute bars; reports/catalogue_tables2.json", (SYMBOL, DAY, AT))
def touch(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s, v, j = stock(store, symbol, day, at)
    t = store.tables.get("level_touch")
    usual = day_ranges(v, j)
    if not t or len(usual) < 20:
        raise NoData("Not enough history to place today's distance.")
    now = clock(v.n)
    times_ = [x for x in ("10:15", "12:15", "14:15") if x <= now]
    if not times_:
        raise NoData("Measured from 10:15; choose a later time.")
    mark = times_[-1]
    n = (int(mark[:2]) * 60 + int(mark[3:]) - 555) // 5
    high, low = float(np.nanmax(v.high[:n, j])), float(np.nanmin(v.low[:n, j]))
    last = float(v.close[:n, j][~np.isnan(v.close[:n, j])][-1])
    base = float(np.median(usual)) * float(v.day_open[j])
    rows = []
    for side, level in (("high", high), ("low", low)):
        d = abs(level - last) / base
        cell = next(c for c in t if c["time"] == mark and c["side"] == side and c["from"] <= d < (c["to"] or np.inf))
        both = "unstable" if cell["unstable"] else ""
        rows.append([f"Day {side}", f"{level:,.2f}", f"{d:.2f} of a usual day range", pct(cell["check"]["touched"], 0), f"{cell['check']['n']:,}", both])
    return {"asof": f"{v.day} {mark} (stored bars, not live)", "tiles": [["Price then", f"{last:,.2f}", s]],
            "tables": [table(["Level", "Price", "Distance", "New one made later (2025)", "Cases", "Note"], rows)],
            "notes": ["About touching a level, not about where the price ends.", "Measured on 58 large stocks; other names are untested."]}


@card("cone", "Range still to come", "Replay", "How much range usually remains from this time of day, scaled to the stock.",
      "Stored 5-minute bars; reports/catalogue_tables2.json", (SYMBOL, DAY, AT))
def cone(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s, v, j = stock(store, symbol, day, at)
    bands, usual = store.tables.get("cone"), day_ranges(v, j)
    if not bands or len(usual) < 20:
        raise NoData("Not enough history for a range estimate.")
    now = clock(v.n)
    past = [b for b in bands if b["bar_end"] <= now]
    if not past:
        raise NoData("Measured from 09:45; choose a later time.")
    b = past[-1]
    base = float(np.median(usual)) * float(v.last[j])
    tiles = [["Typical range still to come", money(b["q50"] * base) if b["q50"] * base >= 10 else f"₹{b['q50'] * base:.2f}", f"after {b['bar_end']}, {s}"],
             ["Middle 6 in 10 days", f"₹{b['q20'] * base:,.1f} to ₹{b['q80'] * base:,.1f}", "high minus low"]]
    notes = [f"On 2025 data this band held {b['check_inside_20_80']:.0%} of days (n={b['n_check']:,}).", "A width, not a level: it does not say where the range will sit."]
    if not b["pass"]:
        notes.insert(0, "At this time of day the band missed its pass mark in 2025; read it as rough.")
    if v.n >= 75:          # the whole session is stored: say so before a "still to come" figure is read as current
        notes.insert(0, f"The session of {v.day} is over. These are the figures as they stood after {b['bar_end']}.")
    return {"asof": v.asof, "tiles": tiles, "notes": notes}


@card("quiettime", "Quiet and busy half hours", "Replay", "When this stock's bars are usually narrow, and when volume is usually there.",
      "desk/baselines.json (58 large stocks, past 250 sessions to 2025-11-13)", (SYMBOL,))
def quiet_time(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    half = store.base["symbols"].get(stored(s), {}).get("half_hour")
    if not half:
        raise NoData(f"No half-hour profile is stored for {s}. Only 58 large stocks have one.")
    mid = np.nanmedian([h[1] or np.nan for h in half[:-1]])
    rows = [[f"{clock(6 * k)} to {clock(min(6 * k + 6, 75))}", pct(h[0], 2), times(h[1] / mid) if h[1] else "–"] for k, h in enumerate(half)]
    return {"asof": store.base["built_to"], "tables": [table(["Half hour", "Typical 5-minute range", "Volume against a middle half hour"], rows, s)],
            "notes": ["A narrow bar with ample volume has usually meant a cheaper fill. This is history; spread and depth are not stored.",
                      "These profiles are from before the 2026 closing-auction changes, so the last half hour may differ now."]}


@card("volume", "Volume clock", "Replay", "Where today's volume is heading if it follows the stock's usual shape.",
      "Stored 5-minute bars", (SYMBOL, DAY, AT))
def volume_clock(store: Store, symbol: str = "INFY", day: str = "", at: str = "") -> dict:
    s, v, j = stock(store, symbol, day, at)
    c, past = v.cube, slice(max(v.i - 60, 0), v.i)
    # the shape of a day differs between session rules: use sessions under today's rules when there are enough
    same = np.array([regime(d) == regime(v.day) for d in c.days[past]])
    vol = np.nan_to_num(c.volume[past, 1:, j])          # the 09:15 bar has no volume in this feed
    total = vol.sum(axis=1)
    keep = total > 0
    mixed = (keep & same).sum() < 20
    if not mixed:
        keep &= same
    if keep.sum() < 20 or v.n < 3:
        raise NoData("Needs 20 earlier sessions and three completed bars.")
    share = vol[keep][:, : v.n - 1].sum(axis=1) / total[keep]
    done = float(np.nansum(v.volume[1:, j]))
    projected, usual = done / float(np.median(share)), float(np.median(total[keep]))
    low, high = (done / q for q in np.quantile(share, [0.8, 0.2]) if q > 0)
    return {"asof": v.asof, "tiles": [["Traded so far", f"{done:,.0f}", "shares, from 09:20"], ["Heading for", f"{projected:,.0f}", f"8 in 10 range {low:,.0f} to {high:,.0f}"],
                                      ["Against usual", times(projected / usual), f"median of {int(keep.sum())} sessions"]],
            "notes": [f"By this time a median {pct(float(np.median(share)), 0)} of the day's volume has usually traded.",
                      "Excludes the 09:15 bar, which the stored feed leaves empty."]
            + (["Too few sessions under today's closing rules, so older ones are mixed in and the share by time may be skewed."] if mixed else [])}
