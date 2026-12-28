"""5-day risk of a mix of Nifty 500 names from price returns alone (F-604). Method and pass rule: docs/QUANT_RULE.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.eval.mix_risk import correlation

HORIZON, LOSS_K, WINDOW, NEEDED = 5, 1.561, 250, 200


def returns(bars: pd.DataFrame) -> pd.DataFrame:
    """Price returns by date and symbol; blank on quarantined days, on thin sessions and for moves of 40% or more."""
    from nifty_analyser.eval.var_backtest import daily_returns

    px = bars.pivot_table(index="event_time", columns="symbol", values="close", aggfunc="last").sort_index()
    px.index = px.index.tz_localize(None)
    r = daily_returns(px)
    bad = bars[bars.suspect.fillna(False).astype(bool)]
    for day, symbol in zip(bad.event_time.dt.tz_localize(None), bad.symbol):
        if day in r.index:
            r.loc[day, symbol] = np.nan
    return r


def volatility(r: pd.DataFrame) -> pd.DataFrame:
    """Each name's volatility over `HORIZON` sessions, known at the close of each date."""
    return np.sqrt((r ** 2).ewm(alpha=0.06, min_periods=60).mean() * HORIZON)


def mix_figures(holdings: dict[str, float], r: pd.DataFrame, multiplier: float) -> dict:
    """`holdings`: rupees by symbol. A name without 200 of the last 250 returns, or a recent close, is listed in `left_out`."""
    window = r.tail(WINDOW)
    used = [s for s, v in holdings.items() if v > 0 and s in window and window[s].count() >= NEEDED and window[s].tail(5).notna().any()]
    out = {"used": used, "left_out": sorted(set(holdings) - set(used))}
    if not used:
        return out
    money = np.array([holdings[s] for s in used], float)
    x = money / money.sum() * volatility(r[used]).iloc[-1].to_numpy() * multiplier
    corr = correlation(window[used].fillna(0).to_numpy(), "ewma", np.array(used))
    sigma = float(np.sqrt(x @ corr @ x))
    return out | {"amount": float(money.sum()), "typical_move": sigma, "typical_move_rupees": sigma * float(money.sum()),
                  "loss_95": LOSS_K * sigma, "loss_95_rupees": LOSS_K * sigma * float(money.sum()), "horizon_days": HORIZON}
