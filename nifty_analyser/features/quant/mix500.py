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
