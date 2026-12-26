"""How often each verdict rule passes by chance (T-346). Writes reports/rule_power.json.
Run: python3 scripts/study/rule_power.py   Uses prices to 2024-12-31 and the back-test forecasts; nothing from the loss holdout."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.var_backtest import daily_returns
END = pd.Timestamp("2024-12-31", tz="Asia/Kolkata")


def timely_odds(miss: float) -> dict:
    """Chance of meeting each timely-record target if each day is missed with probability `miss`, independently."""
    return {"march_90pct_of_21": float(binom.cdf(2, 21, miss)), "q4_98pct_of_62": float(binom.cdf(1, 62, miss)),
            "year_95pct_of_248": float(binom.cdf(12, 248, miss))}


def auc_odds(forecasts: pd.DataFrame, dates: int, step: int = 3) -> dict:
    """Pooled AUC over every block of `dates` consecutive data dates."""
    by = [g for _, g in forecasts.groupby("event_time", sort=True)]
    values = []
    for start in range(0, len(by) - dates + 1, step):
        block = pd.concat(by[start:start + dates])
        if block.y.nunique() > 1:
            values.append(roc_auc_score(block.y, block.p))
    a = np.array(values)
    return {"p_at_least_0.65": float((a >= .65).mean()), "p_below_0.55": float((a < .55).mean()),
            "p_at_least_0.60": float((a >= .60).mean()), "windows": len(a), "independent_windows": len(by) // dates}


def breach_band(breaches: list[np.ndarray], sessions: int, seed: int = 1, draws: int = 30) -> dict:
    """Spread of the breach rate over `sessions` days for a figure that is right on average."""
    rng = np.random.default_rng(seed)
    v = np.array([e[a:a + sessions].mean() for e in breaches for a in rng.integers(0, len(e) - sessions, draws)])
    q05, q95, q99 = np.quantile(v, [.05, .95, .99])
    return {"q05": float(q05), "q95": float(q95), "q99": float(q99), "p_inside_3_to_7pct": float(((v >= .03) & (v <= .07)).mean())}


def mix_breaches(returns: pd.DataFrame, mixes: int = 200, names: int = 10, seed: int = 1) -> list[np.ndarray]:
    """Daily breaches of the 250-day historical 5% quantile for random equal-weight mixes."""
    rng = np.random.default_rng(seed)
    pool = returns.columns[returns.loc["2012":].notna().mean() > 0.95]
    out = []
    for _ in range(mixes):
        p = returns[rng.choice(pool, names, replace=False)].mean(axis=1)
        out.append((p < p.rolling(250, min_periods=240).quantile(.05).shift(1)).loc["2009-06":].to_numpy(float))
    return out


def load_returns() -> pd.DataFrame:
    from nifty_analyser.config import DATA_RAW_DIR
    from nifty_analyser.data.store import load_universe_bars

    old = pd.read_parquet(DATA_RAW_DIR / "history" / "bars.parquet")
    old = old[old.quality_flag != "FAIL"].assign(event_time=lambda d: pd.to_datetime(d.event_time, utc=True).dt.tz_convert("Asia/Kolkata"))
    bars = pd.concat([old, load_universe_bars()])
    px = bars[bars.event_time <= END].pivot_table(index="event_time", columns="instrument_id", values="close", aggfunc="last").sort_index()
    return daily_returns(px)


def main() -> None:
    from nifty_analyser.config import DATA_PROCESSED_DIR

    forecasts = pd.read_parquet(DATA_PROCESSED_DIR / "vol_oos_h5.parquet")
    breaches = mix_breaches(load_returns())
    report = {"timely": {str(m): timely_odds(m) for m in (.02, .05, .10)},
              "auc_5d": {str(n): auc_odds(forecasts, n) for n in (60, 70, 200)},
              "one_mix_breaches": {str(n): breach_band(breaches, n) for n in (40, 125, 230)}}
    out = ROOT / "reports" / "rule_power.json"
    out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
