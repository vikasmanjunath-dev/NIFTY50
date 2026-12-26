"""Round 10 (docs/AUC_PLAN.md): scheduled US Fed decision days. Chosen on 2008-2020, confirmed once on 2021+ against the live features.
Dates: data/raw/fomc_dates.csv, scheduled meetings only (federalreserve.gov); the Fed publishes them about a year ahead.
Adoption rule: the 95% date-block interval of the 2021+ AUC gain is above zero."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("", "study", "oneoff")]
from run_vol_auc3 import enrich, targets, walk
from run_vol_forecast_v2 import block_bootstrap, load

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.ops.vol_forecast import EXTRA_FEATURE_HORIZONS, load_history_training

NEW = ["fomc_days_to", "fomc_in_horizon", "fomc_days_since"]


def add_fomc(df, dates, h):
    """Calendar days to the next decision and since the last one. A decision dated today (US) is still ahead at India's close."""
    days = pd.DatetimeIndex(df.event_time).tz_localize(None).normalize().to_numpy().astype("datetime64[D]")
    k = np.searchsorted(dates, days, side="left")
    assert k.min() > 0 and k.max() < len(dates), "dates do not cover the rows"
    ahead = (dates[k] - days).astype(int)
    return df.assign(fomc_days_to=ahead, fomc_in_horizon=(ahead <= h * 1.45).astype(float), fomc_days_since=(days - dates[k - 1]).astype(int))


def main():
    dates = pd.read_csv(DATA_RAW_DIR / "fomc_dates.csv").decision_date.to_numpy().astype("datetime64[D]")
    dates = np.r_[np.datetime64("2007-12-11"), np.sort(dates)]  # last scheduled decision of 2007, for early 2008 rows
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
        old = add_fomc(old.reindex(columns=df.columns), dates, h)
        df = add_fomc(df, dates, h)
        assert old.outcome_time.max() < df.event_time.min()
        live = cols + extra_cols if h in EXTRA_FEATURE_HORIZONS else cols + ev
        y_old, dev = targets(old)[0], {}
        for name, fc in (("live", live), ("fomc", live + NEW)):
            p = walk(old, fc, "blend", 8, h)
            m = ~np.isnan(p)
            dev[name] = round(float(roc_auc_score(y_old[m], p[m])), 4)
        res = {"dev_auc_2008_2020": dev, "winner": max(dev, key=dev.get), "adopt": False}
        if res["winner"] == "fomc":
            a, b = walk(df, live, "blend", 6, h, prior=old), walk(df, live + NEW, "blend", 6, h, prior=old)
            m = ~np.isnan(a)
            y, when, a, b = targets(df)[0][m], df.event_time.to_numpy()[m], a[m], b[m]
            res |= {"auc_live_2021": round(float(roc_auc_score(y, a)), 4), "auc_winner_2021": round(float(roc_auc_score(y, b)), 4),
                    "gain_ci95": block_bootstrap(when, lambda i: roc_auc_score(y[i], b[i]) - roc_auc_score(y[i], a[i]), max(2 * h, 20), reps=400)}
            res["adopt"] = res["gain_ci95"][0] > 0
        out[str(h)] = res
        print(h, json.dumps(res, separators=(",", ":")), flush=True)
        Path("reports/vol_fomc.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
