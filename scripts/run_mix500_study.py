"""Do the mix figures for Nifty 500 names hold (F-604)? Rule: docs/QUANT_RULE.md, committed first. Writes reports/mix500_study.json, once.
Reads nothing on or after the holdout start (2025-12-16). Run: python3 scripts/run_mix500_study.py"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.mix_risk import correlation, past_multiplier, random_mixes, sigmas
from nifty_analyser.eval.var_backtest import block_interval
from nifty_analyser.features.quant import mix500

HOLDOUT, START, CONFIRM, LEVEL = "2025-12-16", "2021-01-01", ("2025-01-01", "2025-12-15"), 0.05
REPORT = ROOT / "reports" / "mix500_study.json"


def judge_group(r: pd.DataFrame, mixes: int = 1000, window: tuple[str, str] = CONFIRM, start: str = START) -> dict:
    """One group of names. `r` must already stop before the holdout."""
    vol = mix500.volatility(r)
    total = r.rolling(mix500.HORIZON, min_periods=mix500.HORIZON).sum().shift(-mix500.HORIZON)
    members = random_mixes(r.shape[1], mixes)
    days = {}
    for i, day in enumerate(r.index):
        if day < pd.Timestamp(start) or day > pd.Timestamp(window[1]):
            continue
        past = r.iloc[max(0, i + 1 - mix500.WINDOW): i + 1]
        ok = ((past.notna().sum() >= mix500.NEEDED) & vol.loc[day].notna() & total.loc[day].notna()).to_numpy()
        held = members[:, ok]
        held = held[held.sum(axis=1) >= 3] if ok.sum() >= 20 else held[:0]
        if not len(held):
            continue
        move = (held / held.sum(axis=1, keepdims=True)) @ total.loc[day].to_numpy()[ok]
        corr = correlation(past.loc[:, ok].fillna(0).to_numpy(), "ewma", np.arange(ok.sum()))
        days[day] = (move, sigmas(held, vol.loc[day].to_numpy()[ok], corr))
    dates = pd.DatetimeIndex(sorted(days))
    mult = past_multiplier(pd.Series([float(np.mean((days[d][0] / days[d][1]) ** 2)) for d in dates], index=dates), mix500.HORIZON)
    judged = [d for d in dates if d >= pd.Timestamp(window[0]) and np.isfinite(mult[d])]
    z = [days[d][0] / (days[d][1] * mult[d]) for d in judged]
    rate = np.array([float(np.mean(x < -mix500.LOSS_K)) for x in z])
    low, high = block_interval(rate, level=0.90)
    std = float(np.sqrt(np.mean([np.mean(x ** 2) for x in z])))
    return {"breach_rate": round(float(rate.mean()), 4), "interval_90": [round(low, 4), round(high, 4)], "std_z": round(std, 4),
            "dates": len(judged), "multiplier": round(float(mult.iloc[-1]), 4),
            "passes": bool(low <= LEVEL <= high and 0.9 <= std <= 1.1)}


def main() -> None:
    from nifty_analyser.config import DATA_PROCESSED_DIR

    if REPORT.exists():
        sys.exit(f"{REPORT.name} exists: the study is run once")
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "segment", "event_time", "close", "suspect"],
                           filters=[("event_time", "<", pd.Timestamp(HOLDOUT, tz="Asia/Kolkata"))])
    bars = bars[bars.segment.notna()]
    assert bars.event_time.max() < pd.Timestamp(HOLDOUT, tz="Asia/Kolkata")
    groups = {"all": bars} | {s: g for s, g in bars.groupby("segment")}
    cells = {}
    for name, g in groups.items():
        cells[name] = judge_group(mix500.returns(g))
        print(name, json.dumps(cells[name]))
    report = {"rule_sha256": hashlib.sha256((ROOT / "docs" / "QUANT_RULE.md").read_bytes()).hexdigest(),
              "data_end": str(bars.event_time.max().date()), "names": int(bars.symbol.nunique()), "groups": cells,
              "show": all(c["passes"] for c in cells.values())}
    REPORT.write_text(json.dumps(report, indent=1) + "\n")
    print("show", report["show"])


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
