"""Six accuracy candidates for the Nifty 500 track under docs/M12_RULE.md (T-138 to T-143). The rule was committed before this ran."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_vol_unseen import HORIZON, SEGMENTS, block_auc, n50_symbols
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data.index_membership import membership_mask
from nifty_analyser.features.volatility import EPS, build_volatility_frame
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.models.volatility import _TREE, _linear, fit_predict_classifiers, fit_predict_regressors
from nifty_analyser.ops.vol_forecast import load_history_training, load_inputs, load_meetings
from sklearn.linear_model import Ridge

IST = "Asia/Kolkata"
WINDOWS = {"dev": ("2022-01-03", "2024-06-28", "2021-12-24"), "confirm": ("2024-07-01", "2025-12-15", "2024-06-21")}
SEG_CODE = {"large": 1.0, "mid": 2.0, "small": 3.0}
CAND = {"range": ["park_5", "park_22", "rs_5", "rs_22", "semi_22", "semi_ratio_22"],
        "market_sector": ["sec_har_5", "sec_har_22", "sec_rel_22", "corr_mkt_66"],
        "micro": ["trades_per_vol", "close_vwap_5", "deliv_5", "amihud_22"]}


def cand_features(b: pd.DataFrame, n50: set[str]) -> pd.DataFrame:
    parts = []
    mret = b[b.symbol.isin(n50)].assign(r=lambda f: np.log(f.close / f.prev_close)).groupby("event_time").r.mean()
    for sym, g in b.sort_values(["symbol", "event_time"]).groupby("symbol", sort=False):
        r = np.log(g.close / g.close.shift(1))
        hl, ho, hc, lo, lc = np.log(g.high / g.low), np.log(g.high / g.open), np.log(g.high / g.close), np.log(g.low / g.open), np.log(g.low / g.close)
        park, rs = hl ** 2 / (4 * np.log(2)), hc * ho + lc * lo
        m = lambda s, w: s.rolling(w, min_periods=w).mean()
        out = pd.DataFrame({"instrument_id": "NSE:" + sym, "event_time": g.event_time.to_numpy()})
        for w in (5, 22):
            out[f"park_{w}"] = np.log(m(park, w).clip(lower=0) + EPS).to_numpy()
            out[f"rs_{w}"] = np.log(m(rs, w).clip(lower=0) + EPS).to_numpy()
        dn, up = m(r.clip(upper=0) ** 2, 22), m(r.clip(lower=0) ** 2, 22)
        out["semi_22"] = np.log(dn + EPS).to_numpy()
        out["semi_ratio_22"] = (np.log(dn + EPS) - np.log(up + EPS)).to_numpy()
        out["_r"], out["sector"] = r.to_numpy(), g.sector.to_numpy()
        out["_har5"], out["_har22"] = np.log(m(park, 5).clip(lower=0) + EPS).to_numpy(), np.log(m(park, 22).clip(lower=0) + EPS).to_numpy()
        out["trades_per_vol"] = np.log(m(g.trades, 5) + 1).to_numpy() - np.log(m(g.volume, 5) + 1).to_numpy()
        out["close_vwap_5"] = m(np.log(g.close / g.vwap), 5).to_numpy()
        out["deliv_5"] = m(g.delivery_pct, 5).to_numpy()
        out["amihud_22"] = np.log(m(r.abs() / (g.turnover_lacs + 1), 22) + EPS).to_numpy()
        out["corr_mkt_66"] = r.rolling(66, min_periods=40).corr(pd.Series(g.event_time.map(mret).to_numpy(), index=r.index)).to_numpy()
        parts.append(out)
    f = pd.concat(parts, ignore_index=True)
    sec = f.dropna(subset=["sector"]).groupby(["sector", "event_time"])[["_har5", "_har22"]].transform("mean")
    f["sec_har_5"], f["sec_har_22"] = sec._har5, sec._har22
    f["sec_rel_22"] = f._har22 - f.sec_har_22
    return f.drop(columns=["_r", "sector", "_har5", "_har22"])


def qlike_objective(y, f):
    d = np.clip(y - f, -10, 10)
    e = np.exp(d)
    return 1.0 - e, e


def fit_qlike_level(X, y, Xs):
    ridge = _linear(Ridge(alpha=10.0)).fit(X, y).predict(Xs)
    centre = float(y.mean())   # custom objectives start from zero, so start the trees at the mean like the squared-error model does
    tree = LGBMRegressor(**{**_TREE, "objective": lambda yt, f: qlike_objective(2 * yt, 2 * f)}).fit(X, y, init_score=np.full(len(y), centre))
    return (ridge + tree.predict(Xs) + centre) / 2


def qlike(logrv_true, logrv_pred):
    d = 2 * (logrv_true - logrv_pred)
    return np.exp(d) - d - 1


def adaptive_path(s: pd.DataFrame, lo_q: float, hi_q: float, level: float = 0.10, gamma: float = 0.02):
    """Multiplier on the range width for each row of ``s`` (columns event_time, outcome_time, logrv, ret5; sorted by event_time) and its
    final value. Moves up after misses and down after hits, using only outcomes already known at each date."""
    scale = np.exp(s.logrv.to_numpy())
    lo, hi, r = lo_q * scale, hi_q * scale, s.ret5.to_numpy()
    days, out_time = s.event_time.to_numpy(), s.outcome_time.to_numpy()
    mult, mults = 1.0, np.empty(len(s))
    udays = np.unique(days)
    start = np.searchsorted(days, udays)
    end = np.r_[start[1:], len(s)]
    resolved = np.zeros(len(s), bool)
    for a, b in zip(start, end):
        mults[a:b] = mult
        known = (~resolved) & (out_time <= days[a])
        if known.any():   # rows resolved by now: how many missed, using the multiplier they were given
            miss = 1 - ((r[known] >= lo[known] * mults[known]) & (r[known] <= hi[known] * mults[known])).mean()
            mult = float(np.clip(mult * np.exp(gamma * (miss - level) / level), 0.5, 3.0))
            resolved |= known
    return mults, mult


def conformal_coverage(d, lo_q, hi_q, level=0.10, gamma=0.02):
    """Static versus adaptive coverage of the 90% 5-day return range, per segment."""
    res = {}
    for seg in SEGMENTS:
        s = d[d.segment == seg].sort_values("event_time")
        scale = np.exp(s.logrv.to_numpy())
        r = s.ret5.to_numpy()
        inside = (r >= lo_q * scale) & (r <= hi_q * scale)
        mults, _ = adaptive_path(s, lo_q, hi_q, level, gamma)
        adapt = (r >= lo_q * scale * mults) & (r <= hi_q * scale * mults)
        res[seg] = {"static": round(float(inside.mean()), 4), "adaptive": round(float(adapt.mean()), 4)}
    return res


def main() -> int:
    t0 = time.time()
    bars, vix, _ = load_inputs()
    n50, n50m, men = n50_symbols(), load_meetings(), pd.read_parquet(DATA_RAW_DIR / "board_meetings500.parquet")
    own, _ = build_volatility_frame(bars, HORIZON, vix)
    base_meta = {"instrument_id", "event_time", "available_time", "outcome_time", "cur_rv", "fwd_rv", "med_rv"}
    cols = [c for c in own.columns if c not in base_meta]
    market = own.groupby("event_time")[[c for c in cols if c.startswith("mkt_")]].first()
    own, ev_cols = add_event_features(own, n50m, HORIZON)
    share = own.groupby("available_time")["ev_market_results_share"].first()
    hist = load_history_training(HORIZON, meetings=n50m)
    raw = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet")
    cf = cand_features(raw, n50)
    cand_cols = [c for v in CAND.values() for c in v]
    print(f"candidate features {time.time() - t0:.0f}s", flush=True)
    own = own[membership_mask(own).to_numpy()].dropna(subset=["fwd_rv", "med_rv", "outcome_time", "har_66"])
    own = own[(own.fwd_rv > 0) & (own.cur_rv > 0)].merge(cf, on=["instrument_id", "event_time"], how="left")
    hist = hist.reindex(columns=own.columns)
    un = raw[~raw.symbol.isin(n50)].copy()
    un["instrument_id"] = "NSE:" + un.symbol
    df, _ = build_volatility_frame(un[["instrument_id", "event_time", "available_time", "open", "high", "low", "close", "volume"]], HORIZON, vix)
    for c in market.columns:
        df[c] = df.event_time.map(market[c])
    df = df.merge(un[["instrument_id", "event_time", "in_universe", "suspect", "segment"]], on=["instrument_id", "event_time"], how="left")
    day = df.event_time.dt.tz_localize(None)
    df = df[(day >= "2020-06-01") & (day <= "2025-12-15") & df.in_universe.fillna(False).astype(bool) & ~df.suspect.fillna(False).astype(bool)]
    df = df.dropna(subset=["fwd_rv", "med_rv", "har_66"])
    df = df[(df.fwd_rv > 0) & (df.cur_rv > 0)]
    df, _ = add_event_features(df, men, HORIZON)
    df["ev_market_results_share"] = df.available_time.map(share)
    df = df.merge(cf, on=["instrument_id", "event_time"], how="left")
    df["segment_code"] = df.segment.map(SEG_CODE).fillna(0.0)
    own["segment_code"], hist["segment_code"] = 0.0, 0.0
    close = un.set_index(["instrument_id", "event_time"]).close
    df["ret5"] = (close.groupby(level=0).shift(-HORIZON) / close - 1).reindex(pd.MultiIndex.from_frame(df[["instrument_id", "event_time"]])).to_numpy()
    print(f"frames {len(own)} {len(hist)} {len(df)}  {time.time() - t0:.0f}s", flush=True)
    base = cols + ev_cols
    sets = {"base": base, "pooled": base + ["segment_code"], "range": base + CAND["range"], "market_sector": base + CAND["market_sector"],
            "micro": base + CAND["micro"]}
    out = {"rule": "docs/M12_RULE.md", "windows": {k: v[:2] for k, v in WINDOWS.items()}, "windows_result": {}}
    for name, (a, b, cut) in WINDOWS.items():
        cut_t = pd.Timestamp(cut, tz=IST)
        base_tr = pd.concat([hist, own], ignore_index=True)
        base_tr = base_tr[base_tr.outcome_time <= cut_t]
        pool_tr = pd.concat([base_tr, df[df.outcome_time <= cut_t].reindex(columns=base_tr.columns)], ignore_index=True)
        day = df.event_time.dt.tz_localize(None)
        test = df[(day >= a) & (day <= b) & df.segment.isin(SEGMENTS)].reset_index(drop=True)
        y_tr, y = (lambda t: (t.fwd_rv > t.med_rv).astype(int).to_numpy())(base_tr), (test.fwd_rv > test.med_rv).astype(int).to_numpy()
        probs = {}
        for key, use in sets.items():
            tr = pool_tr if key == "pooled" else base_tr
            probs[key] = fit_predict_classifiers(tr[use].to_numpy(float), (tr.fwd_rv > tr.med_rv).astype(int).to_numpy(), test[use].to_numpy(float))["blend"]
        w = {"n_test": len(test), "auc": {k: round(float(roc_auc_score(y, p)), 4) for k, p in probs.items()}, "gain": {}}
        dates = test.event_time.to_numpy()
        ref = block_auc(dates, y, probs["base"])
        for key in sets:
            if key == "base":
                continue
            diff = block_auc(dates, y, probs[key]) - ref
            w["gain"][key] = {"auc_gain": round(w["auc"][key] - w["auc"]["base"], 4), "ci95": [round(float(q), 4) for q in np.percentile(diff, [2.5, 97.5])],
                              "p": float((diff <= 0).mean())}
        # level and ranges
        lv_tr, lv_te = np.log(base_tr.fwd_rv.to_numpy()), np.log(test.fwd_rv.to_numpy())
        Xtr, Xte = base_tr[cols].to_numpy(float), test[cols].to_numpy(float)
        lv_base = fit_predict_regressors(Xtr, lv_tr, Xte)["blend"]
        lv_q = fit_qlike_level(Xtr, lv_tr, Xte)
        q0, q1 = qlike(lv_te, lv_base), qlike(lv_te, lv_q)
        uniq, inv = np.unique(dates, return_inverse=True)
        rows = [np.flatnonzero(inv == i) for i in range(len(uniq))]
        rng, bs = np.random.default_rng(0), []
        for _ in range(500):
            st = rng.integers(0, len(uniq) - 20 + 1, size=len(uniq) // 20 + 1)
            idx = np.concatenate([rows[i] for s_ in st for i in range(s_, s_ + 20)])
            bs.append((q1 - q0)[idx].mean())
        w["qlike"] = {"base": round(float(q0.mean()), 4), "candidate": round(float(q1.mean()), 4), "diff_ci95": [round(float(q), 4) for q in np.percentile(bs, [2.5, 97.5])]}
        pooled_known = df[df.outcome_time <= cut_t].dropna(subset=["ret5"])
        zr = pooled_known.ret5.to_numpy() / np.exp(fit_predict_regressors(Xtr, lv_tr, pooled_known[cols].to_numpy(float))["blend"])
        lo_q, hi_q = np.quantile(zr, [0.05, 0.95])
        d = test.assign(logrv=lv_base).dropna(subset=["ret5"])
        w["coverage_90"] = conformal_coverage(d, lo_q, hi_q)
        out["windows_result"][name] = w
        print(name, json.dumps(w)[:600], f"{time.time() - t0:.0f}s", flush=True)
    (PROJECT_ROOT / "reports" / "vol_500.json").write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
