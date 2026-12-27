"""C2 honest backtester: one intraday rule on stored daily bars, costs always on, a held-back later period, and every distinct rule counted.

A condition is judged on day t's close; the trade is the next session's open to close. Nothing from 2025-11-14 on is read (holdout)."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, number, param, table
from nifty_analyser.desk.study import END
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci
from nifty_analyser.features.intraday_costs import round_trip

NUM = r"(\d+(?:\.\d+)?)"
CLAUSES = [("up", rf"up {NUM} ?%"), ("down", rf"down {NUM} ?%"), ("gapup", rf"gap up {NUM} ?%"), ("gapdown", rf"gap down {NUM} ?%"),
           ("volume", rf"volume {NUM} ?x"), ("range", rf"range {NUM} ?x"), ("high", r"above (\d{1,3}) ?day high"), ("low", r"below (\d{1,3}) ?day low")]
HELP = "up 2%, down 2%, gap up 1%, gap down 1%, volume 2x, range 2x, above 20 day high, below 20 day low"
EXAMPLE = "up 3% and volume 2x"
TRADE = 100_000          # rupees per paper trade
BUILD = 0.7


def parse(text: str) -> list[tuple[str, float]]:
    out = []
    for part in (p.strip() for p in re.split(r"\band\b|,", str(text).lower())):
        if not part:
            continue
        hit = next(((n, float(m.group(1))) for n, p in CLAUSES if (m := re.fullmatch(p, part))), None)
        if not hit:
            raise NoData(f"“{part[:40]}” is not understood. The rule may use: {HELP}.")
        if hit[0] in ("high", "low") and not 2 <= hit[1] <= 250:
            raise NoData("A high or low needs between 2 and 250 days.")
        out.append(hit)
    if not out:
        raise NoData(f"Write a rule, for example: {EXAMPLE}.")
    return sorted(set(out))


def panel(store: Store) -> list[pd.DataFrame]:
    """One frame per Nifty 50 stock, holdout cut off before anything is computed; re-read when a file changes."""
    files = sorted(f for f in store.raw.glob("NSE_*.parquet") if "NIFTY50_INDEX" not in f.name)
    stamp = tuple((f.name, f.stat().st_mtime_ns) for f in files)
    hit = store._cache.get("backtest")
    if not hit or hit[0] != stamp:
        out = []
        for f in files:
            d = pd.read_parquet(f, columns=["event_time", "open", "high", "low", "close", "volume"]).sort_values("event_time")
            d.index = d.event_time.dt.strftime("%Y-%m-%d")
            out.append(d[d.index <= END])
        hit = store._cache["backtest"] = (stamp, out)
    if not hit[1]:
        raise NoData("No daily price files are stored.")
    return hit[1]


def signals(d: pd.DataFrame, rule: list[tuple[str, float]]) -> pd.Series:
    prev = d.close.shift()
    move, gap = d.close / prev - 1, d.open / prev - 1
    width = (d.high - d.low) / d.open
    keep = move.abs() < 0.3          # an unadjusted split is not a move
    for name, x in rule:
        if name == "up":
            keep &= move >= x / 100
        elif name == "down":
            keep &= move <= -x / 100
        elif name == "gapup":
            keep &= gap >= x / 100
        elif name == "gapdown":
            keep &= gap <= -x / 100
        elif name == "volume":
            keep &= d.volume >= x * d.volume.shift().rolling(20).median()
        elif name == "range":
            keep &= width >= x * width.shift().rolling(20).median()
        elif name == "high":
            keep &= d.close > d.high.shift().rolling(int(x)).max()
        else:
            keep &= d.close < d.low.shift().rolling(int(x)).min()
    return keep


def tried(store: Store, key: str) -> int:
    """Record this rule once; return how many different rules have been tried on this computer."""
    path = store.processed / "ops" / "desk_rules_tried.jsonl"
    seen = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                seen.add(json.loads(line)["rule"])
            except (ValueError, KeyError, TypeError):
                continue
    if key not in seen:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as out:
            out.write(json.dumps({"rule": key, "at": store.now.isoformat()}) + "\n")
        seen.add(key)
    return len(seen)


@card("backtest", "Honest backtester", "Study", "Test one intraday rule after costs, with later data held back and every try counted.",
      "Stored daily prices of Nifty 50 stocks up to 13 Nov 2025; charges from features/intraday_costs.py",
      (param("rule", "Rule, judged at a day's close", EXAMPLE), param("side", "Next day", "long", "select", ["long", "short"]),
       param("slip", "Slippage per side, basis points", "5", "number")))
def backtest(store: Store, rule: str = EXAMPLE, side: str = "long", slip="5") -> dict:
    clauses = parse(rule)
    way = -1 if side == "short" else 1
    bps = number(slip, "Slippage", 0, 200)
    frames = panel(store)
    day, gross, every_day, every = [], [], [], []
    for d in frames:
        entry, exit_ = d.open.shift(-1), d.close.shift(-1)
        ret = way * (exit_ / entry - 1)
        ok = ret.notna() & (entry > 0)
        pick = signals(d, clauses) & ok
        day.extend(d.index[pick])
        gross.extend(ret[pick])
        every_day.extend(d.index[ok])
        every.extend(ret[ok])
    if not gross:
        raise NoData("The rule never held in the stored history.")
    price = 100.0
    charges = round_trip(price, price, int(TRADE / price), "short" if way < 0 else "long", day=str(store.now.date()))["total"] / TRADE
    cost = float(charges) + 2 * bps / 1e4
    n_tried = tried(store, f"{side} {bps:g} " + " and ".join(f"{n} {x:g}" for n, x in clauses))
    all_days = sorted(set(every_day))
    cut = all_days[int(len(all_days) * BUILD)]
    trades = pd.DataFrame({"day": day, "net": np.array(gross) - cost})
    base = pd.DataFrame({"day": every_day, "net": np.array(every) - cost})
    rows, verdict = [], []
    for name, part, any_ in (("Earlier 70%", trades[trades.day < cut], base[base.day < cut]), ("Held back 30%", trades[trades.day >= cut], base[base.day >= cut])):
        if len(part) < 30 or part.day.nunique() < 10:
            rows.append([name, str(len(part)), str(part.day.nunique()), "too few to judge", "–", "–", f"{any_.net.mean() * 1e4:+.1f}".replace("-", "−")])
            verdict.append(False)
            continue
        mean, low, high = day_block_bootstrap_ci(part.net, part.day, alpha=0.05 / min(n_tried, 50))
        bp = lambda v: f"{v * 1e4:+.1f}".replace("-", "−")
        rows.append([name, str(len(part)), str(part.day.nunique()), bp(mean), f"{bp(low)} to {bp(high)}", f"{(part.net > 0).mean():.0%}", bp(any_.net.mean())])
        verdict.append(low > 0)
    said = ("Above zero after costs in both periods, even allowing for the number of rules tried. That is still history, not a forecast."
            if all(verdict) else "Not shown to beat its costs: the range includes zero or loses money in at least one period.")
    return {"asof": all_days[-1], "tiles": [["Cost per trade", f"{cost * 1e4:.1f} bps", f"charges on ₹{TRADE:,} plus slippage"],
                                           ["Different rules tried", str(n_tried), "on this computer; the range widens with each"],
                                           ["Times the rule held", str(len(trades)), f"{len(frames)} stocks"]],
            "tables": [table(["Period", "Trades", "Days", "Mean after costs, bps", "Likely range, bps", "Winners", "Any stock, any day, bps"], rows)],
            "notes": [said, f"Held back means trades on or after {cut}. Changing a rule after looking at that row spends it: the count above is why the range widens.",
                      "Today's Nifty 50 members only, so companies that fell out are missing and results flatter the past.",
                      "Fills at the open and close are assumed; real orders may not get them. Data from 14 Nov 2025 on is reserved for a study and is not read."]}
