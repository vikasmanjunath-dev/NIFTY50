"""Forecast 5-day volatility for current non-Nifty-50 index stocks, record in their own ledger, score matured ones (T-151).

Model: the frozen Nifty 50 classifier with announced dates (docs/UNSEEN_RULE.md, variant B); level from the QLIKE model; 90% range from
standardised 5-day moves of past rows, widened or narrowed per segment by the adaptive rule of docs/M12_RULE.md.
Segments the unseen test removed (K-5) get no forecast. The Nifty 50 ledger is never touched."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_vol_500 import adaptive_path, fit_predict_regressors, fit_qlike_level
from run_vol_unseen import HORIZON, n50_symbols
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data.index_membership import membership_mask
from nifty_analyser.features.volatility import build_volatility_frame
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.models.volatility import fit_predict_classifiers
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.routes.common import current_symbol
from nifty_analyser.ops.vol_forecast import grade, load_history_training, load_inputs, load_meetings, record, score  # noqa: F401

LEDGER = DATA_PROCESSED_DIR / "vol_ledger500.jsonl"   # never the Nifty 50 file
COVERAGE = 0.95


def allowed_segments() -> set[str]:
    report = json.loads((PROJECT_ROOT / "reports" / "vol_unseen.json").read_text())["segments"]
    return {s for s, e in report.items() if s in ("large", "mid", "small") and e.get("decision", "").startswith("forecast")}


def fifty_forecasts(saved: dict) -> dict:
    """The Nifty 50 forecasts under the symbol each company trades as now, which is what the 500 pages look up (B-324)."""
    return {current_symbol(k): {x: v[x] for x in ("prob_above_usual", "move_low_90", "move_high_90") if x in v} for k, v in saved.items()}


def main() -> int:
    bars, vix, _ = load_inputs()
    n50, n50m, men = n50_symbols(), load_meetings(), pd.read_parquet(DATA_RAW_DIR / "board_meetings500.parquet")
    own, _ = build_volatility_frame(bars, HORIZON, vix)
    meta = {"instrument_id", "event_time", "available_time", "outcome_time", "cur_rv", "fwd_rv", "med_rv"}
    cols = [c for c in own.columns if c not in meta]
    market = own.groupby("event_time")[[c for c in cols if c.startswith("mkt_")]].first()
    own, ev_cols = add_event_features(own, n50m, HORIZON)
    share = own.groupby("available_time")["ev_market_results_share"].first()
    train = own[membership_mask(own).to_numpy()].dropna(subset=["fwd_rv", "med_rv", "outcome_time", "har_66"])
    train = pd.concat([load_history_training(HORIZON, meetings=n50m).reindex(columns=train.columns), train[(train.fwd_rv > 0) & (train.cur_rv > 0)]], ignore_index=True)
    raw = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet")
    un = raw[~raw.symbol.isin(n50)].copy()
    un["instrument_id"] = "NSE:" + un.symbol
    df, _ = build_volatility_frame(un[["instrument_id", "event_time", "available_time", "open", "high", "low", "close", "volume"]], HORIZON, vix)
    for c in market.columns:
        df[c] = df.event_time.map(market[c])
    members = un[un.segment.notna()].groupby("instrument_id").segment.last()
    members = members[members.isin(allowed_segments())]
    days = sorted(df.event_time.unique())[-20:]
    last = next((pd.Timestamp(d) for d in reversed(days) if df[df.event_time == d].instrument_id.isin(members.index).sum() >= COVERAGE * len(members)), None)
    if last is None:
        sys.exit("no recent date has bars for enough index stocks")
    if (pd.Timestamp.now(tz="Asia/Kolkata").normalize() - last.normalize()).days > 4:
        sys.exit(f"latest complete day is {last.date()}: the price data is stale, nothing recorded")
    live = df[(df.event_time == last) & df.instrument_id.isin(members.index) & df.med_rv.notna() & df.har_66.notna()].copy()
    live, _ = add_event_features(live, men, HORIZON)
    live["ev_market_results_share"] = live.available_time.map(share)
    use = cols + ev_cols
    y = (train.fwd_rv > train.med_rv).astype(int).to_numpy()
    prob = fit_predict_classifiers(train[use].to_numpy(float), y, live[use].to_numpy(float))["blend"]
    logrv = fit_qlike_level(train[cols].to_numpy(float), np.log(train.fwd_rv.to_numpy()), live[cols].to_numpy(float))
    # 90% move range: past rows' 5-day returns in units of the median-level forecast, as validated in M12
    close = un.set_index(["instrument_id", "event_time"]).close
    known = df[df.outcome_time <= pd.Timestamp.now(tz="Asia/Kolkata")].dropna(subset=["har_66"]).copy()
    known = known[known.event_time >= known.event_time.max() - pd.Timedelta(days=900)]
    known["ret5"] = (close.groupby(level=0).shift(-HORIZON) / close - 1).reindex(pd.MultiIndex.from_frame(known[["instrument_id", "event_time"]])).to_numpy()
    known = known.dropna(subset=["ret5"])
    level = fit_predict_regressors(train[cols].to_numpy(float), np.log(train.fwd_rv.to_numpy()), np.vstack([known[cols].to_numpy(float), live[cols].to_numpy(float)]))["blend"]
    lo_q, hi_q = np.quantile(known.ret5.to_numpy() / np.exp(level[:len(known)]), [0.05, 0.95])
    scale = np.exp(level[len(known):])
    # adaptive width per segment: the multiplier the recent misses of these unseen stocks call for (docs/M12_RULE.md, candidate 5)
    hist = known.assign(logrv=level[:len(known)], segment=known.instrument_id.map(members)).dropna(subset=["segment"]).sort_values("event_time")
    mult = {seg: adaptive_path(g, lo_q, hi_q)[1] for seg, g in hist.groupby("segment")}
    scale = scale * live.instrument_id.map(members).map(mult).fillna(1.0).to_numpy()
    out = live[["instrument_id", "event_time", "med_rv"]].copy()
    out["horizon_days"] = HORIZON
    out["prob_above_usual"] = prob
    out["forecast_vol_annualised"] = np.exp(logrv) * np.sqrt(252 / HORIZON)
    out["usual_vol_annualised"] = out.med_rv * np.sqrt(252 / HORIZON)
    out["move_low_90"], out["move_high_90"] = lo_q * scale, hi_q * scale
    out = out.sort_values("prob_above_usual", ascending=False).reset_index(drop=True)
    numbers = out[["prob_above_usual", "forecast_vol_annualised", "move_low_90", "move_high_90"]].to_numpy(float)
    if not np.isfinite(numbers).all() or not (out.move_low_90 < 0).all() or not (out.move_high_90 > 0).all():
        sys.exit("refusing to record: a forecast is not a finite number or a range is malformed")   # the ledger is append-only
    ledger = AuditLog(LEDGER)
    new = record(ledger, out, "v500-1")
    stocks = {r.instrument_id.split(":")[1]: {"prob_above_usual": round(float(r.prob_above_usual), 4), "move_low_90": round(float(r.move_low_90), 4),
                                              "move_high_90": round(float(r.move_high_90), 4)} for r in out.itertuples()}
    old = json.loads((DATA_PROCESSED_DIR / "volatility_latest.json").read_text())["5"]["forecasts"]
    stocks |= {k.split(":")[1]: {x: v[x] for x in ("prob_above_usual", "move_low_90", "move_high_90") if x in v} for k, v in old.items()}
    tmp = DATA_PROCESSED_DIR / "m500_forecast.tmp"
    tmp.write_text(json.dumps({"date": str(last.date()), "model": "v500-1", "stocks": stocks}))
    tmp.replace(DATA_PROCESSED_DIR / "m500_forecast.json")
    print(f"data {last.date()} stocks {len(out)} recorded {new} chain ok {ledger.verify()[0]} range z {lo_q:.2f} {hi_q:.2f} width multipliers { {k: round(v, 3) for k, v in mult.items()} }")
    destination = DATA_PROCESSED_DIR / "backup_dir.txt"
    if destination.exists():   # the day's backup ran before this job; add the 500 ledger to it
        from backup_ledgers import add_to_latest
        print("ledger backup:", add_to_latest(LEDGER, destination.read_text().strip()))
    graded = un[["instrument_id", "event_time", "available_time", "open", "high", "low", "close", "volume"]]
    print("forward scorecard:", json.dumps({"in_time": score(ledger, graded), "all": score(ledger, graded, include_late=True)}))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
