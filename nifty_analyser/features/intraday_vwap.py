"""VWAP toolkit for intraday bars (T-176, KR8.4): session VWAP, anchored VWAP, volume-weighted bands and the mean-reversion half-life of
close minus VWAP. Every value at a bar uses that bar and earlier bars of the same session only (no look-ahead, T-178).

The typical price of a bar is (high + low + close) / 3. Bars with no volume add nothing, so VWAP is NaN until the first bar that traded.
The Yahoo feed drops most opening-bar volume (B-80), so the first VWAP values sit slightly off the exchange's; the toolkit does not hide that."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST


def _day(bars: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")


def _cum(bars: pd.DataFrame, restart: pd.Series | None = None) -> pd.DataFrame:
    """Running sums of volume, volume x price and volume x price^2 per (symbol, session), restarting where `restart` is True.
    Rows must already be in time order inside each symbol."""
    tp = (bars.high + bars.low + bars.close) / 3
    x = pd.DataFrame({"symbol": bars.symbol.values, "day": _day(bars).values, "v": bars.volume.values.astype(float)}, index=bars.index)
    x["pv"], x["pv2"] = x.v * tp, x.v * tp ** 2
    key = [x.symbol, x.day]
    if restart is not None:
        key.append(restart.astype(int).groupby([x.symbol, x.day]).cumsum())
    g = x.groupby(key)
    return g[["v", "pv", "pv2"]].cumsum()


def session_vwap(bars: pd.DataFrame) -> pd.Series:
    """Running VWAP from the session's first bar."""
    c = _cum(bars)
    return (c.pv / c.v).where(c.v > 0)


def anchored_vwap(bars: pd.DataFrame, anchor: pd.Series) -> pd.Series:
    """Running VWAP restarted at each bar where `anchor` is True (an event bar, the day's high, 09:45 ...); NaN before the first anchor of a session."""
    seen = anchor.astype(int).groupby([bars.symbol, _day(bars)]).cumsum() > 0
    c = _cum(bars, restart=anchor)
    return (c.pv / c.v).where((c.v > 0) & seen)


def bands(bars: pd.DataFrame, ks=(1.0, 2.0)) -> pd.DataFrame:
    """VWAP and volume-weighted standard-deviation bands: vwap, sd, then vwap_up_k and vwap_dn_k for each k."""
    c = _cum(bars)
    vwap = (c.pv / c.v).where(c.v > 0)
    sd = np.sqrt(((c.pv2 / c.v) - vwap ** 2).clip(lower=0))
    out = pd.DataFrame({"vwap": vwap, "sd": sd})
    for k in ks:
        out[f"up_{k:g}"], out[f"dn_{k:g}"] = vwap + k * sd, vwap - k * sd
    return out


def ou_half_life(dev: pd.Series, session: pd.Series) -> float:
    """Half-life, in bars, of a deviation series under an AR(1) fit within sessions: x[t] = a + phi x[t-1], half-life = -ln 2 / ln phi.
    Pairs never cross a session boundary. NaN when phi is not in (0, 1): no reversion to speak of, or an alternating series."""
    x = pd.DataFrame({"d": dev.values, "s": session.values}).dropna()
    prev = x.groupby("s").d.shift()
    ok = prev.notna()
    if ok.sum() < 30:
        return float("nan")
    y, z = x.d[ok].to_numpy(), prev[ok].to_numpy()
    zc = z - z.mean()
    denom = float((zc ** 2).sum())
    if denom == 0:
        return float("nan")
    phi = float((zc * (y - y.mean())).sum() / denom)
    return float(-np.log(2) / np.log(phi)) if 0 < phi < 1 else float("nan")
