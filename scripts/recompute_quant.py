"""Recompute the Quant Lens numbers a second way and compare with data/processed/quant.json (T-236).

The arithmetic here is written out again with numpy loops and its own text parsing; it shares only the loading of the stored
price files. Not covered: the mix level multiplier (a history of forecasts) and margins and growth (plain ratios of one row).
Run after scripts/build_quant.py: python3 scripts/recompute_quant.py   (exit 1 on any mismatch)."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.data.store import load_universe_bars


def returns_table(current: pd.DataFrame) -> pd.DataFrame:
    old = pd.read_parquet(DATA_RAW_DIR / "history" / "bars.parquet")
    old = old[old.quality_flag != "FAIL"].assign(event_time=pd.to_datetime(old.event_time, utc=True).dt.tz_convert("Asia/Kolkata"))
    px = pd.concat([old, current]).pivot_table(index="event_time", columns="instrument_id", values="close", aggfunc="last").sort_index()
    px.index = px.index.tz_localize(None)
    count = px.notna().sum(axis=1)
    px = px[count >= count.rolling(21, center=True, min_periods=1).median() / 2]
    r = np.log(px).diff()
    return r.where(r.abs() < 0.4)


def facts(close: np.ndarray, volume: np.ndarray) -> dict:
    n, last = len(close), close[-1]
    r = np.log(close[1:] / close[:-1])
    year = close[-252:]
    sd = lambda x: float(np.std(x, ddof=1))
    peak, deepest = year[0], 0.0
    for c in year:
        peak = max(peak, c)
        deepest = min(deepest, c / peak - 1)
    twenty = [sum(r[i - 19: i + 1]) for i in range(19, len(r))]
    calmer = [sd(r[i - 19: i + 1]) for i in range(19, len(r))][-1260:]
    out = {"vol_20d": (250, lambda: sd(r[-20:]) * 252**0.5), "vol_66d": (250, lambda: sd(r[-66:]) * 252**0.5),
           "vol_percentile": (250, lambda: sum(v < sd(r[-20:]) for v in calmer) / len(calmer)),
           "drawdown": (250, lambda: last / max(year) - 1), "max_drawdown": (250, lambda: deepest), "worst_day": (250, lambda: float(np.expm1(min(r)))),
           "worst_20d": (250, lambda: float(np.expm1(min(twenty)))), "from_high": (250, lambda: last / max(year) - 1),
           "from_low": (250, lambda: last / min(year) - 1), "vs_50d": (50, lambda: last / np.mean(close[-50:]) - 1),
           "vs_200d": (200, lambda: last / np.mean(close[-200:]) - 1), "traded_value": (250, lambda: float(np.median(close[-20:] * volume[-20:]))),
           "relative_volume": (250, lambda: float(np.median(volume[-20:]) / np.median(volume[-252:])))}
    for key, back, need in (("1m", 21, 22), ("3m", 63, 64), ("6m", 126, 127), ("12m", 252, 253)):
        out[f"return_{key}"] = (need, lambda back=back: last / close[-back - 1] - 1)
    return {k: (float(f()) if n >= need else None) for k, (need, f) in out.items()}


def loss_1d(x: np.ndarray):
    have = np.flatnonzero(~np.isnan(x))
    if len(have) < 60:
        return None
    w = 0.94 ** (len(x) - 1 - have)
    sigma = np.sqrt(np.sum(w * x[have] ** 2) / np.sum(w))
    return float(-np.expm1(sigma * student.ppf(0.05, 5) * np.sqrt(3 / 5)))


def loss_5d(x: np.ndarray):
    totals = [x[i - 4: i + 1].sum() for i in range(len(x) - 250, len(x))]
    totals = [v for v in totals if np.isfinite(v)]
    return float(-np.expm1(np.quantile(totals, 0.05))) if len(totals) >= 240 else None


def beta(x: np.ndarray, m: np.ndarray):
    both = np.isfinite(x) & np.isfinite(m)
    if both.sum() < 200:
        return None
    a, b = x[both] - x[both].mean(), m[both] - m[both].mean()
    return float(0.67 * (a @ b) / (b @ b) + 0.33)


def factor_and_dividend(subject: str) -> tuple[float, float | None]:
    s = " ".join(subject.split()).lower()
    f = 1.0
    bonus = re.search(r"bonus\D*?(\d+)\s*:\s*(\d+)", s)
    if bonus and not re.search(r"debenture|preference|ncrps", s):
        f *= int(bonus[2]) / (int(bonus[1]) + int(bonus[2]))
    split = re.search(r"(?:split|sub-?division|consolidation).*?from\D*?([\d.]*\d).*?to\D*?([\d.]*\d)", s)
    if split:
        f *= float(split[2]) / float(split[1])
    rupees = None
    if "dividend" in s:
        rupees = sum(float(v) for v in re.findall(r"\br[se]\b\.?\s*-?\s*([\d.]*\d)", s)) or float("nan")
    return f, rupees


def differences(stored: dict, ours: dict, tolerance: float = 1e-8) -> list[str]:
    """Keys whose two values disagree, including one side having a value and the other none."""
    bad = []
    for k in ours:
        a, b = stored.get(k), ours[k]
        if (a is None) != (b is None) or (a is not None and abs(a - b) > tolerance * max(1.0, abs(b))):
            bad.append(f"{k}: stored {a}, recomputed {b}")
    return bad


def main() -> None:
    values = json.loads((DATA_PROCESSED_DIR / "quant.json").read_text())
    as_of = pd.Timestamp(values["as_of"])      # a plain date, like the times below
    bars = load_universe_bars()
    bars = bars[bars.instrument_id.isin(NIFTY50) & bars.close.notna()]
    r = returns_table(load_universe_bars())
    r = r[[c for c in r.columns if c in NIFTY50]]
    nifty = pd.read_parquet(DATA_RAW_DIR / "global" / "nifty.parquet")
    day = pd.to_datetime(nifty.available_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()
    close = pd.Series(nifty.close.to_numpy(), index=day)
    market = np.log(close[~close.index.duplicated(keep="last")].reindex(r.index)).diff().to_numpy()
    raw = json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text())
    actions = raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
    quarters = pd.concat([pd.read_parquet(DATA_RAW_DIR / f"{n}.parquet") for n in ("fundamentals_nifty50", "insurance_fundamentals_nifty50")])
    for c in ("event_time", "available_time"):
        quarters[c] = pd.to_datetime(quarters[c], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

    found, checked = [], 0
    for iid, g in bars.groupby("instrument_id"):
        g = g.sort_values("event_time")
        stored = values["stocks"][iid]
        last = float(g.close.iloc[-1])
        ours = facts(g.close.to_numpy(float), g.volume.to_numpy(float))
        have = {k: v["value"] for k, v in stored["facts"].items()}
        current = str(g.event_time.iloc[-1].date()) == values["as_of"]
        if current and iid in r:
            x = r[iid].to_numpy()
            for key, value in (("var95_1d", loss_1d(x)), ("var95_5d", loss_5d(x))):
                ours[key], have[key] = value, stored.get(key, {}).get("loss")
            ours["beta"], have["beta"] = beta(x[-250:], market[-250:]), stored.get("beta", {}).get("value")

        symbols = (NIFTY50[iid].symbol, *NIFTY50[iid].aliases)
        mine = {}
        for a in actions:
            when = pd.to_datetime(a.get("exDate"), format="%d-%b-%Y", errors="coerce")
            if a["symbol"].strip() in symbols and pd.notna(when) and when <= as_of:
                mine[(when, " ".join((a.get("subject") or "").split()).lower())] = factor_and_dividend(a.get("subject") or "")
        after = lambda t: float(np.prod([f for (when, _), (f, _) in mine.items() if when > t]))
        if "pe" in stored["company"]:
            q = quarters[quarters.instrument_id == iid]
            q = q[q.available_time.dt.normalize() <= as_of].sort_values("event_time").drop_duplicates("event_time", keep="last").tail(4)
            eps = sum(e * after(t.normalize()) for e, t in zip(q.eps_basic, q.available_time))
            ours["pe"], have["pe"] = last / eps, stored["company"]["pe"]
        if "dividend_yield" in stored["company"]:
            paid = sum(rupees * after(when) for (when, _), (_, rupees) in mine.items() if rupees is not None and when > as_of - pd.DateOffset(years=1))
            ours["dividend_yield"], have["dividend_yield"] = paid / last, stored["company"]["dividend_yield"]
        checked += len(ours)
        found += [f"{iid} {d}" for d in differences(have, ours)]

    mix = values["mix"]
    window = r.tail(250)
    names = [c for c in window.columns if window[c].notna().sum() >= 200]
    x = window[names].fillna(0).to_numpy()
    x = (x - x.mean(axis=0)) * np.sqrt(0.97 ** np.arange(len(x) - 1, -1, -1))[:, None]
    cov = x.T @ x
    corr = cov / np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    checked += corr.size
    if names != mix["names"] or np.abs(np.array(mix["correlation"]) - corr).max() > 6e-5:
        found.append("mix correlation differs")

    print(f"{len(values['stocks'])} stocks, {checked} values compared, {len(found)} mismatches")
    for line in found[:15]:
        print(" ", line)
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
