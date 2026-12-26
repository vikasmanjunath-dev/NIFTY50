"""Next-session high-low spread: an 80% band for log(high/low), the one variant that passed docs/AUC_PLAN.md's range study.

The band describes how wide the next day may be, not where it will be: it says nothing about direction or opening gaps."""
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

from nifty_analyser.data.index_membership import instrument_ids_as_of, membership_mask
from nifty_analyser.features.day_range import EPS, FEATURES, range_frame
from nifty_analyser.features.volatility import build_volatility_frame
from nifty_analyser.features.volatility_events import add_event_features
from nifty_analyser.features.volatility_extra import extra_features

KEY = ["instrument_id", "event_time"]
LEVELS = (0.1, 0.9)
LEDGER_KIND = "range_forecast"
_PARAMS = dict(objective="quantile", n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=500, subsample=0.8,
               subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, random_state=42, n_jobs=4, verbose=-1)


def dataset(bars, vix, announcements, meetings, require_target: bool = True):
    df, cols = build_volatility_frame(bars, 1, vix, announcements)
    extra, extra_cols = extra_features(bars)
    df = df.merge(extra, on=KEY, how="left").merge(range_frame(bars), on=KEY, how="left")
    df, event_cols = add_event_features(df, meetings, 1)
    needed = ["base_atr", "base_ewma", "rng_ewma_rel", "har_66"] + (["next_range", "outcome_time"] if require_target else [])
    return df.dropna(subset=needed).reset_index(drop=True), cols + extra_cols + event_cols + FEATURES


def fit_predict_bands(train: pd.DataFrame, valid: pd.DataFrame, cols: list[str], params: dict | None = None) -> np.ndarray:
    """(n, 2) array of 10% and 90% quantiles of the next session's log(high/low)."""
    target = np.log((train.next_range + EPS) / train.base_ewma)
    X, V = train[cols].to_numpy(float), valid[cols].to_numpy(float)
    out = np.column_stack([np.exp(LGBMRegressor(**(params or _PARAMS), alpha=q).fit(X, target).predict(V)) * valid.base_ewma.to_numpy() - EPS
                           for q in LEVELS])
    return np.sort(np.clip(out, 0, None), axis=1)


def latest_ranges(bars, vix, announcements, meetings, history: pd.DataFrame | None = None, latest_date=None) -> pd.DataFrame:
    """Band for the session after the newest complete date, for current index members; trained on realised rows only."""
    df, cols = dataset(bars, vix, announcements, meetings, require_target=False)
    df = df[membership_mask(df).to_numpy()]
    train = df.dropna(subset=["next_range", "outcome_time"])
    if history is not None:
        train = pd.concat([history.reindex(columns=train.columns), train], ignore_index=True)
    day = latest_date if latest_date is not None else df.event_time.max()
    live = df[(df.event_time == day) & df.instrument_id.isin(instrument_ids_as_of(day))]
    bands = fit_predict_bands(train, live, cols)
    return pd.DataFrame({"instrument_id": live.instrument_id.to_numpy(), "event_time": live.event_time.to_numpy(),
                         "low": bands[:, 0], "high": bands[:, 1], "atr": live.base_atr.to_numpy(), "ewma": live.base_ewma.to_numpy()})


def record_ranges(ledger, ranges: pd.DataFrame) -> bool:
    """Once per data date, checked under the ledger lock."""
    date = str(pd.Timestamp(ranges.event_time.iloc[0]).date())
    rows = [{"instrument_id": r.instrument_id, "low": round(float(r.low), 6), "high": round(float(r.high), 6), "atr": round(float(r.atr), 6)}
            for r in ranges.itertuples()]
    return ledger.append(LEDGER_KIND, {"date": date, "forecasts": rows},
                         unless=lambda es: any(e["kind"] == LEDGER_KIND and e["payload"]["date"] == date for e in es)) is not None


def ranges_as_recorded(shown: dict, ledger, date: str) -> dict:
    """The recorded band for every name on the record of `date`: a rerun must not show a band other than the one graded."""
    for e in ledger.read():
        if e["kind"] == LEDGER_KIND and e["payload"]["date"] == date:
            for row in e["payload"]["forecasts"]:
                if row["instrument_id"] in shown:
                    shown[row["instrument_id"]] = {k: round(row[k], 5) for k in ("low", "high", "atr")}
    return shown


def grade_ranges(ledger, bars: pd.DataFrame) -> dict:
    """Coverage of recorded bands once the following session exists. A missing recorded-day bar is skipped, never shifted."""
    by_name = {i: g.sort_values("event_time") for i, g in bars.groupby("instrument_id")}
    days = {i: g.event_time.dt.strftime("%Y-%m-%d").to_numpy() for i, g in by_name.items()}
    inside, sessions = [], set()
    for e in ledger.read():
        if e["kind"] != LEDGER_KIND:
            continue
        date = e["payload"]["date"]
        for f in e["payload"]["forecasts"]:
            g = by_name.get(f["instrument_id"])
            if g is None:
                continue
            i = int(np.searchsorted(days[f["instrument_id"]], date))
            if i + 1 < len(g) and days[f["instrument_id"]][i] == date:
                actual = np.log(g.high.iloc[i + 1] / g.low.iloc[i + 1])
                inside.append(f["low"] <= actual <= f["high"])
                sessions.add(date)
    return {"n": len(inside), "sessions": len(sessions), "coverage_80": round(float(np.mean(inside)), 4)} if inside else {"n": 0, "sessions": 0}
