"""Round 9 (docs/AUC_PLAN.md): weight recent training rows more. Half-life chosen on 2008-2020, confirmed once on 2021+ against equal weights.
Adoption rule: the 95% date-block interval of the 2021+ AUC gain is above zero."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("", "study", "oneoff")]
from run_vol_auc3 import enrich, targets
from run_vol_forecast_v2 import block_bootstrap, load

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.models.volatility import _TREE, _linear
from nifty_analyser.ops.vol_forecast import EXTRA_FEATURE_HORIZONS, load_history_training
from nifty_analyser.validation.walk_forward import assert_folds_are_leakage_free, purged_embargoed_walk_forward

HALF_LIVES = (None, 2, 4, 8)  # years; None is the live model


def walk(df, cols, half_life, n_folds, h, prior=None):
    folds = purged_embargoed_walk_forward(df, n_folds, "outcome_time", pd.Timedelta(days=int(h * 1.6) + 3))
    assert_folds_are_leakage_free(df, folds, "outcome_time")
    full = df if prior is None else pd.concat([prior, df], ignore_index=True)
    offset = len(full) - len(df)
    X, y, when = full[cols].to_numpy(float), targets(full)[0], pd.DatetimeIndex(full.event_time).asi8
    when = when / pd.Timedelta(days=365.25).as_unit(pd.DatetimeIndex(full.event_time).unit).value
    p = np.full(len(df), np.nan)
    for f in folds:
        tr = np.r_[np.arange(offset), f.train_idx + offset]
        w = None if half_life is None else 0.5 ** ((when[tr].max() - when[tr]) / half_life)
        w = None if w is None else w / w.mean()  # keep the regularisation strength comparable
        logit = _linear(LogisticRegression(C=0.05, max_iter=1000)).fit(X[tr], y[tr], logisticregression__sample_weight=w)
        tree = LGBMClassifier(**_TREE).fit(X[tr], y[tr], sample_weight=w)
        V = X[f.val_idx + offset]
        p[f.val_idx] = (logit.predict_proba(V)[:, 1] + tree.predict_proba(V)[:, 1]) / 2
    return p


def main():
    meetings = pd.read_parquet(DATA_RAW_DIR / "board_meetings.parquet")
    hist = pd.read_parquet(DATA_RAW_DIR / "history" / "bars.parquet")
    for c in ("event_time", "available_time"):
        hist[c] = pd.to_datetime(hist[c], utc=True).dt.tz_convert("Asia/Kolkata").astype("datetime64[ns, Asia/Kolkata]")
    hist = hist[hist.quality_flag != "FAIL"]
    now_bars = load_universe_bars()
    out = {}
    for h in (5, 20):
        df, cols = load(h)
        df = df.dropna(subset=["fwd_rv", "med_rv", "cur_rv", "outcome_time", "har_66"])
        df = df[(df.fwd_rv > 0) & (df.cur_rv > 0)]
        df, extra_cols, _ = enrich(df, now_bars, h)
        old, _, _ = enrich(load_history_training(h, extra=False), hist, h)
        df, ev = add_event_features(df, meetings, h)
        old, _ = add_event_features(old, meetings, h)
        old = old.reindex(columns=df.columns)
        assert old.outcome_time.max() < df.event_time.min()
        # the live feature set: extra features at 20 days, meeting dates at 5 days
        live = cols + extra_cols if h in EXTRA_FEATURE_HORIZONS else cols + ev
        y_old, dev = targets(old)[0], {}
        for hl in HALF_LIVES:
            p = walk(old, live, hl, 8, h)
            m = ~np.isnan(p)
            dev[str(hl)] = round(float(roc_auc_score(y_old[m], p[m])), 4)
        win = max(HALF_LIVES, key=lambda hl: dev[str(hl)])
        res = {"dev_auc_2008_2020": dev, "winner_half_life_years": win, "adopt": False}
        if win is not None:
            a, b = walk(df, live, None, 6, h, prior=old), walk(df, live, win, 6, h, prior=old)
            m = ~np.isnan(a)
            y, dates, a, b = targets(df)[0][m], df.event_time.to_numpy()[m], a[m], b[m]
            res |= {"auc_live_2021": round(float(roc_auc_score(y, a)), 4), "auc_winner_2021": round(float(roc_auc_score(y, b)), 4),
                    "gain_ci95": block_bootstrap(dates, lambda i: roc_auc_score(y[i], b[i]) - roc_auc_score(y[i], a[i]), max(2 * h, 20), reps=400)}
            res["adopt"] = res["gain_ci95"][0] > 0
        out[str(h)] = res
        print(h, json.dumps(res, separators=(",", ":")), flush=True)
        Path("reports/vol_recency.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
