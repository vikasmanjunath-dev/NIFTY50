"""Which 95% loss figure to show (T-226). Rule: docs/QUANT_RULE.md, committed first. Writes reports/var_study.json.
Run: python3 scripts/run_var_study.py     Reads nothing on or after the holdout start (2025-12-16).
     python3 scripts/run_var_study.py --500   The 500-name study by segment (T-302), once; writes reports/var_study500.json."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.var_backtest import block_interval, daily_returns

HOLDOUT, CONFIRM, STOCK_FROM = "2025-12-16", "2025-01-01", "2022-01-01"
LEVEL, BASELINE = 0.05, "historical_250"
WINDOWS = {"development": ("2009-06-01", "2024-12-31"), "confirm": (CONFIRM, "2025-12-15")}


def quantiles(r: pd.DataFrame, horizon: int) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Realised `horizon`-day return from each date, and each method's 5% quantile using only earlier rows."""
    total = r.rolling(horizon, min_periods=horizon).sum()
    target = total.shift(1 - horizon)
    sigma = np.sqrt((r ** 2).ewm(alpha=0.06, min_periods=60).mean()).shift(1)        # known before the date
    scale = sigma * np.sqrt(horizon)
    # residuals of periods that had ended before the date: the one ending at t-1 started at t-horizon
    z = total.shift(1) / scale.shift(horizon)
    own = z.rolling(750, min_periods=250).quantile(LEVEL)
    pool = z.stack().groupby(level=0).apply(lambda s: s.to_numpy())
    pooled, seen = [], []
    for day in z.index:                                                              # one quantile per month, from the last 750 dates
        if day in pool.index:
            seen.append(pool[day])
        seen = seen[-750:]
        stale = not pooled or day.month != pooled[-1][0].month
        value = float(np.quantile(np.concatenate(seen), LEVEL)) if stale and len(seen) >= 250 else (np.nan if stale else pooled[-1][1])
        pooled.append((day, value))
    pooled = pd.Series(dict(pooled))
    return target, {
        BASELINE: total.rolling(250, min_periods=240).quantile(LEVEL).shift(1),
        "ewma_normal": scale * -1.6449,
        "ewma_student5": scale * float(student.ppf(LEVEL, 5) * np.sqrt(3 / 5)),
        "filtered_own": scale * own,
        "filtered_pooled": scale.mul(pooled, axis=0),
    }


def judge(target: pd.DataFrame, q: dict[str, pd.DataFrame], windows: dict = WINDOWS) -> dict:
    """Every method on the same stock-days, by window, year and stock."""
    valid = target.notna()
    for frame in q.values():
        valid &= frame.notna()
    out = {}
    loss = {}
    for name, frame in q.items():
        breach = (target < frame).astype(float).where(valid)
        d = target - frame
        loss[name] = d.where(d < 0, 0).mul(LEVEL - 1) .add(d.where(d >= 0, 0).mul(LEVEL)).where(valid)
        res = {"by_year": {str(y): round(float(g.stack().mean()), 4) for y, g in breach.groupby(breach.index.year) if g.stack().size}}
        for window, (lo, hi) in windows.items():
            b = breach.loc[lo:hi]
            daily = b.mean(axis=1).dropna()
            ci = block_interval(daily.to_numpy(), level=0.90) if len(daily) else (np.nan, np.nan)
            res[window] = {"breach_rate": round(float(b.stack().mean()), 4), "interval_90": [round(c, 4) for c in ci], "days": int(len(daily)),
                           "worst_day_share": round(float(daily.max()), 3), "pinball_bp": round(float(loss[name].loc[lo:hi].stack().mean()) * 1e4, 3)}
        recent = breach.loc[STOCK_FROM:windows["confirm"][1]]
        rates = recent.mean()[recent.count() >= 250]
        res["stocks"] = {"judged": int(len(rates)), "share_2_to_8pct": round(float(((rates >= .02) & (rates <= .08)).mean()), 3),
                         "lowest": round(float(rates.min()), 4), "highest": round(float(rates.max()), 4)}
        out[name] = res
    for name, res in out.items():
        lo, hi = windows["confirm"]
        gain = (loss[BASELINE] - loss[name]).loc[lo:hi].mean(axis=1).dropna()
        ci = block_interval(gain.to_numpy()) if len(gain) else (np.nan, np.nan)
        lo_b, hi_b = res["confirm"]["interval_90"]
        res["gain_over_baseline_bp"] = [round(float(gain.mean()) * 1e4, 3), round(ci[0] * 1e4, 3), round(ci[1] * 1e4, 3)]
        res["meets_kr92"] = bool(lo_b <= LEVEL <= hi_b and res["stocks"]["share_2_to_8pct"] >= 0.9)
        res["adopt"] = bool(name != BASELINE and res["meets_kr92"] and ci[0] > 0)
    return out


def load_returns(until: str | None = HOLDOUT) -> pd.DataFrame:
    """Returns before the holdout; only scripts/study/run_holdout.py passes None."""
    from nifty_analyser.config import DATA_RAW_DIR
    from nifty_analyser.data.store import load_universe_bars

    old = pd.read_parquet(DATA_RAW_DIR / "history" / "bars.parquet")
    old = old[old.quality_flag != "FAIL"].assign(event_time=lambda d: pd.to_datetime(d.event_time, utc=True).dt.tz_convert("Asia/Kolkata"))
    bars = pd.concat([old, load_universe_bars()])
    if until is not None:
        bars = bars[bars.event_time < pd.Timestamp(HOLDOUT, tz="Asia/Kolkata")]
    px = bars.pivot_table(index="event_time", columns="instrument_id", values="close", aggfunc="last").sort_index()
    px.index = px.index.tz_localize(None)
    return daily_returns(px)


WINDOWS_500 = {"development": ("2021-01-01", "2024-12-31"), "confirm": (CONFIRM, "2025-12-15")}
REPORT_500 = ROOT / "reports" / "var_study500.json"


def returns_500(bars: pd.DataFrame) -> pd.DataFrame:
    """Price returns by date and symbol, blank on quarantined days."""
    px = bars.pivot_table(index="event_time", columns="symbol", values="close", aggfunc="last").sort_index()
    px.index = px.index.tz_localize(None)
    r = daily_returns(px)
    bad = bars[bars.suspect.fillna(False).astype(bool)]
    for day, symbol in zip(bad.event_time.dt.tz_localize(None), bad.symbol):
        if day in r.index:
            r.loc[day, symbol] = np.nan
    return r


def judge_segment(r: pd.DataFrame, horizon: int) -> dict:
    """One cell of the rule: pick on development, gate on confirm, then open the holdout only for a pass."""
    early = r[r.index < HOLDOUT]                                     # nothing from the holdout is in these numbers
    res = judge(*quantiles(early, horizon), windows=WINDOWS_500)
    method = min(res, key=lambda name: res[name]["development"]["pinball_bp"])
    chosen = res[method]
    out = {"method": method, "development": chosen["development"], "confirm": chosen["confirm"], "stocks": chosen["stocks"],
           "passes_confirm": chosen["meets_kr92"], "holdout": None, "show": False}
    if out["passes_confirm"]:
        target, q = quantiles(r, horizon)
        valid = target.notna() & q[method].notna()
        breach = (target < q[method]).astype(float).where(valid).loc[HOLDOUT:]
        daily = breach.mean(axis=1).dropna()
        low, high = block_interval(daily.to_numpy(), level=0.90)
        out["holdout"] = {"breach_rate": round(float(breach.stack().mean()), 4), "interval_90": [round(low, 4), round(high, 4)], "days": int(len(daily))}
        out["show"] = bool(low <= LEVEL <= high)
    return out


def main_500() -> None:
    from nifty_analyser.config import DATA_PROCESSED_DIR

    if REPORT_500.exists():
        sys.exit(f"{REPORT_500.name} exists: the holdout is opened once")
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "segment", "event_time", "close", "suspect"])
    bars = bars[bars.segment.notna()]
    rule = (ROOT / "docs" / "QUANT_RULE.md").read_bytes()
    cells = {}
    for segment, g in bars.groupby("segment"):
        r = returns_500(g)
        cells[segment] = {str(h): judge_segment(r, h) for h in (1, 5)}
        for h, c in cells[segment].items():
            print(f"{segment:6s} h={h} {c['method']:16s} confirm {c['confirm']['breach_rate']:.4f} {c['confirm']['interval_90']} "
                  f"stocks {c['stocks']['share_2_to_8pct']} holdout {c['holdout'] and c['holdout']['breach_rate']} show={c['show']}")
    report = {"rule_sha256": hashlib.sha256(rule).hexdigest(), "data_end": str(bars.event_time.max().date()),
              "names": int(bars.symbol.nunique()), "segments": cells}
    REPORT_500.write_text(json.dumps(report, indent=1) + "\n")


def main() -> None:
    r = load_returns()
    assert r.index.max() < pd.Timestamp(HOLDOUT)
    rule = (ROOT / "docs" / "QUANT_RULE.md").read_bytes()
    report = {"rule_sha256": hashlib.sha256(rule).hexdigest(), "data_end": str(r.index.max().date()), "names": r.shape[1],
              "horizons": {str(h): judge(*quantiles(r, h)) for h in (1, 5)}}
    (ROOT / "reports" / "var_study.json").write_text(json.dumps(report, indent=1) + "\n")
    for h, res in report["horizons"].items():
        for name, m in res.items():
            c = m["confirm"]
            print(f"h={h} {name:16s} confirm {c['breach_rate']:.4f} {c['interval_90']} stocks {m['stocks']['share_2_to_8pct']} "
                  f"gain {m['gain_over_baseline_bp']} kr92={m['meets_kr92']} adopt={m['adopt']}")
    print("rule", report["rule_sha256"][:12])


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main_500() if "--500" in sys.argv[1:] else main()
