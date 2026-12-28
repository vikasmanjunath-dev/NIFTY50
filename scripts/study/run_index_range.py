"""T-324: does a next-session range band for the Nifty 50 index beat EWMA? The rule is docs/INDEX_RANGE_RULE.md, written before the first run.
Run: python3 scripts/study/run_index_range.py  (writes reports/index_range.json)"""
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import QuantileRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR
from nifty_analyser.eval.var_backtest import block_interval

LEVELS = (0.1, 0.9)
FEATURES = ["range_now", "range_5", "range_22", "vix", "abs_ret", "abs_gap"]
DEVELOPMENT = ("2012-01-01", "2020-12-31")
CONFIRM = ("2021-01-01", "2025-12-15")
HOLDOUT = ("2025-12-16", "2100-01-01")


def day(times: pd.Series) -> pd.Series:
    return pd.to_datetime(times, utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()


def build(bars: pd.DataFrame, vix: pd.Series, keep_open: bool = False) -> pd.DataFrame:
    """One row per session with inputs known at its close; `next_range` and `outcome` belong to the following session.
    `vix` is indexed by date. `keep_open` keeps the newest row, whose next session has not happened (the forward record)."""
    d = bars.assign(date=day(bars.available_time)).sort_values("date").drop_duplicates("date")
    d = d[d.high > d.low].reset_index(drop=True)
    rng = np.log(d.high / d.low)
    ewma = rng.ewm(alpha=0.06, adjust=False).mean()
    out = pd.DataFrame({"date": d.date, "ewma": ewma})
    out["range_now"] = np.log(rng / ewma)
    out["range_5"] = np.log(rng.rolling(5).mean() / ewma)
    out["range_22"] = np.log(rng.rolling(22).mean() / ewma)
    out["vix"] = np.log(d.date.map(vix) / 100 / np.sqrt(252) / ewma)
    out["abs_ret"] = np.log(d.close / d.close.shift()).abs() / ewma
    out["abs_gap"] = np.log(d.open / d.close.shift()).abs() / ewma
    out["next_range"], out["outcome"] = rng.shift(-1), d.date.shift(-1)
    return out.dropna(subset=FEATURES + ([] if keep_open else ["next_range", "outcome"])).reset_index(drop=True)


def bands_for_year(train: pd.DataFrame, valid: pd.DataFrame) -> dict[str, np.ndarray]:
    ratio = train.next_range / train.ewma
    scale = valid.ewma.to_numpy()[:, None]
    out = {"ewma": scale * np.quantile(ratio, LEVELS)[None, :]}
    x, y, xv = train[FEATURES].to_numpy(float), np.log(ratio.to_numpy()), valid[FEATURES].to_numpy(float)
    linear = [QuantileRegressor(quantile=q, alpha=0.0, solver="highs").fit(x, y).predict(xv) for q in LEVELS]
    trees = [lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=200, num_leaves=7, learning_rate=0.02, min_child_samples=100,
                               random_state=0, verbose=-1).fit(x, y).predict(xv) for q in LEVELS]
    for name, pred in (("linear", linear), ("lightgbm", trees)):
        out[name] = scale * np.exp(np.sort(np.column_stack(pred), axis=1))
    return out


def walk(rows: pd.DataFrame, start: str, end: str) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Forecasts for outcomes in [start, end], refitted each calendar year on rows whose outcome ended before it."""
    scored = rows[(rows.outcome >= start) & (rows.outcome <= end)]
    parts, bands = [], {}
    for year, valid in scored.groupby(scored.outcome.dt.year):
        train = rows[rows.outcome < pd.Timestamp(year=int(year), month=1, day=1)]
        for name, b in bands_for_year(train, valid).items():
            bands.setdefault(name, []).append(b)
        parts.append(valid)
    return pd.concat(parts), {n: np.vstack(b) for n, b in bands.items()}


def loss(y: np.ndarray, band: np.ndarray) -> np.ndarray:
    total = 0.0
    for i, q in enumerate(LEVELS):
        d = y - band[:, i]
        total = total + np.maximum(q * d, (q - 1) * d)
    return total / len(LEVELS)


def summary(valid: pd.DataFrame, bands: dict, candidate: str) -> dict:
    y = valid.next_range.to_numpy()
    losses = {n: loss(y, b) for n, b in bands.items()}
    diff = 1e4 * (losses[candidate] - losses["ewma"])
    low, high = block_interval(diff, 20, 2000, 0)
    return {"n": len(valid), "from": str(valid.outcome.min().date()), "to": str(valid.outcome.max().date()),
            "pinball_bps": {n: round(float(v.mean() * 1e4), 3) for n, v in losses.items()},
            "coverage_80": {n: round(float(((y >= b[:, 0]) & (y <= b[:, 1])).mean()), 4) for n, b in bands.items()},
            "mean_width_pct": {n: round(float((b[:, 1] - b[:, 0]).mean() * 100), 3) for n, b in bands.items()},
            "gain_over_ewma": round(float(1 - losses[candidate].mean() / losses["ewma"].mean()), 4),
            "difference_bps": round(float(diff.mean()), 3), "difference_bps_ci95": [round(float(low), 3), round(float(high), 3)]}


def study(rows: pd.DataFrame) -> dict:
    dev_rows, dev_bands = walk(rows, *DEVELOPMENT)
    means = {n: loss(dev_rows.next_range.to_numpy(), dev_bands[n]).mean() for n in ("linear", "lightgbm")}
    chosen = min(means, key=means.get)
    out = {"target": "next session log(high/low), Nifty 50 index", "levels": list(LEVELS), "chosen_on_development": chosen,
           "development": summary(dev_rows, dev_bands, chosen)}
    confirm = summary(*walk(rows, *CONFIRM), chosen)
    out["confirm"] = confirm
    covered = 0.75 <= confirm["coverage_80"][chosen] <= 0.85
    out["confirm_passes"] = bool(confirm["difference_bps_ci95"][1] < 0 and covered)
    out["verdict"] = "null"
    if out["confirm_passes"]:
        hold = summary(*walk(rows, *HOLDOUT), chosen)
        out["holdout"] = hold
        if hold["difference_bps"] <= 0 and 0.75 <= hold["coverage_80"][chosen] <= 0.85:
            out["verdict"] = "pass"
    return out


def main() -> int:
    bars = pd.read_parquet(DATA_RAW_DIR / "global" / "nifty.parquet")
    parts = [pd.read_parquet(DATA_RAW_DIR / "history" / "india_vix.parquet"), pd.read_parquet(DATA_RAW_DIR / "macro_india_vix.parquet")]
    vix = pd.concat([p[p.quality_flag != "FAIL"] for p in parts])
    out = study(build(bars, vix.assign(date=day(vix.event_time)).groupby("date").close.last()))
    (REPORTS_DIR / "index_range.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
