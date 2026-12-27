"""Second batch of catalogue tables (range cone, level touch, regime), rules 8-10 of docs/CATALOGUE_RULE.md. Nothing after 2025-11-13 is read.
Run: python3 scripts/study/run_catalogue_tables2.py   (writes reports/catalogue_tables2.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from explore_next_candle import load  # noqa: E402
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR  # noqa: E402
from run_catalogue_tables import FIT_END, S  # noqa: E402

CUTS = {"10:15": 11, "12:15": 35, "14:15": 59}          # index of the last completed bar
EDGES = [0, 0.1, 0.25, 0.5, np.inf]


def main() -> None:
    d = load()
    days, names = sorted(d.day.unique()), sorted(d.symbol.unique())
    D, N = len(days), len(names)
    at = (d.day.map({v: i for i, v in enumerate(days)}).to_numpy(), d.slot.to_numpy(), d.symbol.map({v: i for i, v in enumerate(names)}).to_numpy())
    cube = {}
    for col in ("open", "high", "low", "close"):
        a = np.full((D, S, N), np.nan)
        a[at] = d[col].to_numpy(float)
        cube[col] = a
    O, H, L, C = (cube[c] for c in ("open", "high", "low", "close"))
    day_open = O[:, 0, :]
    hi_f, lo_f = np.where(np.isnan(H), -np.inf, H), np.where(np.isnan(L), np.inf, L)
    with np.errstate(invalid="ignore"):
        rng = (hi_f.max(axis=1) - lo_f.min(axis=1)) / day_open
    rng[~np.isfinite(rng)] = np.nan
    usual = pd.DataFrame(rng).rolling(60, min_periods=20).median().shift(1).to_numpy()
    fit = np.array([x <= FIT_END for x in days])
    out: dict = {"window": {"fit_end": FIT_END, "end": days[-1]}, "names": N}

    cone = []
    for k in range(5, S - 1, 6):                        # bars ending 09:45, 10:15, ...
        with np.errstate(invalid="ignore"):
            x = (hi_f[:, k + 1:].max(axis=1) - lo_f[:, k + 1:].min(axis=1)) / day_open / usual
        a, b = x[fit][np.isfinite(x[fit])], x[~fit][np.isfinite(x[~fit])]
        q = np.quantile(a, [0.2, 0.5, 0.8])
        inside, below = float(((b >= q[0]) & (b <= q[2])).mean()), float((b < q[1]).mean())
        end = 9 * 60 + 15 + 5 * (k + 1)
        cone.append({"bar_end": f"{end // 60:02d}:{end % 60:02d}", "q20": round(float(q[0]), 3), "q50": round(float(q[1]), 3), "q80": round(float(q[2]), 3),
                     "check_inside_20_80": round(inside, 3), "check_below_50": round(below, 3), "n_check": len(b),
                     "pass": 0.55 <= inside <= 0.65 and 0.45 <= below <= 0.55})
    out["cone"] = cone

    touch = []
    for when, k in CUTS.items():
        for side in ("high", "low"):
            so_far = hi_f[:, :k + 1].max(axis=1) if side == "high" else lo_f[:, :k + 1].min(axis=1)
            later = hi_f[:, k + 1:].max(axis=1) if side == "high" else lo_f[:, k + 1:].min(axis=1)
            sign = 1 if side == "high" else -1
            with np.errstate(invalid="ignore"):
                dist = sign * (so_far - C[:, k, :]) / day_open / usual
                new = sign * (later - so_far) > 0
            ok = np.isfinite(dist) & np.isfinite(later)
            for lo_, hi_ in zip(EDGES, EDGES[1:]):
                row = {"time": when, "side": side, "from": lo_, "to": None if np.isinf(hi_) else hi_}
                for period, sel in (("fit", fit), ("check", ~fit)):
                    m = ok & sel[:, None] & (dist >= lo_) & (dist < hi_)
                    row[period] = {"n": int(m.sum()), "touched": round(float(new[m].mean()), 3) if m.sum() >= 30 else None}
                a, b = row["fit"]["touched"], row["check"]["touched"]
                row["unstable"] = a is None or b is None or abs(a - b) > 0.05
                touch.append(row)
    out["level_touch"] = touch

    vix = pd.read_parquet(DATA_RAW_DIR / "macro_india_vix.parquet", columns=["event_time", "close"])
    vix["day"] = vix.event_time.dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    s = vix[vix.day <= days[-1]].set_index("day").close.sort_index()
    pct = s.rolling(250, min_periods=200).apply(lambda w: (w <= w[-1]).mean() * 100, raw=True)
    prior = pct.reindex(sorted(set(s.index) | set(days))).ffill().shift(1).reindex(days).to_numpy()
    with np.errstate(invalid="ignore"):
        x = rng / usual
    regime = {}
    for name, m in (("calm", prior < 33), ("normal", (prior >= 33) & (prior <= 80)), ("stressed", prior > 80)):
        regime[name] = {}
        for period, sel in (("fit", fit), ("check", ~fit)):
            v = x[m & sel]
            v = v[np.isfinite(v)]
            regime[name][period] = {"days": int((m & sel).sum()), "range_x_median": round(float(np.median(v)), 3) if len(v) >= 30 else None}
    c, st = regime["calm"]["check"]["range_x_median"], regime["stressed"]["check"]["range_x_median"]
    regime["pass"] = bool(c and st and st / c > 1.1)
    out["regime"] = regime

    (REPORTS_DIR / "catalogue_tables2.json").write_text(json.dumps(out, indent=1) + "\n")
    print([(r["bar_end"], r["check_inside_20_80"], r["check_below_50"], r["pass"]) for r in cone])
    print([(r["time"], r["side"], r["from"], r["fit"]["touched"], r["check"]["touched"]) for r in touch])
    print(regime)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
