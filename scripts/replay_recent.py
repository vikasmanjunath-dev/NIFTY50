"""Replay recent decision days with the live forecasting code on real prices: each forecast sees only what was
available on its day, then is graded against what the market did. A back-test, not the forward record.
Run: python3 scripts/replay_recent.py [trading days, default 250]  ->  data/processed/replay_recent.json (--publish also updates reports/)"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, REPORTS_DIR
from nifty_analyser.features.volatility import build_volatility_frame
from nifty_analyser.ops.vol_forecast import auc_interval, grade, latest_forecasts, load_history_training, load_inputs, load_meetings


def summarise(rows: pd.DataFrame, horizon: int) -> dict:
    y, p = rows.y.to_numpy(), rows.prob.to_numpy()
    top = rows[(rows.prob >= 0.7) | (rows.prob <= 0.3)]
    out = {"n": len(rows), "dates": int(rows.date.nunique()), "first": rows.date.min(), "last": rows.date.max(),
           "above_share": round(float(y.mean()), 4), "accuracy": round(float(((p > 0.5) == y).mean()), 4),
           "always_same_accuracy": round(float(max(y.mean(), 1 - y.mean())), 4),
           "auc": round(float(roc_auc_score(y, p)), 4), "auc_persistence": round(float(roc_auc_score(y, rows.persistence)), 4),
           "auc_ci95": auc_interval(rows, 1), "coverage_90": round(float(rows.inside.mean()), 4),
           "confident_n": len(top), "confident_accuracy": round(float(((top.prob > 0.5) == top.y).mean()), 4) if len(top) else None}
    out["months"] = [{"month": m, "n": len(g), "accuracy": round(float(((g.prob > 0.5) == g.y).mean()), 4),
                      "coverage_90": round(float(g.inside.mean()), 4)} for m, g in rows.groupby(rows.date.str[:7])]
    return out


def replay(span: int = 250) -> dict:
    bars, vix, announcements = load_inputs()
    meetings = load_meetings()
    ordered = {i: g.sort_values("event_time") for i, g in bars.groupby("instrument_id")}
    days = {i: g.event_time.dt.strftime("%Y-%m-%d").to_numpy() for i, g in ordered.items()}
    close = {i: g.close.to_numpy(float) for i, g in ordered.items()}
    calendar = sorted(bars.event_time.unique())
    out = {}
    for horizon in (5, 20):
        quantiles = json.loads((REPORTS_DIR / f"vol_ranges_h{horizon}.json").read_text())["live_quantiles"]
        history = load_history_training(horizon, meetings=meetings)
        frame, _ = build_volatility_frame(bars, horizon, vix)
        now = frame.set_index(["instrument_id", "event_time"])
        rows = []
        # every `horizon`th trading day, so outcome windows do not overlap; the newest ones that have fully elapsed
        for at in range(len(calendar) - 1 - horizon, len(calendar) - 1 - horizon - span, -horizon):
            as_of = pd.Timestamp(calendar[at]) + pd.Timedelta(hours=23)
            f = latest_forecasts(bars, horizon, vix, announcements, as_of=as_of, quantiles=quantiles, history=history, meetings=meetings)
            for r in f.itertuples():
                date = str(r.event_time.date())
                state, value = grade(days[r.instrument_id], close[r.instrument_id], date, horizon,
                                     {"med_rv": r.med_rv, "low_90": r.move_low_90, "high_90": r.move_high_90})
                if state == "graded":
                    ratio = now.cur_rv.loc[(r.instrument_id, r.event_time)] / r.med_rv
                    rows.append((date, int(value[0]), r.prob_above_usual, float(value[1]), ratio))
            print(f"h={horizon} {as_of.date()} graded rows={len(rows)}", flush=True)
        table = pd.DataFrame(rows, columns=["date", "y", "prob", "inside", "persistence"]).dropna()
        out[str(horizon)] = summarise(table, horizon)
    return out


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    result = replay(*[int(a) for a in sys.argv[1:] if a.isdigit()])
    # the daily publish refuses a dirty tree, so an unattended run writes only the untracked copy
    for folder in [DATA_PROCESSED_DIR, *([REPORTS_DIR] if "--publish" in sys.argv else [])]:
        staged = folder / "replay_recent.tmp"
        staged.write_text(json.dumps(result, indent=1))
        staged.replace(folder / "replay_recent.json")
    print(json.dumps({h: {k: v for k, v in r.items() if k != "months"} for h, r in result.items()}, indent=1))
