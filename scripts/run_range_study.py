"""T-020: does a next-session range band beat the best simple rule? The rule is in docs/AUC_PLAN.md, written before the first run."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_vol_forecast_v2 import block_bootstrap

from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR
from nifty_analyser.data.index_membership import membership_mask
from nifty_analyser.features.day_range import EPS, FEATURES, range_frame
from nifty_analyser.features.volatility import build_volatility_frame
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.features.volatility_extra import extra_features
from nifty_analyser.ops.vol_forecast import load_inputs, load_meetings
from nifty_analyser.validation.walk_forward import assert_folds_are_leakage_free, purged_embargoed_walk_forward

KEY = ["instrument_id", "event_time"]
LEVELS = (0.1, 0.9)


def dataset(bars, vix, announcements, meetings):
    df, cols = build_volatility_frame(bars, 1, vix, announcements)
    extra, extra_cols = extra_features(bars)
    df = df.merge(extra, on=KEY, how="left").merge(range_frame(bars), on=KEY, how="left")
    df, event_cols = add_event_features(df, meetings, 1)
    df = df.dropna(subset=["next_range", "outcome_time", "base_atr", "base_ewma", "rng_ewma_rel", "har_66"])
    return df.reset_index(drop=True), cols + extra_cols + event_cols + FEATURES


def pinball(actual, forecast, level):
    diff = actual - forecast
    return np.maximum(level * diff, (level - 1) * diff)


def main():
    bars, vix, announcements = load_inputs()
    meetings = load_meetings()
    now, cols = dataset(bars, vix, announcements, meetings)
    now = now[membership_mask(now).to_numpy()].reset_index(drop=True)
    old_bars, old_vix = pd.read_parquet(DATA_RAW_DIR / "history" / "bars.parquet"), pd.read_parquet(DATA_RAW_DIR / "history" / "india_vix.parquet")
    for frame in (old_bars, old_vix):
        for c in ("event_time", "available_time"):
            frame[c] = pd.to_datetime(frame[c], utc=True).dt.tz_convert("Asia/Kolkata").astype("datetime64[ns, Asia/Kolkata]")
    old, _ = dataset(old_bars[old_bars.quality_flag != "FAIL"], old_vix[old_vix.quality_flag != "FAIL"], None, meetings)
    old = old.reindex(columns=now.columns)
    assert old.outcome_time.max() < now.event_time.min()
    folds = purged_embargoed_walk_forward(now, 6, "outcome_time", pd.Timedelta(days=5))
    assert_folds_are_leakage_free(now, folds, "outcome_time")

    names = ("model", "base_prev", "base_atr", "base_ewma")
    bands = {n: np.full((len(now), 2), np.nan) for n in names}
    for fold in folds:
        train = pd.concat([old, now.iloc[fold.train_idx]], ignore_index=True)
        valid = now.iloc[fold.val_idx]
        for base in names[1:]:
            q = np.quantile(train.next_range / train[base], LEVELS)
            bands[base][fold.val_idx] = np.outer(valid[base], q)
        target = np.log((train.next_range + EPS) / train.base_ewma)
        for j, level in enumerate(LEVELS):
            model = LGBMRegressor(objective="quantile", alpha=level, n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=500,
                                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, random_state=42, n_jobs=4, verbose=-1)
            model.fit(train[cols].to_numpy(float), target)
            bands["model"][fold.val_idx, j] = np.exp(model.predict(valid[cols].to_numpy(float))) * valid.base_ewma - EPS

    scored = ~np.isnan(bands["model"][:, 0])
    out = {"target": "next session log(high/low)", "levels": LEVELS}
    for label, keep in (("all", scored), ("without_ranges_over_15pct", scored & (now.next_range <= 0.15).to_numpy())):
        y, dates = now.next_range.to_numpy()[keep], now.event_time.to_numpy()[keep]
        loss = {n: (pinball(y, b[keep, 0], LEVELS[0]) + pinball(y, b[keep, 1], LEVELS[1])) / 2 for n, b in bands.items()}
        best = min(names[1:], key=lambda n: loss[n].mean())
        diff = 1e4 * (loss["model"] - loss[best])
        out[label] = {"n": int(keep.sum()),
                      "pinball_bps": {n: round(float(v.mean() * 1e4), 3) for n, v in loss.items()},
                      "coverage_80": {n: round(float(((y >= b[keep, 0]) & (y <= b[keep, 1])).mean()), 4) for n, b in bands.items()},
                      "mean_width_pct": {n: round(float((b[keep, 1] - b[keep, 0]).mean() * 100), 3) for n, b in bands.items()},
                      "best_baseline": best, "improvement": round(float(1 - loss["model"].mean() / loss[best].mean()), 4),
                      "difference_bps_ci95": block_bootstrap(dates, lambda i: diff[i].mean(), 20)}
    main_result = out["all"]
    out["passes_KR4_1"] = bool(main_result["improvement"] >= 0.03 and main_result["difference_bps_ci95"][1] < 0)
    (REPORTS_DIR / "range_study.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
