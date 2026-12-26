"""Which co-movement method for mix volatility (T-228). Rule: docs/QUANT_RULE.md. Writes reports/cov_study.json.
Uses the walk-forward 5-day volatility forecasts and returns before the holdout. Run: python3 scripts/run_cov_study.py"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.mix_risk import correlation, past_multiplier, random_mixes, sigmas
from nifty_analyser.eval.var_backtest import block_interval

spec = importlib.util.spec_from_file_location("var_study", ROOT / "scripts" / "run_var_study.py")
loss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loss)
HORIZON, BASELINE = 5, "sample_250"
WINDOWS = {"development": ("2022-04-08", "2024-12-31"), "confirm": loss.WINDOWS["confirm"]}


def per_date(r: pd.DataFrame, vol: pd.DataFrame, sectors: dict, mixes: int = 1000, end: str | None = None) -> dict:
    """For each forecast date, each method's forecast volatility and the realised move of every mix."""
    names = list(vol.columns)
    members = random_mixes(len(names), mixes)
    total = r.reindex(columns=names).rolling(HORIZON, min_periods=HORIZON).sum().shift(-HORIZON)   # the sessions after the date
    out = {}
    for day in vol.index:
        if day not in r.index or (end and day > pd.Timestamp(end)):
            continue
        window = r.loc[:day, names].tail(250)
        ok = ((window.notna().sum() >= 200) & vol.loc[day].notna() & total.loc[day].notna()).to_numpy()
        if ok.sum() < 20:
            continue
        x = window.loc[:, ok].fillna(0).to_numpy()
        held = members[:, ok]
        keep = held.sum(axis=1) >= 3
        held = held[keep]
        move = (held / held.sum(axis=1, keepdims=True)) @ total.loc[day].to_numpy()[ok]
        sec = np.array([sectors.get(n, n) for n, o in zip(names, ok) if o])
        v = vol.loc[day].to_numpy()[ok]
        kinds = {BASELINE: "sample", "ewma": "ewma", "factor": "factor"}
        out[day] = (move, {name: sigmas(held, v, correlation(x, kind, sec)) for name, kind in kinds.items()})
    return out


def judge(days: dict, windows: dict = WINDOWS) -> dict:
    """The baseline is the live method (no level correction); candidates carry a correction fitted on earlier dates only."""
    names = next(iter(days.values()))[1]
    series = {}
    for name in names:
        raw = pd.Series({d: float(np.mean((m / s[name]) ** 2)) for d, (m, s) in days.items()}).sort_index()
        mult = pd.Series(1.0, index=raw.index) if name == BASELINE else past_multiplier(raw, HORIZON)
        qlike = pd.Series({d: float(np.mean((m / (s[name] * mult[d])) ** 2 + 2 * np.log(s[name] * mult[d]))) for d, (m, s) in days.items()}).sort_index()
        series[name] = (raw / mult ** 2, qlike)
    out = {}
    for name, (z2, qlike) in series.items():
        out[name] = {}
        for window, (lo, hi) in windows.items():
            z, q = z2.loc[lo:hi].dropna(), qlike.loc[lo:hi].dropna()
            if z.empty:
                continue
            gain = (series[BASELINE][1].loc[q.index] - q).to_numpy()
            out[name][window] = {"std_z": round(float(np.sqrt(z.mean())), 4), "qlike": round(float(q.mean()), 4), "dates": len(z),
                                 "gain_interval": [round(float(c), 4) for c in block_interval(gain)]}
        c = out[name].get("confirm")                              # the rule: level in 0.9-1.1 and QLIKE not worse
        out[name]["adopt"] = bool(name != BASELINE and c and 0.9 <= c["std_z"] <= 1.1 and c["qlike"] <= out[BASELINE]["confirm"]["qlike"])
    return out


def load(horizon: int = HORIZON):
    from nifty_analyser.config import DATA_PROCESSED_DIR
    from nifty_analyser.data.instrument_master import NIFTY50

    d = pd.read_parquet(DATA_PROCESSED_DIR / f"vol_oos_h{horizon}.parquet")
    d = d.assign(day=d.event_time.dt.tz_localize(None).dt.normalize(), v=np.exp(d.r))
    return d.pivot_table(index="day", columns="instrument_id", values="v"), {i: x.sector for i, x in NIFTY50.items()}


def main() -> None:
    vol, sectors = load()
    r = loss.load_returns()                                                    # already stops before the holdout
    result = judge(per_date(r, vol.loc[:loss.WINDOWS["confirm"][1]], sectors))
    report = {"rule_sha256": hashlib.sha256((ROOT / "docs" / "QUANT_RULE.md").read_bytes()).hexdigest(), "data_end": str(r.index.max().date()),
              "methods": result}
    (ROOT / "reports" / "cov_study.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
