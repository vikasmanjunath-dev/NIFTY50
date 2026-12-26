"""Gated ranking study on mid and small caps after costs (T-150). Rule: docs/GATED_STUDY_RULE.md, committed before this ran."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data.universe500 import is_fund

COST = {"mid": 0.003, "small": 0.006}
WINDOWS = {"dev": ("2020-07-01", "2024-06-28"), "confirm": ("2024-07-01", "2025-12-15")}
STEP, HOLD, TOP, BLOCK, REPS = 5, 5, 0.1, 4, 500


def prepare():
    b = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "open", "close", "turnover_lacs", "suspect", "limit_day"])
    etf = set(pd.read_csv(DATA_RAW_DIR / "etf_list.csv", skipinitialspace=True).rename(columns=str.strip)["Symbol"].str.strip())
    listed = pd.read_csv(DATA_RAW_DIR / "equity_list.csv", skipinitialspace=True).rename(columns=str.strip)
    isin = dict(zip(listed.SYMBOL.str.strip(), listed["ISIN NUMBER"].str.strip()))
    b = b[~b.symbol.isin({s for s in b.symbol.unique() if is_fund(s, etf, isin)})]
    px = {c: b.pivot(index="event_time", columns="symbol", values=c).sort_index() for c in ("open", "close", "turnover_lacs")}
    bad = (b.assign(x=b.suspect.fillna(False).astype(bool) | b.limit_day.fillna(False).astype(bool)).pivot(index="event_time", columns="symbol", values="x")
           .reindex_like(px["close"]).fillna(True).astype(bool))
    typical = px["turnover_lacs"].rolling(126, min_periods=63).median().shift(1)
    rank = typical.rank(axis=1, ascending=False, method="first")
    signals = {"reversal_20": -(px["close"] / px["close"].shift(20) - 1),
               "momentum_126": px["close"].shift(21) / px["close"].shift(126) - 1}
    return px, bad, rank, signals


def weekly(px, bad, rank, signals, a, b):
    dates = px["close"].index
    rows = []
    start = dates.searchsorted(pd.Timestamp(a, tz=dates.tz))
    for i in range(start, len(dates) - HOLD - 2, STEP):
        if dates[i].tz_localize(None) > pd.Timestamp(b):
            break
        entry, exit_ = dates[i + 1], dates[i + 1 + HOLD]
        ret = px["open"].loc[exit_] / px["open"].loc[entry] - 1
        for group, (lo, hi) in {"mid": (101, 250), "small": (251, 750)}.items():
            ok = (rank.loc[dates[i]].between(lo, hi) & ~bad.loc[dates[i]] & ~bad.loc[entry] & ret.notna() & px["open"].loc[entry].notna())
            universe = ok[ok].index
            if len(universe) < 30:
                continue
            for name, sig in signals.items():
                s = sig.loc[dates[i], universe].dropna()
                if len(s) < 30:
                    continue
                top = s.nlargest(max(5, int(len(s) * TOP))).index
                rows.append({"date": dates[i], "group": group, "signal": name, "gross": float(ret[top].mean() - ret[s.index].mean()),
                             "held": tuple(top), "n": len(s)})
    return pd.DataFrame(rows)


def with_costs(w):
    out = []
    for (group, signal), g in w.groupby(["group", "signal"]):
        g = g.sort_values("date").copy()
        prev, turnover = set(), []
        for held in g.held:
            cur = set(held)
            turnover.append(1.0 if not prev else 1 - len(cur & prev) / max(len(cur), 1))   # share of the book replaced
            prev = cur
        g["turnover"] = turnover
        g["net"] = g.gross - 2 * COST[group] * g.turnover   # a replaced name is sold and bought; the group's own rebalance is not charged
        out.append(g.drop(columns="held"))
    return pd.concat(out, ignore_index=True)


def interval(values, dates):
    rng = np.random.default_rng(0)
    n = len(values)
    if n < BLOCK * 3:
        return [None, None]
    means = [np.mean(np.concatenate([values[s:s + BLOCK] for s in rng.integers(0, n - BLOCK + 1, size=n // BLOCK + 1)])) for _ in range(REPS)]
    return [round(float(q), 5) for q in np.percentile(means, [2.5, 97.5])]


def main() -> int:
    px, bad, rank, signals = prepare()
    out = {"rule": "docs/GATED_STUDY_RULE.md", "windows": WINDOWS, "tests": {}}
    boot = {}
    for window, (a, b) in WINDOWS.items():
        w = with_costs(weekly(px, bad, rank, signals, a, b))
        for (group, signal), g in w.groupby(["group", "signal"]):
            v = g.net.to_numpy()
            lo, hi = interval(v, g.date)
            rng = np.random.default_rng(0)
            n = len(v)
            means = np.array([np.mean(np.concatenate([v[s:s + BLOCK] for s in rng.integers(0, n - BLOCK + 1, size=n // BLOCK + 1)])) for _ in range(REPS)])
            out["tests"].setdefault(f"{group}/{signal}", {})[window] = {
                "weeks": n, "net_excess_weekly": round(float(v.mean()), 5), "ci95": [lo, hi], "gross_excess_weekly": round(float(g.gross.mean()), 5),
                "turnover": round(float(g.turnover.mean()), 3), "share_positive": round(float((v > 0).mean()), 3), "p": float((means <= 0).mean())}
    ps = sorted((t["confirm"]["p"], k) for k, t in out["tests"].items())
    running = 0.0
    for rank_i, (p, k) in enumerate(ps):
        running = max(running, min(1.0, p * (len(ps) - rank_i)))
        t = out["tests"][k]
        t["p_holm_confirm"] = round(running, 4)
        t["evidence"] = bool(t["dev"]["ci95"][0] and t["confirm"]["ci95"][0] and t["dev"]["ci95"][0] > 0 and t["confirm"]["ci95"][0] > 0 and running < 0.05)
    (PROJECT_ROOT / "reports" / "rank_study500.json").write_text(json.dumps(out, indent=1))
    for k, t in out["tests"].items():
        print(k, "dev", t["dev"]["net_excess_weekly"], t["dev"]["ci95"], "confirm", t["confirm"]["net_excess_weekly"], t["confirm"]["ci95"], "evidence", t["evidence"])
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
