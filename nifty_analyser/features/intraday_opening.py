"""Opening range, breakout, fakeout, retest and gap events (T-175, IF-15). Definitions fixed in docs/INTRADAY_RULE.md section 12 before any study.

`events` returns per-bar boolean flags (a flag at a bar reads only bars up to it) and one row per session with the descriptive fields.
Descriptive context, never a signal (D-013)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_range_clock import END, SLOTS, atr_table

OR_BARS = {15: 3, 30: 6}
FAIL_WITHIN, RETEST_WITHIN, GAP_ATR = 3, 6, 0.5
FLAGS = [f"or{n}_{e}_{s}" for n in OR_BARS for e in ("break", "fail", "retest") for s in ("up", "down")] + ["gap_up_0920", "gap_down_0920"]
J = SLOTS.index(END)


def _first(mask: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Per row, the first column t with lo < t <= hi where mask is True, else -1."""
    t = np.arange(mask.shape[1])[None, :]
    ok = mask & (t > lo[:, None]) & (t <= hi[:, None])
    return np.where(ok.any(1), ok.argmax(1), -1)


def events(bars5: pd.DataFrame, daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """bars5: completed 5m bars (symbol, event_time, open, high, low, close), unique index. daily: symbol, event_time, high, low, close, prev_close."""
    b = bars5.sort_values(["symbol", "event_time"])
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    day, idx = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    keep = idx.notna().to_numpy()
    codes, uniq = pd.factorize((b.symbol + "|" + day)[keep])
    M = {}
    for c in ("open", "high", "low", "close"):
        a = np.full((len(uniq), len(SLOTS)), np.nan)
        a[codes, idx[keep].astype(int).to_numpy()] = b[c][keep].to_numpy()
        M[c] = a
    O, H, L, C = M["open"], M["high"], M["low"], M["close"]
    sym, dstr = (np.array(x) for x in zip(*[u.split("|") for u in uniq]))
    key = pd.MultiIndex.from_arrays([sym, dstr])
    atr = atr_table(daily).reindex(key).to_numpy()
    dd = daily.assign(day=pd.to_datetime(daily.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")).drop_duplicates(["symbol", "day"]).set_index(["symbol", "day"])
    pc = dd["prev_close"].reindex(key).to_numpy()
    n = len(uniq)
    F = {f: np.zeros((n, len(SLOTS)), bool) for f in FLAGS}
    sess = pd.DataFrame({"symbol": sym, "day": dstr, "complete": np.isfinite(C[:, :J + 1]).all(1) & np.isfinite(H[:, :J + 1]).all(1), "open": O[:, 0], "prev_close": pc, "atr": atr})
    rows = np.arange(n)
    for nm, m in OR_BARS.items():
        orh, orl = np.nanmax(H[:, :m], 1), np.nanmin(L[:, :m], 1)
        has = np.isfinite(C[:, :m]).all(1) & np.isfinite(H[:, :m]).all(1)
        sess[f"or{nm}_w_atr"] = np.where(has, (orh - orl) / O[:, 0] / atr, np.nan)
        lo0, hi_all = np.full(n, m - 1), np.full(n, J)
        up, dn = _first(C > orh[:, None], lo0, hi_all), _first(C < orl[:, None], lo0, hi_all)
        up, dn = np.where(has, up, -1), np.where(has, dn, -1)
        for side, br, bound, inside, touch, hold in (("up", up, orh, lambda x, bd: x <= bd, lambda: L <= orh[:, None], lambda: C > orh[:, None]),
                                                     ("down", dn, orl, lambda x, bd: x >= bd, lambda: H >= orl[:, None], lambda: C < orl[:, None])):
            ok = br >= 0
            F[f"or{nm}_break_{side}"][rows[ok], br[ok]] = True
            fail = np.where(ok, _first(inside(C, bound[:, None]), br, np.minimum(br + FAIL_WITHIN, J)), -1)
            ret = np.where(ok, _first(touch() & hold(), br, np.minimum(br + RETEST_WITHIN, J)), -1)
            F[f"or{nm}_fail_{side}"][rows[fail >= 0], fail[fail >= 0]] = True
            F[f"or{nm}_retest_{side}"][rows[ret >= 0], ret[ret >= 0]] = True
            sess[f"or{nm}_{side}_t"], sess[f"or{nm}_{side}_fail"], sess[f"or{nm}_{side}_retest"] = br, fail >= 0, ret >= 0
    gap = O[:, 0] / pc - 1
    g_atr = gap / atr
    sess["gap_atr"] = g_atr
    for name, cond in (("gap_up_0920", g_atr >= GAP_ATR), ("gap_down_0920", g_atr <= -GAP_ATR)):
        F[name][rows[np.nan_to_num(cond, nan=False).astype(bool)], 1] = True
    with np.errstate(invalid="ignore"):
        up_gap = gap > 0
        hit = np.where(up_gap[:, None], L[:, :J + 1] <= pc[:, None], H[:, :J + 1] >= pc[:, None]) & np.isfinite(C[:, :J + 1])
    sess["gap_filled"], sess["gap_fill_t"] = hit.any(1), np.where(hit.any(1), hit.argmax(1), -1)
    flags = pd.DataFrame({f: F[f][codes, idx[keep].astype(int).to_numpy()] for f in FLAGS}, index=b.index[keep]).reindex(bars5.index, fill_value=False)
    return flags.astype(bool), sess
