"""Intraday equity cost model (T-168, A-14, R-23). Statutory charges are exact decimals from a dated table; spread and impact are estimates.

Source of the table: Zerodha published charges page, https://zerodha.com/charges/ (NSE equity intraday column), read 2026-12-20. That is a
broker's copy of the exchange and government schedules, not the schedules themselves, and the page shows no effective date: rates are
therefore labelled `as_of` the day they were read, and a study that needs an older day must pass its own table (A-14 stays open until
the official circulars are cited; the table is one place to change)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import numpy as np

CHARGES = [{
    "as_of": "2026-12-20", "source": "https://zerodha.com/charges/ (NSE equity intraday), read 2026-12-20; no effective date shown",
    "brokerage_pct": "0.0003", "brokerage_cap": "20",   # 0.03% or Rs 20 per executed order, whichever is lower: an input, brokers differ
    "stt_sell_pct": "0.00025",                           # 0.025% on the sell side
    "exchange_pct": "0.0000307",                         # NSE equity cash 0.00307% of turnover
    "sebi_per_crore": "10",                              # Rs 10 per crore of turnover
    "stamp_buy_pct": "0.00003",                          # 0.003% on the buy side
    "gst_pct": "0.18",                                   # on brokerage + SEBI fee + exchange charge
}]
PAISA = Decimal("0.01")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _r(x: Decimal) -> Decimal:
    return x.quantize(PAISA, rounding=ROUND_HALF_UP)


def table_for(table: list[dict] | None = None) -> dict:
    return (table or CHARGES)[-1]


def charges(buy_value, sell_value, orders: int = 2, table: list[dict] | None = None) -> dict:
    """Rupee charges of one round trip: `buy_value` and `sell_value` are price x quantity of each leg. Every line is rounded to the paisa
    before it is added, as a contract note does. Brokerage is per leg, capped per executed order."""
    t, buy, sell = table_for(table), _d(buy_value), _d(sell_value)
    cap, pct = _d(t["brokerage_cap"]), _d(t["brokerage_pct"])
    brokerage = _r(min(pct * buy, cap)) + _r(min(pct * sell, cap))
    turnover = buy + sell
    out = {"brokerage": brokerage, "stt": _r(_d(t["stt_sell_pct"]) * sell), "exchange": _r(_d(t["exchange_pct"]) * turnover),
           "sebi": _r(_d(t["sebi_per_crore"]) / Decimal(10_000_000) * turnover), "stamp": _r(_d(t["stamp_buy_pct"]) * buy)}
    out["gst"] = _r(_d(t["gst_pct"]) * (out["brokerage"] + out["sebi"] + out["exchange"]))
    out["total"] = sum(out.values(), Decimal(0))
    return {k: float(v) for k, v in out.items()}


def round_trip(entry: float, exit_: float, qty: int, side: str = "long", table: list[dict] | None = None) -> dict:
    """Charges and gross/net P&L of one round trip. A short sells first (STT on that leg) and buys back (stamp on that leg)."""
    buy, sell = (entry, exit_) if side == "long" else (exit_, entry)
    c = charges(_d(buy) * qty, _d(sell) * qty, table=table)
    gross = (exit_ - entry) * qty * (1 if side == "long" else -1)
    return {**c, "gross": round(gross, 2), "net": round(gross - c["total"], 2)}


def breakeven_pct(price: float, qty: int, side: str = "long", table: list[dict] | None = None) -> float:
    """Smallest favourable move, as a fraction of the entry price, at which the round trip stops losing money to charges alone."""
    lo, hi = 0.0, 0.05
    for _ in range(60):
        mid = (lo + hi) / 2
        exit_ = price * (1 + mid) if side == "long" else price * (1 - mid)
        lo, hi = (mid, hi) if round_trip(price, exit_, qty, side, table)["net"] < 0 else (lo, mid)
    return hi


def corwin_schultz(high, low) -> float:
    """Corwin-Schultz (2012) spread estimate as a fraction of price, from consecutive bars' highs and lows (two or more bars).
    Negative two-bar estimates are set to zero, the usual convention, then averaged."""
    h, l = np.asarray(high, float), np.asarray(low, float)
    beta = (np.log(h[:-1] / l[:-1]) ** 2 + np.log(h[1:] / l[1:]) ** 2)
    gamma = np.log(np.maximum(h[:-1], h[1:]) / np.minimum(l[:-1], l[1:])) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    return float(np.mean(np.clip(s, 0, None)))


def impact_bps(sigma: float, order_value: float, adv_value: float, coef: float = 0.5) -> float:
    """Square-root impact, the same form as `eval/costs.py`: coef x daily volatility x sqrt(order / average daily value), in basis points."""
    return float(coef * sigma * np.sqrt(max(order_value, 0.0) / adv_value) * 1e4)
