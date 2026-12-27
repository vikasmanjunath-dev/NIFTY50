"""Exploratory: what does a candle say about the next one? Fit 2022-2024, check 2025 up to 2025-11-13. The holdout (from 2025-11-14) is never read.

Not evidence under docs/INTRADAY_RULE.md (no rule was written first, no permutation null): it sizes the problem before a feature is designed.
Run: python3 scripts/study/explore_next_candle.py   (writes reports/next_candle_exploration.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR

FIT_END, CONFIRM_END = "2024-12-24", "2025-11-13"
FRAMES = {"5m": 1, "15m": 3, "30m": 6, "1h": 12, "4h": 48}      # in 5-minute bars; a 375-minute session leaves a short last 1h and 4h bar
ROUND_TRIP_BPS = 20.6                                            # median in reports/pattern_evidence.json


def load() -> pd.DataFrame:
    files = sorted((DATA_RAW_DIR / "intraday_research" / "interval=5m").glob("*.parquet"))
    d = pd.concat([pd.read_parquet(f, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"]) for f in files], ignore_index=True)
    t = d.event_time.dt.tz_convert("Asia/Kolkata")
    d["day"] = t.dt.strftime("%Y-%m-%d")
    d["slot"] = (t.dt.hour * 60 + t.dt.minute - (9 * 60 + 15)) // 5
    return d[(d.day <= CONFIRM_END) & d.slot.between(0, 74)].sort_values(["symbol", "day", "slot"])


def candles(d: pd.DataFrame, size: int) -> pd.DataFrame:
    g = d.assign(k=d.slot // size).groupby(["symbol", "day", "k"], sort=True)
    c = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum")).reset_index()
    return c


def features(c: pd.DataFrame) -> pd.DataFrame:
    """Shape of this bar and the one before; outcome is the next bar of the same session."""
    g = c.groupby(["symbol", "day"], sort=False)
    colour = np.sign(c.close - c.open)
    rng = (c.high - c.low).where(c.high > c.low)
    body = (c.close - c.open).abs()
    prev_colour = colour.groupby([c.symbol, c.day]).shift(1)
    po, pc = g.open.shift(1), g.close.shift(1)
    shape = np.select(
        [body <= 0.1 * rng,
         (colour > 0) & (prev_colour < 0) & (c.open <= pc) & (c.close >= po),
         (colour < 0) & (prev_colour > 0) & (c.open >= pc) & (c.close <= po),
         (colour > 0) & (body >= 0.9 * rng), (colour < 0) & (body >= 0.9 * rng),
         (c[["open", "close"]].min(axis=1) - c.low >= 2 * body) & (c.high - c[["open", "close"]].max(axis=1) <= 0.1 * rng),
         (c.high - c[["open", "close"]].max(axis=1) >= 2 * body) & (c[["open", "close"]].min(axis=1) - c.low <= 0.1 * rng),
         colour > 0, colour < 0],
        ["doji", "bull_engulfing", "bear_engulfing", "bull_marubozu", "bear_marubozu", "hammer", "shooting_star", "green", "red"], default="flat")
    nxt_o, nxt_c = g.open.shift(-1), g.close.shift(-1)
    out = c[["symbol", "day", "k"]].copy()
    out["shape"] = shape
    letter = lambda v: v.map({1.0: "G", -1.0: "R"}).fillna("-")
    out["two"] = letter(prev_colour) + letter(colour)
    out["green"] = np.where(nxt_c > nxt_o, 1.0, np.where(nxt_c < nxt_o, 0.0, np.nan))     # a flat next bar is neither
    out["ret_bps"] = (nxt_c / nxt_o - 1) * 1e4
    # size of the next bar, and two things known now that might forecast it
    r = (c.high - c.low) / c.open
    out["next_range"] = r.groupby([c.symbol, c.day]).shift(-1)
    out["this_range"] = r
    return out


def interval(p: float, n: float) -> list[float]:
    half = 1.96 * np.sqrt(p * (1 - p) / n)
    return [round(float(p - half), 4), round(float(p + half), 4)]


def study(x: pd.DataFrame) -> dict:
    x = x.dropna(subset=["green"])
    fit, con = x[x.day <= FIT_END], x[x.day > FIT_END]
    out = {"n_fit": len(fit), "n_confirm": len(con), "green_share": {"fit": round(float(fit.green.mean()), 4), "confirm": round(float(con.green.mean()), 4)}}
    for name, keys in (("by_shape", ["shape"]), ("by_two_colours", ["two"])):
        a, b = fit.groupby(keys).green.agg(["mean", "size"]), con.groupby(keys).green.agg(["mean", "size"])
        out[name] = {str(k): {"fit": round(float(a.loc[k, "mean"]), 4), "n_fit": int(a.loc[k, "size"]), "confirm": round(float(b.loc[k, "mean"]), 4),
                              "confirm_ci95": interval(b.loc[k, "mean"], b.loc[k, "size"])} for k in a.index if k in b.index}
    # the user's question: one stock, one time of day, one shape. Pick the strongest on fit, then look at them again.
    keys = ["symbol", "k", "shape"]
    a, b = fit.groupby(keys).green.agg(["mean", "size"]), con.groupby(keys).green.agg(["mean", "size"])
    cells = a[a["size"] >= 30].join(b, rsuffix="_c", how="inner")
    cells = cells[cells.size_c >= 10]
    top = cells.assign(edge=(cells["mean"] - 0.5).abs()).nlargest(max(len(cells) // 100, 20), "edge")
    side = np.sign(top["mean"] - 0.5)
    out["stock_time_shape"] = {"cells": int(len(cells)), "picked_top_1pct": int(len(top)),
                               "fit_hit_rate": round(float((0.5 + side * (top["mean"] - 0.5)).mean()), 4),
                               "confirm_hit_rate": round(float(np.average(0.5 + side * (top["mean_c"] - 0.5), weights=top.size_c)), 4)}
    # size of the next bar: error of "its usual size for this stock and time" against adding the current bar's size
    usual = fit.groupby(["symbol", "k"]).next_range.median().rename("usual")
    j, f = con.join(usual, on=["symbol", "k"]).dropna(subset=["usual", "next_range", "this_range"]), fit.join(usual, on=["symbol", "k"]).dropna(subset=["usual", "next_range", "this_range"])
    this_usual = fit.groupby(["symbol", "k"]).this_range.median().rename("this_usual")
    j, f = j.join(this_usual, on=["symbol", "k"]), f.join(this_usual, on=["symbol", "k"])
    beta = np.polyfit(np.log(f.this_range.clip(1e-5) / f.this_usual.clip(1e-5)), np.log(f.next_range.clip(1e-5) / f.usual.clip(1e-5)), 1)
    guess = j.usual * np.exp(np.polyval(beta, np.log(j.this_range.clip(1e-5) / j.this_usual.clip(1e-5))))
    actual = np.log(j.next_range.clip(1e-5))
    base = float(np.mean(np.abs(actual - np.log(j.usual.clip(1e-5)))))
    mine = float(np.mean(np.abs(actual - np.log(guess.clip(1e-5)))))
    out["next_range"] = {"error_time_of_day_only": round(base, 4), "error_with_current_bar": round(mine, 4), "gain": round(1 - mine / base, 4),
                         "median_abs_move_bps": round(float(con.ret_bps.abs().median()), 1), "round_trip_cost_bps": ROUND_TRIP_BPS}
    return out


def main() -> None:
    d = load()
    out = {"note": "exploratory; holdout not read; no rule written first, so this is not evidence", "names": int(d.symbol.nunique()),
           "sessions": int(d.day.nunique()), "first": d.day.min(), "last": d.day.max(), "frames": {}}
    for name, size in FRAMES.items():
        out["frames"][name] = study(features(candles(d, size)))
        print(name, json.dumps({k: out["frames"][name][k] for k in ("n_confirm", "green_share", "stock_time_shape", "next_range")}), flush=True)
    path = REPORTS_DIR / "next_candle_exploration.json"
    path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
