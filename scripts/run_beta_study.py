"""Which beta to show (T-227). Rule: docs/QUANT_RULE.md. Target: beta realised over the next 63 sessions against the Nifty 50.
Writes reports/beta_study.json. Run: python3 scripts/run_beta_study.py"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.var_backtest import block_interval

spec = importlib.util.spec_from_file_location("var_study", ROOT / "scripts" / "run_var_study.py")
loss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loss)
AHEAD, STEP, BASELINE = 63, 21, "ols_250"


def beta(x: pd.DataFrame, m: pd.Series) -> pd.Series:
    """Slope of each column on the market over the rows where both exist."""
    both = x.notna() & m.notna().to_numpy()[:, None]
    mm = pd.DataFrame(np.where(both, m.to_numpy()[:, None], np.nan), index=x.index, columns=x.columns)
    xx = x.where(both)
    return ((xx - xx.mean()) * (mm - mm.mean())).sum() / ((mm - mm.mean()) ** 2).sum()


def estimates(past: pd.DataFrame, market: pd.Series) -> dict[str, pd.Series]:
    b = beta(past, market)
    w = np.sqrt(0.97 ** np.arange(len(past) - 1, -1, -1))        # weights enter both sides, so they multiply the rows
    return {BASELINE: b, "shrunk": 0.67 * b + 0.33, "ewma": beta(past.mul(w, axis=0), market * w)}


def study(r: pd.DataFrame, market: pd.Series, windows: dict = loss.WINDOWS) -> dict:
    """Squared error against the next 63 sessions, on month-spaced dates."""
    rows = []
    for i in range(250, len(r) - AHEAD + 1, STEP):
        past, future = r.iloc[i - 250:i], r.iloc[i:i + AHEAD]
        ok = (past.notna().sum() >= 240) & (future.notna().sum() >= 55)
        if not ok.any():
            continue
        truth = beta(future.loc[:, ok], market.iloc[i:i + AHEAD])
        for name, guess in estimates(past.loc[:, ok], market.iloc[i - 250:i]).items():
            rows.append({"date": r.index[i], "end": r.index[i + AHEAD - 1], "method": name, "error": float(((guess - truth) ** 2).mean())})
    errors = pd.DataFrame(rows)
    out = {}
    for window, (lo, hi) in windows.items():
        e = errors[(errors.date >= lo) & (errors.end <= hi)].pivot(index="date", columns="method", values="error")
        for name in e.columns:
            if e.empty:
                continue
            gain = (e[BASELINE] - e[name]).to_numpy()
            ci = block_interval(gain, block=3) if len(gain) else (np.nan, np.nan)      # 3 monthly steps overlap one target
            out.setdefault(name, {})[window] = {"rmse": round(float(np.sqrt(e[name].mean())), 4), "dates": len(e),
                                                "gain_interval": [round(float(c), 4) for c in ci]}
    for name in out:
        out[name]["adopt"] = bool(name != BASELINE and out[name].get("confirm", {"gain_interval": [-1]})["gain_interval"][0] > 0)
    return out


def wide_share(r: pd.DataFrame, market: pd.Series) -> float:
    """K-11: share of names whose 95% half-width on the latest 250 sessions is over 0.5."""
    past, m = r.tail(250), market.tail(250)
    ok = past.notna().sum() >= 240
    past = past.loc[:, ok]
    b = beta(past, m)
    resid = past.sub(past.mean()) - np.outer(m - m.mean(), b)
    se = np.sqrt((resid ** 2).sum() / (past.notna().sum() - 2)) / np.sqrt(((m - m.mean()) ** 2).sum())
    return float((1.96 * se > 0.5).mean())


def load_market(dates: pd.DatetimeIndex) -> pd.Series:
    from nifty_analyser.config import DATA_RAW_DIR

    nifty = pd.read_parquet(DATA_RAW_DIR / "global" / "nifty.parquet")
    close = nifty.set_index(pd.to_datetime(nifty.available_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()).close
    return np.log(close[~close.index.duplicated(keep="last")].reindex(dates)).diff()


def main() -> None:
    r = loss.load_returns()
    market = load_market(r.index)
    report = {"rule_sha256": hashlib.sha256((ROOT / "docs" / "QUANT_RULE.md").read_bytes()).hexdigest(), "data_end": str(r.index.max().date()),
              "market_days_missing": int(market.isna().sum()), "methods": study(r, market), "k11_wide_share": round(wide_share(r, market), 3)}
    (ROOT / "reports" / "beta_study.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
