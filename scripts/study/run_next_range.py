"""Next candle's range: LightGBM quantiles against two simple baselines, fit 2022-2024, confirm 2025 (rule: docs/NEXT_RANGE_RULE.md).

Run: python3 scripts/study/run_next_range.py   (writes reports/next_range.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from explore_next_candle import CONFIRM_END, FIT_END, FRAMES, candles, load  # noqa: E402
from nifty_analyser.config import REPORTS_DIR  # noqa: E402

QS = (0.1, 0.5, 0.9)
FEATURES = ["z", "z1", "z3", "z12", "zday", "zprev", "zmkt", "vz", "ret", "body", "next_slot", "usual_next"]


def frame_rows(c: pd.DataFrame) -> pd.DataFrame:
    """One row per bar: what is known at its close, and the next bar's log range."""
    c = c.sort_values(["symbol", "day", "k"]).reset_index(drop=True)
    r = np.log(((c.high - c.low) / c.open).clip(lower=1e-5))
    fit = c.day <= FIT_END
    usual = r[fit].groupby([c.symbol[fit], c.k[fit]]).median().rename("u")
    vol = np.log1p(c.volume)
    usual_vol = vol[fit].groupby([c.symbol[fit], c.k[fit]]).median().rename("uv")
    c = c.join(usual, on=["symbol", "k"]).join(usual_vol, on=["symbol", "k"])
    c["z"], c["vz"] = r - c.u, vol - c.uv
    by_stock, by_day = c.groupby("symbol", sort=False), c.groupby(["symbol", "day"], sort=False)
    c["z1"] = by_day.z.shift(1)
    for n, name in ((3, "z3"), (12, "z12")):
        c[name] = by_stock.z.transform(lambda s: s.rolling(n, min_periods=1).mean())
    c["zday"] = by_day.z.transform(lambda s: s.expanding().mean())
    c["zprev"] = c.groupby(["symbol", "k"], sort=False).z.shift(1)
    c["zmkt"] = c.groupby(["day", "k"]).z.transform("mean")          # all names' bars close together, so this is known
    c["ret"], c["body"] = c.close / c.open - 1, (c.close - c.open).abs() / (c.high - c.low).where(c.high > c.low)
    c["next_slot"] = c.k + 1
    nxt = usual.reset_index().rename(columns={"k": "next_slot", "u": "usual_next"})
    c = c.merge(nxt, on=["symbol", "next_slot"], how="left")
    c["y"] = r.groupby([c.symbol, c.day]).shift(-1).to_numpy()
    return c.dropna(subset=["y", "usual_next", "z"])


def pinball(y: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Mean over the three quantiles, row by row."""
    return np.mean([np.maximum(a * (y - q[:, i]), (a - 1) * (y - q[:, i])) for i, a in enumerate(QS)], axis=0)


def gain_interval(days: np.ndarray, base: np.ndarray, mine: np.ndarray, n: int = 1000) -> list[float]:
    g = pd.DataFrame({"d": days, "b": base, "m": mine}).groupby("d")[["b", "m"]].sum().to_numpy()
    rng = np.random.default_rng(0)
    pick = rng.integers(0, len(g), size=(n, len(g)))
    gains = 1 - g[pick, 1].sum(axis=1) / g[pick, 0].sum(axis=1)
    return [round(float(v), 4) for v in np.percentile(gains, [2.5, 97.5])]


def study(x: pd.DataFrame) -> dict:
    import lightgbm as lgb

    fit, con = x[x.day <= FIT_END], x[(x.day > FIT_END) & (x.day <= CONFIRM_END) & (x.day >= "2025-01-02")]
    y_fit, y = fit.y.to_numpy(), con.y.to_numpy()

    cell = fit.groupby(["symbol", "next_slot"]).y.quantile(list(QS)).unstack()
    a = con.join(cell, on=["symbol", "next_slot"])[list(QS)].to_numpy()

    def design(d):
        return np.column_stack([np.ones(len(d)), d.usual_next, d.z, d.z12, d.zprev.fillna(0)])

    beta = np.linalg.lstsq(design(fit), y_fit, rcond=None)[0]
    resid = np.quantile(y_fit - design(fit) @ beta, QS)
    b = (design(con) @ beta)[:, None] + resid

    preds = []
    for q in QS:
        m = lgb.train({"objective": "quantile", "alpha": q, "learning_rate": 0.05, "num_leaves": 31, "min_data_in_leaf": 500,
                       "feature_fraction": 0.9, "seed": 0, "deterministic": True, "force_row_wise": True, "verbosity": -1},
                      lgb.Dataset(fit[FEATURES], label=y_fit), num_boost_round=300)
        preds.append(m.predict(con[FEATURES]))
    mine = np.sort(np.column_stack(preds), axis=1)

    ok = ~np.isnan(a).any(axis=1)
    days, y, a, b, mine = con.day.to_numpy()[ok], y[ok], a[ok], b[ok], mine[ok]
    loss = {"A": pinball(y, a), "B": pinball(y, b), "model": pinball(y, mine)}
    best = min(("A", "B"), key=lambda k: loss[k].mean())
    gain = 1 - loss["model"].mean() / loss[best].mean()
    ci = gain_interval(days, loss[best], loss["model"])
    cover = float(np.mean((y >= mine[:, 0]) & (y <= mine[:, 2])))
    return {"n_fit": len(fit), "n_confirm": int(ok.sum()), "pinball": {k: round(float(v.mean()), 5) for k, v in loss.items()},
            "better_baseline": best, "gain": round(float(gain), 4), "gain_ci95": ci, "coverage_80": round(cover, 4),
            "passes": bool(gain >= 0.03 and ci[0] > 0 and 0.75 <= cover <= 0.85)}


def main() -> None:
    d = load()
    out = {"rule": "docs/NEXT_RANGE_RULE.md", "names": int(d.symbol.nunique()), "last_date_read": d.day.max(), "frames": {}}
    for name, size in FRAMES.items():
        out["frames"][name] = study(frame_rows(candles(d, size)))
        print(name, json.dumps(out["frames"][name]), flush=True)
    (REPORTS_DIR / "next_range.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
