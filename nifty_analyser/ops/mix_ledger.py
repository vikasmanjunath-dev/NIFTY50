"""Forward record of the mix figures (T-279), on fixed reference mixes so that nobody's holdings are written down.

Each entry holds, per mix, its names, forecast volatility and 1-in-20 loss. It is graded five sessions later: the
move in units of the forecast (should average 1 in size) and whether the loss was passed (should be 5%).

Shadow mixes (T-347) are a second, wider record of the same figures: 100 seeded mixes of 10 names, the size of a
personal portfolio, so that a verdict does not rest on a handful of mixes."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.ops.vol_forecast import is_late

KIND = "mix_forecast"
MIXES = 20
SHADOW_KIND = "shadow_mix_forecast"
SHADOWS = 100
SHADOW_SIZE = 10


def reference_mixes(names: list[str], seed: int = 0) -> list[list[str]]:
    """All names together, then random equal-money mixes of 5 to 15. The choice is stored with each entry."""
    rng = np.random.default_rng(seed)
    names = sorted(names)
    return [names] + [sorted(str(n) for n in rng.choice(names, int(rng.integers(5, 16)), replace=False)) for _ in range(MIXES - 1)]


def shadow_mixes(names: list[str], seed: int = 1) -> list[list[str]]:
    """The same names and seed give the same mixes, in any order of `names`."""
    rng = np.random.default_rng(seed)
    names = sorted(names)
    return [sorted(str(n) for n in rng.choice(names, SHADOW_SIZE, replace=False)) for _ in range(SHADOWS)]


def record(ledger, values: dict, forecasts: dict, kind: str = KIND) -> bool:
    """Once per data date and kind. `forecasts` is the 5-day entry of volatility_latest.json and must be of the same date."""
    date = values["as_of"]
    if forecasts.get("data_date") != date:
        return False
    usable = [n for n in values["mix"]["names"] if n in forecasts.get("forecasts", {})]
    if len(usable) < 30:
        return False
    rows = []
    for names in (reference_mixes if kind == KIND else shadow_mixes)(usable):
        m = mix_risk({n: 1.0 for n in names}, values, forecasts)
        rows.append({"names": names, "sigma": round(m["typical_move"], 6), "loss": None if m["loss_95"] is None else round(m["loss_95"]["loss"], 6)})
    payload = {"date": date, "horizon_days": values["mix"]["horizon_days"], "mixes": rows}
    return ledger.append(kind, payload, unless=lambda es: any(e["kind"] == kind and e["payload"]["date"] == date for e in es)) is not None


def graded(ledger, bars: pd.DataFrame, kind: str = KIND) -> pd.DataFrame:
    """date, z2 (mean squared move in forecast units) and breach (share of mixes past their loss figure), once the sessions have passed."""
    have = bars[bars.close.notna()]
    closes = have.assign(day=have.event_time.dt.strftime("%Y-%m-%d")).pivot_table(index="day", columns="instrument_id", values="close")
    days = list(closes.index)
    rows = []
    for e in ledger.read():
        p = e["payload"]
        if e["kind"] != kind or p["date"] not in closes.index or is_late(e["ts"], p["date"], days):
            continue
        start = days.index(p["date"])
        if start + p["horizon_days"] >= len(days):
            continue
        change = closes.iloc[start + p["horizon_days"]] / closes.iloc[start] - 1
        z2, breach = [], []
        for m in p["mixes"]:
            move = change.reindex(m["names"]).dropna()
            if len(move) < 0.9 * len(m["names"]):
                continue
            total = float(move.mean())                         # equal money, bought and held
            z2.append((np.log1p(total) / m["sigma"]) ** 2)
            if m["loss"] is not None:
                breach.append(total < -m["loss"])
        if z2:
            rows.append((p["date"], float(np.mean(z2)), float(np.mean(breach)) if breach else np.nan))
    return pd.DataFrame(rows, columns=["date", "z2", "breach"])
