"""Score the frozen Nifty 50 5-day volatility classifier on stocks it never trained on (T-135, T-137).

Rule: docs/UNSEEN_RULE.md, written and committed before this script's first run. Variant A (no announced-dates features)."""
import json
import sys
import time
import resource
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data.index_membership import membership_mask
from nifty_analyser.data.instrument_master import NIFTY50, get_instrument
from nifty_analyser.features.volatility import build_volatility_frame
from nifty_analyser.models.volatility import fit_predict_classifiers
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.ops.vol_forecast import load_history_training, load_inputs, load_meetings

HORIZON, START, END, TRAIN_END = 5, "2022-01-03", "2025-12-15", "2021-12-24"
BLOCK, REPS, BASE = 20, 500, 0.55
SEGMENTS = ("large", "mid", "small")


def n50_symbols() -> set[str]:
    out = set()
    for iid in NIFTY50:
        inst = get_instrument(iid)
        out |= {inst.symbol, *inst.aliases}
    return out


def block_auc(dates, y, p, reps=REPS, block=BLOCK, seed=0):
    uniq, inv = np.unique(dates, return_inverse=True)
    rows = [np.flatnonzero(inv == i) for i in range(len(uniq))]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(reps):
        starts = rng.integers(0, len(uniq) - block + 1, size=len(uniq) // block + 1)
        idx = np.concatenate([rows[i] for s in starts for i in range(s, s + block)])
        vals.append(roc_auc_score(y[idx], p[idx]))
    return np.array(vals)


def audit(test, history):
    """Diagnostics, not decisions: does the score beat 'volatility stays as it is', does it hold inside a day, year by year and by liquidity,
    and did any scored stock appear in the training history."""
    seen = set(history.instrument_id) & set(test.instrument_id)
    naive = np.log(test.cur_rv / test.med_rv)
    res = {"stocks_also_in_training_history": sorted(seen)[:10], "n_overlap": len(seen), "segments": {}}
    for seg in SEGMENTS:
        t, n = test[test.segment == seg], naive[test.segment == seg]
        within = [roc_auc_score(g.y, g.prob) for _, g in t.groupby("event_time") if g.y.nunique() == 2 and len(g) >= 10]
        year = {str(y): round(float(roc_auc_score(g.y, g.prob)), 4) for y, g in t.groupby(t.event_time.dt.year)}
        res["segments"][seg] = {"naive_auc": round(float(roc_auc_score(t.y, n)), 4), "within_date_auc": round(float(np.mean(within)), 4),
                                "by_year": year, "worst_year": min(year.values())}
    return res


def variant_b(own, cols, test, train_end, y_test, prob_a):
    """Same model with announced board-meeting dates (rule: run only if >=80% of scored stocks have dates)."""
    path = DATA_RAW_DIR / "board_meetings500.parquet"
    if not path.exists():
        return {"run": False, "reason": "no dates downloaded"}
    meetings = pd.read_parquet(path)
    coverage = float(test.instrument_id.drop_duplicates().isin(meetings.instrument_id).mean())
    if coverage < 0.8:
        return {"run": False, "coverage": round(coverage, 3)}
    n50 = load_meetings()
    with_ev, ev_cols = add_event_features(own, n50, HORIZON)
    train = with_ev[membership_mask(with_ev).to_numpy()].dropna(subset=["fwd_rv", "med_rv", "outcome_time", "har_66"])
    train = train[(train.fwd_rv > 0) & (train.cur_rv > 0) & (train.outcome_time <= pd.Timestamp(train_end, tz="Asia/Kolkata"))]
    train = pd.concat([load_history_training(HORIZON, meetings=n50).reindex(columns=train.columns), train], ignore_index=True)
    share = with_ev.groupby("available_time")["ev_market_results_share"].first()
    t, _ = add_event_features(test.drop(columns=[c for c in ev_cols if c in test.columns]), meetings, HORIZON)
    t["ev_market_results_share"] = t.available_time.map(share)
    use = cols + ev_cols
    prob = fit_predict_classifiers(train[use].to_numpy(float), (train.fwd_rv > train.med_rv).astype(int).to_numpy(), t[use].to_numpy(float))["blend"]
    t = t.reset_index(drop=True)
    res = {"run": True, "coverage": round(coverage, 3), "segments": {}}
    for seg in SEGMENTS:
        m = (t.segment == seg).to_numpy()
        a, b = roc_auc_score(y_test[m], prob_a[m]), roc_auc_score(y_test[m], prob[m])
        diff = block_auc(t.event_time.to_numpy()[m], y_test[m], prob[m]) - block_auc(t.event_time.to_numpy()[m], y_test[m], prob_a[m])
        lo, hi = np.percentile(diff, [2.5, 97.5])
        res["segments"][seg] = {"auc_A": round(float(a), 4), "auc_B": round(float(b), 4), "gain_ci95": [round(float(lo), 4), round(float(hi), 4)],
                                "adopt_B": bool(lo > 0)}
    return res


def main() -> int:
    t0 = time.time()
    bars, vix, _ = load_inputs()
    own, _ = build_volatility_frame(bars, HORIZON, vix)
    cols = [c for c in own.columns if c not in {"instrument_id", "event_time", "available_time", "outcome_time", "cur_rv", "fwd_rv", "med_rv"}]
    train = own[membership_mask(own).to_numpy()].dropna(subset=["fwd_rv", "med_rv", "outcome_time", "har_66"])
    train = train[(train.fwd_rv > 0) & (train.cur_rv > 0) & (train.outcome_time <= pd.Timestamp(TRAIN_END, tz="Asia/Kolkata"))]
    old = load_history_training(HORIZON)
    train = pd.concat([old.reindex(columns=train.columns), train], ignore_index=True)
    market = own.groupby("event_time")[[c for c in cols if c.startswith("mkt_")]].first()
    print(f"train rows {len(train)} to {train.event_time.max().date()}  ({time.time() - t0:.0f}s)", flush=True)

    raw = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet")
    names = n50_symbols()
    raw = raw[~raw.symbol.isin(names)].copy()
    raw["instrument_id"] = "NSE:" + raw.symbol
    t1 = time.time()
    df, _ = build_volatility_frame(raw[["instrument_id", "event_time", "available_time", "open", "high", "low", "close", "volume"]], HORIZON, vix)
    for c in market.columns:
        df[c] = df.event_time.map(market[c])
    flags = raw[["instrument_id", "event_time", "in_universe", "suspect", "limit_day", "segment"]]
    df = df.merge(flags, on=["instrument_id", "event_time"], how="left")
    print(f"features for {df.instrument_id.nunique()} stocks, {len(df)} rows: {time.time() - t1:.0f}s", flush=True)
    day = df.event_time.dt.tz_localize(None)
    test = df[(day >= START) & (day <= END) & df.in_universe.fillna(False).astype(bool) & ~df.suspect.fillna(False).astype(bool)]
    test = test.dropna(subset=["fwd_rv", "med_rv", "har_66"])
    test = test[(test.fwd_rv > 0) & (test.cur_rv > 0)].copy()
    test["segment"] = test.segment.fillna("other")
    y_train = (train.fwd_rv > train.med_rv).astype(int).to_numpy()
    test["prob"] = fit_predict_classifiers(train[cols].to_numpy(float), y_train, test[cols].to_numpy(float))["blend"]
    test["y"] = (test.fwd_rv > test.med_rv).astype(int)
    out = {"rule": "docs/UNSEEN_RULE.md", "variant": "A", "horizon_days": HORIZON, "window": [START, END], "train_rows": len(train),
           "train_to": str(train.event_time.max().date()), "segments": {}}
    for seg in (*SEGMENTS, "other"):
        s = test[test.segment == seg]
        if s.y.nunique() < 2:
            continue
        auc = roc_auc_score(s.y, s.prob)
        entry = {"rows": len(s), "stocks": int(s.instrument_id.nunique()), "base_rate": round(float(s.y.mean()), 3), "auc": round(float(auc), 4),
                 "limit_day_share": round(float(s.limit_day.fillna(False).astype(bool).mean()), 4)}
        if seg in SEGMENTS:
            v = block_auc(s.event_time.to_numpy(), s.y.to_numpy(), s.prob.to_numpy())
            entry["ci95"] = [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])]
            entry["p_raw"] = float((v <= BASE).mean())
        out["segments"][seg] = entry
    ps = sorted((out["segments"][s]["p_raw"], s) for s in SEGMENTS if s in out["segments"])
    running = 0.0
    for rank, (p, seg) in enumerate(ps):
        running = max(running, min(1.0, p * (len(ps) - rank)))
        e = out["segments"][seg]
        e["p_holm"] = round(running, 4)
        e["decision"] = ("forecast: KR7.1 met" if e["auc"] >= 0.65 and running < 0.05 else
                         "no forecast (K-5)" if e["auc"] < BASE or e["ci95"][0] < BASE else "forecast, labelled weaker")
    out["audit"] = audit(test, old)
    out["variant_B"] = variant_b(own, cols, test, train_end=TRAIN_END, y_test=test.y.to_numpy(), prob_a=test.prob.to_numpy())
    out["seconds"] = {"train_frame": round(t1 - t0), "test_features": round(time.time() - t1), "total": round(time.time() - t0)}
    out["peak_memory_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)
    (PROJECT_ROOT / "reports" / "vol_unseen.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
